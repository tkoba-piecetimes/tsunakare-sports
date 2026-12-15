# -*- coding: utf-8 -*-
"""ゴルフ（大会型）の解析と保存。

連盟のPDFから、大学単位の順位（と、あれば勝ち点・ポイント数）だけを読み取る。
選手の氏名・個人スコアは読まず、保存もしない。保存の形は陸上（pipeline/sports/track/_meet.py）と同じ
data/golf/meets/<code>/{meta,tables,teams}.json。
"""
import json
import re
import sys
import time
import unicodedata
import urllib.parse
import urllib.request
from datetime import datetime, timezone, timedelta
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[2]))
from common import Fetcher, UA  # noqa: E402
from golf_names import normalize_team  # noqa: E402

ROOT = Path(__file__).resolve().parents[3]
DATA = ROOT / "data" / "golf" / "meets"
JST = timezone(timedelta(hours=9))


class BytesFetcher(Fetcher):
    """Fetcher と同じ間隔・同一URL再取得なしで、PDFなどのバイト列を取る。"""

    def __init__(self):
        super().__init__()
        self._bytes: dict[str, bytes] = {}

    def get_bytes(self, url: str, retries: int = 2) -> bytes:
        if url in self._bytes:
            return self._bytes[url]
        q = urllib.parse.quote(url, safe=":/?=&%")
        for attempt in range(retries):
            wait = 1.2 - (time.time() - self._last)
            if wait > 0:
                time.sleep(wait)
            self._last = time.time()
            try:
                with urllib.request.urlopen(urllib.request.Request(q, headers={"User-Agent": UA}), timeout=40) as res:
                    raw = res.read()
                self.requests += 1
                self._bytes[url] = raw
                return raw
            except Exception as e:  # noqa: BLE001
                if attempt == retries - 1:
                    raise
                print(f"[warn] fetch failed ({e}); retry", file=sys.stderr)
                time.sleep(10 * (attempt + 1))
        raise RuntimeError("unreachable")


def nfkc(s: str) -> str:
    return unicodedata.normalize("NFKC", s).strip()


def pdf_words(data: bytes):
    """(x0, y0, x1, y1, 文字列) のリスト（全角を半角にそろえる）。1ページ目のみ。"""
    import pymupdf
    doc = pymupdf.open(stream=data, filetype="pdf")
    return [(w[0], w[1], w[2], w[3], nfkc(w[4])) for w in doc[0].get_text("words")]


def pdf_lines(data: bytes) -> list[str]:
    import pymupdf
    doc = pymupdf.open(stream=data, filetype="pdf")
    out = []
    for page in doc:
        out += [nfkc(x) for x in page.get_text().split("\n") if x.strip()]
    return out


def reiwa_date(text: str):
    """『令和8年9月14日(月)～9月18日(金)』から (開始, 終了) のISO日付。"""
    t = nfkc(text)
    m = re.search(r"令和(\d+)年(\d+)月(\d+)日", t)
    if not m:
        return None, None
    y, mo, d1 = 2018 + int(m.group(1)), int(m.group(2)), int(m.group(3))
    start = f"{y:04d}-{mo:02d}-{d1:02d}"
    m2 = re.search(r"[～~]\s*(?:(\d+)月)?\s*(\d+)日", t[m.end():])
    if not m2:
        return start, start
    mo2 = int(m2.group(1)) if m2.group(1) else mo
    return start, f"{y:04d}-{mo2:02d}-{int(m2.group(2)):02d}"


def num(v: float):
    return int(v) if v == int(v) else v


def save_meet(code: str, meta: dict, tables: list[dict]) -> bool:
    """取得に成功した場合だけ保存する。表の行数が既存の半分未満なら既存を維持する。"""
    d = DATA / code
    n_new = sum(len(t["rows"]) for t in tables)
    if not tables or n_new == 0:
        print(f"[warn] {code}: 表が取れなかったため既存を維持", file=sys.stderr)
        return False
    old = d / "tables.json"
    if old.exists():
        prev = json.loads(old.read_text(encoding="utf-8"))
        n_old = sum(len(t["rows"]) for t in prev)
        if n_old and n_new < n_old * 0.5:
            print(f"[warn] {code}: 行数が半分未満({n_new}<{n_old})のため既存を維持", file=sys.stderr)
            return False
    d.mkdir(parents=True, exist_ok=True)
    teams = sorted({r["team"] for t in tables for r in t["rows"]})
    meta = dict(meta, code=code, fetched_at=datetime.now(JST).isoformat(timespec="seconds"))
    for name, obj in (("meta", meta), ("tables", tables), ("teams", teams)):
        (d / f"{name}.json").write_text(json.dumps(obj, ensure_ascii=False, indent=1), encoding="utf-8")
    return True


def table(tid, gender, division, rows, part_kinds=()):
    """rows: [(順位, 生の大学名, 得点or None, parts dict)]"""
    return {"id": tid, "gender": gender, "division": division, "label": gender + division,
            "part_kinds": list(part_kinds),
            "rows": [{"rank": rk, "team": normalize_team(raw), "raw_team": raw, "points": pts, "events": {},
                      "parts": parts} for rk, raw, pts, parts in rows]}


# ---------------------------------------------------------------- 関西 リーグ戦順位表

def parse_kansai_standing(words):
    """リーグ戦順位表（大学名と順位の位置だけで構成された表）。
    順位ラベル「N位」と同じ行（y）にある大学名を、見出し（１部・２部・３・４部）の中心にいちばん近い列へ割り当てる。"""
    ranks_all = [w for w in words if re.fullmatch(r"\d+位", w[4])]
    xs = sorted({round(w[0]) for w in ranks_all})
    split = min(x for x in xs if x > 250) - 2  # 女子の順位ラベルの列の左端。これより右は女子
    divs = [w for w in words if re.fullmatch(r"\d(?:・\d)?部", w[4])]
    ranks = [(w, int(w[4][:-1])) for w in words if re.fullmatch(r"\d+位", w[4])]
    tables = {}
    for w in words:
        if not w[4].endswith("大学") or w[4] == "大学":
            continue
        cy, cx = (w[1] + w[3]) / 2, (w[0] + w[2]) / 2
        gender = "男子" if cx < split else "女子"
        zone = [r for r, _ in ranks if (r[0] < split) == (gender == "男子") and abs((r[1] + r[3]) / 2 - cy) < 4 and r[2] < w[0]]
        if not zone:
            continue  # 順位ラベルの無い行（その他加盟校）は載せない
        rk = [n for r, n in ranks if r is zone[0]][0]
        dv = min((d for d in divs if (d[0] < split) == (gender == "男子")), key=lambda d: abs((d[0] + d[2]) / 2 - cx))
        tables.setdefault((gender, dv[4]), []).append((rk, w[4]))
    out = []
    for (g, dv), rows in sorted(tables.items(), key=lambda kv: (kv[0][0] != "男子", kv[0][1])):
        rows.sort()
        out.append(table(("m" if g == "男子" else "w") + ("34" if "・" in dv else dv[0]), g, dv,
                         [(rk, nm, None, {}) for rk, nm in rows]))
    return out


# ---------------------------------------------------------------- 関西 男子秋季1部 総合成績表

def parse_kansai_league_matrix(words):
    """総合成績表（総当たりの対戦表）。大学名の行ごとに「勝ち点」「ポイント数」の列の値だけを読む。順位は勝ち点の多い順。"""
    hx = {w[4]: w for w in words if w[4] in ("勝ち点", "ポイント数")}
    pt_x, tot_x = (hx["勝ち点"][0] + hx["勝ち点"][2]) / 2, (hx["ポイント数"][0] + hx["ポイント数"][2]) / 2
    hy = hx["勝ち点"][1]
    rows = []
    for w in words:
        if w[1] > hy + 5 and w[0] < 120 and w[4].endswith("大学"):
            cy = (w[1] + w[3]) / 2

            def cell(cx):
                c = [v for v in words if abs((v[1] + v[3]) / 2 - cy) < 5 and abs((v[0] + v[2]) / 2 - cx) < 40
                     and re.fullmatch(r"[\d.]+(pt)?", v[4])]
                return c[0][4].replace("pt", "") if c else None
            wp, tot = cell(pt_x), cell(tot_x)
            if wp is not None and tot is not None:
                rows.append((w[4], float(wp), float(tot)))
    rows.sort(key=lambda r: -r[1])
    out, prev, rk = [], None, 0
    for i, (nm, wp, tot) in enumerate(rows, 1):
        if wp != prev:
            rk = i
        prev = wp
        out.append((rk, nm, num(wp), {"ポイント数": num(tot)}))
    return table("m1", "男子", "1部", out, ["ポイント数"])

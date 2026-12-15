# -*- coding: utf-8 -*-
"""水泳（大会型）の解析と保存。

日本水泳連盟 学生委員会の得点速報（https://www.swim-g.net/intercollege/points/）に載る
「学校対抗総合成績」PDFから、大学単位の順位・得点・リレー得点・入賞数だけを読み取る。
個人名の載る種目別結果は取得しない。保存の形は陸上（pipeline/sports/track/_meet.py）と同じ
data/swimming/meets/<code>/{meta,tables,teams}.json。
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
from swim_names import normalize_team  # noqa: E402

ROOT = Path(__file__).resolve().parents[3]
DATA = ROOT / "data" / "swimming" / "meets"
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


HEAD_RE = re.compile(r"(男子|女子|総合)([1-9])?部?")
SKIP = {"順位団体名", "得点", "リレー/入賞数", "☆"}


def pdf_lines(data: bytes) -> list[str]:
    import pymupdf
    doc = pymupdf.open(stream=data, filetype="pdf")
    out = []
    for page in doc:
        out += [nfkc(x) for x in page.get_text().split("\n") if x.strip()]
    return out


def pdf_title(lines: list[str]) -> str:
    for ln in lines:
        if "学校対抗" in ln and "回" in ln:
            return ln
    return ""


def parse_points_pdf(lines: list[str]):
    """学校対抗総合成績の表。戻り値: [(見出し, [行...])]。順位が「-」の行は除き、その数を数える。
    行: {rank, raw, points, relay, finalists}"""
    sections, cur, skipped = [], None, 0
    i = 0
    while i < len(lines):
        ln = lines[i]
        if ln in SKIP or ln.startswith("20") and "年" in ln and ":" in ln:
            i += 1
            continue
        if HEAD_RE.fullmatch(ln):
            cur = [ln, []]
            sections.append(cur)
            i += 1
            continue
        if cur and i + 3 < len(lines) and re.fullmatch(r"[\d.]+点", lines[i + 1]) \
                and re.fullmatch(r"\d+|-", lines[i + 2]) and re.fullmatch(r"[\d.]+/\d+", lines[i + 3]):
            rank = lines[i + 2]
            relay, fin = lines[i + 3].split("/")
            if rank == "-":
                skipped += 1
            else:
                cur[1].append({"rank": int(rank), "raw": ln, "points": float(lines[i + 1][:-1]),
                               "relay": float(relay), "finalists": int(fin)})
            i += 4
            continue
        i += 1
    return sections, skipped


def num(v: float):
    return int(v) if v == int(v) else v


def build_tables(sections) -> list[dict]:
    tables = []
    for head, rows in sections:
        if not rows:
            continue
        m = HEAD_RE.fullmatch(head)
        g, div = m.group(1), (m.group(2) + "部" if m.group(2) else "")
        gender = "男女総合" if g == "総合" else g
        use_relay = any(r["relay"] for r in rows)
        out = []
        for r in rows:
            parts = {}
            if use_relay:
                parts["リレー得点"] = num(r["relay"])
            parts["入賞数"] = r["finalists"]
            out.append({"rank": r["rank"], "team": normalize_team(r["raw"]), "raw_team": r["raw"],
                        "points": num(r["points"]), "events": {}, "parts": parts})
        tables.append({"id": ("m" if g == "男子" else "w" if g == "女子" else "a") + div[:1], "gender": gender,
                       "division": div, "label": gender + div,
                       "part_kinds": (["リレー得点"] if use_relay else []) + ["入賞数"], "rows": out})
    tables.sort(key=lambda t: ({"男子": 0, "女子": 1}.get(t["gender"], 2), t["division"]))
    return tables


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

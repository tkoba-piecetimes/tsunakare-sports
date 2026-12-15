# -*- coding: utf-8 -*-
"""陸上競技（大会型）の解析と保存。

取得するのは対校得点表（大学単位の順位・合計得点・種目別得点）と、大会名・期日・会場のみ。
種目別の結果ページ（個人名が中心）は取得しない。全日本大学女子駅伝はチーム行の
順位・大学名・記録だけを取り出し、走者の氏名・所属などのセルは読み捨てる。
"""
import html as htmlmod
import json
import os
import re
import sys
import unicodedata
from datetime import datetime, timezone, timedelta
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[2]))
from common import Fetcher, strip_tags  # noqa: E402
from names import normalize_team  # noqa: E402

ROOT = Path(__file__).resolve().parents[3]
DATA = ROOT / "data" / "track" / "meets"
JST = timezone(timedelta(hours=9))
YEARS = (2026, 2025, 2024)
SJIS = "cp932"


class CachedFetcher(Fetcher):
    """開発用: 環境変数 TRACK_CACHE にフォルダを指定すると、取得したページをそこに保存して再利用する。
    指定しなければ通常の Fetcher と同じ（毎回取得）。"""

    def get(self, url, retries=2, encoding="utf-8"):
        d = os.environ.get("TRACK_CACHE")
        if not d:
            return super().get(url, retries, encoding)
        p = Path(d) / re.sub(r"[^A-Za-z0-9._-]", "_", url)
        if p.exists():
            return p.read_bytes().decode(encoding, errors="replace")
        text = super().get(url, retries, encoding)
        p.parent.mkdir(parents=True, exist_ok=True)
        p.write_bytes(text.encode(encoding, errors="replace"))
        return text


def nfkc(s: str) -> str:
    return unicodedata.normalize("NFKC", s).strip()


def cells_of(tr: str) -> list[str]:
    return [strip_tags(c) for c in re.findall(r"<t[dh][^>]*>(.*?)</t[dh]>", tr, re.S)]


def num(s: str):
    s = nfkc(s)
    try:
        v = float(s)
    except ValueError:
        return None
    return int(v) if v == int(v) else v


def page_title(html: str) -> str:
    m = re.search(r"<h1>(.*?)</h1>", html, re.S)
    return nfkc(strip_tags(m.group(1))) if m else ""


def tok_links(html: str) -> list[str]:
    seen = []
    for h in re.findall(r'href="(tok\d+tv\.html)"', html):
        if h not in seen:
            seen.append(h)
    return seen


def parse_tokuten(html: str) -> list[dict]:
    """対校得点表（順位・大学名・合計得点・種目別得点）。個人名は含まれない表。"""
    out, head = [], None
    for tr in re.findall(r"<tr[^>]*>(.*?)</tr>", html, re.S):
        c = cells_of(tr)
        if c and c[0] == "順位":
            head = c
            continue
        if head and len(c) >= 3 and c[0].isdigit():
            events = {}
            for h, v in zip(head[3:], c[3:]):
                pv = num(v.lstrip('*＊')) if v else None  # 先頭の * は公式の表の注記記号。点数だけを読む
                if pv:
                    events[re.sub(r"^(男子|女子)\s*\d?部?\s+", "", nfkc(h))] = pv
            out.append({"rank": int(c[0]), "raw": nfkc(c[1]), "points": num(c[2]), "events": events})
    return out


def classify(title: str):
    """表題から (性別, 部, 種別) を返す。種別は 総合 / トラック / フィールド / 混成 / ロード / None。"""
    t = nfkc(title)
    m = re.fullmatch(r"(男子|女子)(\d部)?(総合|トラック|フィールド|混成|ロード)(競技)?(得点)?", t)
    if not m:
        return None
    return m.group(1), m.group(2) or "", m.group(3)


def build_tables(pages: dict[str, str]) -> list[dict]:
    """pages: {ファイル名: HTML}。総合の表ごとに、トラック/フィールド等の小計を同じ大学に結びつける。"""
    totals, subs = {}, {}
    for fn, h in pages.items():
        c = classify(page_title(h))
        if not c:
            continue
        g, div, kind = c
        rows = parse_tokuten(h)
        if not rows:
            continue
        if kind == "総合":
            totals[(g, div)] = rows
        else:
            subs.setdefault((g, div), {})[kind] = {r["raw"]: r["points"] for r in rows}
    tables = []
    for (g, div), rows in totals.items():
        label = f"{g}{div}"
        sub = subs.get((g, div), {})
        out_rows = []
        for r in rows:
            out_rows.append({"rank": r["rank"], "team": normalize_team(r["raw"]), "raw_team": r["raw"],
                             "points": r["points"], "events": r["events"],
                             "parts": {k: v[r["raw"]] for k, v in sub.items() if r["raw"] in v}})
        tables.append({"id": f"{'m' if g == '男子' else 'w'}{div[:1]}", "gender": g, "division": div,
                       "label": label, "part_kinds": [k for k in ("トラック", "フィールド", "混成", "ロード")
                                                       if any(k in r["parts"] for r in out_rows)],
                       "rows": out_rows})
    tables.sort(key=lambda t: (t["gender"] != "男子", t["division"]))
    return tables


def save_meet(code: str, meta: dict, tables: list[dict]) -> bool:
    """取得に成功した場合だけ保存する。表の行数が既存の半分未満なら既存を維持する。"""
    d = DATA / code
    old = d / "tables.json"
    n_new = sum(len(t["rows"]) for t in tables)
    if not tables or n_new == 0:
        print(f"[warn] {code}: 表が取れなかったため既存を維持", file=sys.stderr)
        return False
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


def fetch_tok_pages(f: Fetcher, base: str, first: str = "tok001tv.html") -> dict[str, str]:
    """base 配下の tok001tv.html から、ページ内の相互リンクを辿って対校得点の各表を取得する。"""
    pages = {first: f.get(base + first, encoding=SJIS)}
    for fn in tok_links(pages[first]):
        if fn not in pages:
            pages[fn] = f.get(base + fn, encoding=SJIS)
    return pages


def plain_text(html: str) -> str:
    s = re.sub(r"<script.*?</script>|<style.*?</style>|<!--.*?-->", "", html, flags=re.S)
    s = htmlmod.unescape(re.sub(r"<[^>]+>", " ", s))
    return re.sub(r"\s+", " ", s)


def date_range_iso(text: str):
    """『2026年9月5日（土）～7日（月）』『2026/5/21(木)～24(日)』から (開始, 終了) のISO日付を返す。"""
    t = nfkc(text)
    m = re.search(r"(\d{4})[年/](\d{1,2})[月/](\d{1,2})日?", t)
    if not m:
        return None, None
    y, mo, d1 = (int(x) for x in m.groups())
    rest = t[m.end():]
    m2 = re.search(r"[～~-]\s*(?:(\d{1,2})月)?\s*(\d{1,2})日?", rest)
    start = f"{y:04d}-{mo:02d}-{d1:02d}"
    if not m2:
        return start, start
    mo2 = int(m2.group(1)) if m2.group(1) else mo
    return start, f"{y:04d}-{mo2:02d}-{int(m2.group(2)):02d}"

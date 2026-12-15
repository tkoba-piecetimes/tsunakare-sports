# -*- coding: utf-8 -*-
"""関東学生バドミントン連盟（kantoibf.com）2026年度秋季リーグ戦の結果表。

大会ページ（HTML）から各部の結果PDFへのリンクを辿り、1枚目の総当たり表（大学名・団体スコア・順位）だけを読む。
2枚目以降には選手の氏名が並ぶため、読まない（1ページ目以外は開かない）。
文字情報の無いPDF（画像・アウトライン化）は読み取れないので、取得対象から外して一覧に残す。
"""
import io
import json
import re
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[2]))
from common import Fetcher  # noqa: E402
from _bad import BinFetcher, build_round_robin, hw, norm_team, save_league, ROOT  # noqa: E402

BASE = "https://www.kantoibf.com"
EVENT = BASE + "/game/001881/"
FED = "関東学生バドミントン連盟"
YEAR = 2026
MANUAL = Path(__file__).with_name("manual_kanto.json")


def parse_first_page(page, *, title_pat=r"(男子|女子)([1-6])部"):
    """1ページ目（総当たり表）から (部の題, 大学の並び, セル, 順位) を返す。文字が無ければ None。"""
    words = page.get_text("words")
    if not words:
        return None
    # 表の題（男子1部 など）
    title = next((w for w in words if re.fullmatch(title_pat, w[4])), None)
    if not title:
        return None
    ty = title[1]
    # 見出し行（題と同じ高さにある大学名）
    heads = sorted((w for w in words if abs(w[1] - ty) < 8 and w[0] > title[2] + 5
                    and re.search(r"大学?$", w[4])), key=lambda w: w[0])
    n = len(heads)
    if n < 2:
        return None
    centers = [(w[0] + w[2]) / 2 for w in heads]
    names = [norm_team(w[4]) for w in heads]
    # 行の大学名（左端の列）
    rows = sorted((w for w in words if w[0] < title[2] + 10 and w[1] > ty + 20
                   and re.search(r"大学?$", w[4])), key=lambda w: w[1])
    if len(rows) != n:
        return None
    row_names = [norm_team(w[4]) for w in rows]
    marks = [w for w in words if w[4] in ("○", "×", "〇", "●")]
    scores = [w for w in words if re.fullmatch(r"\d+-\d+", w[4])]
    cells = {}
    ranks = {}
    row_y = [(w[1] + w[3]) / 2 for w in rows]
    for mk in marks:
        sc = min((s for s in scores if abs(s[1] - mk[1]) < 4 and 0 < s[0] - mk[2] < 12),
                 key=lambda s: s[0] - mk[2], default=None)
        if sc is None:
            continue
        cx = (mk[0] + sc[2]) / 2
        j = min(range(n), key=lambda k: abs(centers[k] - cx))
        i = min(range(n), key=lambda k: abs(row_y[k] - (mk[1] + mk[3]) / 2))  # ○×と同じ高さの行名
        a, b = (int(x) for x in sc[4].split("-"))
        cells[(i, j)] = (a, b)
    # 順位（最右列の大きな数字）
    rank_x = max(w[2] for w in words if w[4] == "順位") - 30
    for w in words:
        if re.fullmatch(r"\d", w[4]) and w[0] > rank_x and w[1] > ty:
            i = min(range(n), key=lambda k: abs((rows[k][1] + rows[k][3]) / 2 - (w[1] + w[3]) / 2))
            ranks[i] = int(w[4])
    # 行の並び = 見出しの並びになっている前提で確認
    if row_names != names:
        return None
    return title[4], names, cells, ranks


def main():
    import pymupdf
    f, bf = Fetcher(), BinFetcher()
    html = f.get(EVENT)
    links = []
    for u, t in re.findall(r'href="(/data/events/001881/[^"]+\.pdf)"[^>]*>(.*?)</a>', html, re.S):
        t = re.sub(r"<[^>]+>", "", t).strip()
        m = re.fullmatch(r"(男子|女子)([1-6１-６])部", hw(t).replace("３", "3"))
        if m:
            links.append((m.group(1), int(hw(m.group(2))), u))
    manual = json.loads(MANUAL.read_text(encoding="utf-8")) if MANUAL.exists() else {}
    skipped, ok = [], 0
    for gender, div, u in links:
        if div > 2:
            continue  # 3部以下の結果表は文字情報が無く読み取れないため対象外（docs/sources-racket.md）
        code = f"kanto-{'m' if gender == '男子' else 'w'}-{div}"
        label = f"{div}部"
        parsed = None
        try:
            doc = pymupdf.open(stream=bf.get(BASE + u), filetype="pdf")
            parsed = parse_first_page(doc[0])
        except Exception as e:  # noqa: BLE001
            print(f"[warn] {code} 取得失敗: {e}", file=sys.stderr)
        method = "公式PDFの文字情報"
        if parsed is None and code in manual:
            mt = manual[code]
            names = mt["teams"]
            cells = {(r[0], r[1]): (r[2], r[3]) for r in mt["cells"]}
            ranks = {int(k): v for k, v in mt["ranks"].items()}
            parsed = (label, names, cells, ranks)
            method = "公式PDF（文字情報なし）の画像を目で読み取って転記"
        if parsed is None:
            skipped.append(code)
            print(f"  {code}: 文字情報なし・取得対象外")
            continue
        _, names, cells, ranks = parsed
        matches, standings, warn = build_round_robin(names, cells, ranks, tag=code)
        for w in warn:
            print("[warn]", w, file=sys.stderr)
        group = f"関東{gender}リーグ"
        meta = {"label": label, "name": f"関東{gender} {label}", "group": group, "gender": gender,
                "kind": "league", "order": (200 if gender == "男子" else 300) + div,
                "season_year": YEAR, "federation": FED, "federation_url": "https://www.kantoibf.com/",
                "source_urls": [EVENT, BASE + u], "rank_from_order": False,
                "season_name": "2026年度秋季リーグ戦", "source_method": method}
        if save_league(code, meta, matches, standings):
            ok += 1
        print(f"  {code:10s} {label} 試合{len(matches):3d} 順位表{len(standings)}行 ({method})")
    print("関東バドミントン:", {"ok": ok, "skipped": skipped, "requests": f.requests + bf.requests})


if __name__ == "__main__":
    main()

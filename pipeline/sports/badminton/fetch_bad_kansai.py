# -*- coding: utf-8 -*-
"""関西学生バドミントン連盟（kansai-gakusei-badminton.com）令和8年度秋季リーグ戦の各部ブロックの結果表。

「結果」のPDF（大学名・団体スコア・順位の総当たり表）だけを読む。「結果詳細」「結果明細」は選手氏名が並ぶので取得しない。
PDFの表紙に書かれた日付・会場は雛形の流用とみられ不正確なため使わない（日付・会場は載せない）。
"""
import re
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[2]))
from common import Fetcher  # noqa: E402
from _bad import BinFetcher, build_round_robin, hw, norm_team, save_league  # noqa: E402

INFO = "https://kansai-gakusei-badminton.com/info/2186/"
FED = "関西学生バドミントン連盟"
YEAR = 2026
CELL = re.compile(r"^[○×〇●][0-9０-９]+[-－ー][0-9０-９]+$")


def parse_tables(page):
    """1ページに縦に並ぶ複数の総当たり表を読む。 [(gender, div, block, names, cells, ranks)]"""
    words = page.get_text("words")
    labels = sorted((w for w in words if re.fullmatch(r"(男子|女子)[０-９0-9]部", w[4])), key=lambda w: w[1])
    out = []
    for k, lab in enumerate(labels):
        y0 = lab[1] - 12
        y1 = labels[k + 1][1] - 12 if k + 1 < len(labels) else 10_000
        ws = [w for w in words if y0 <= w[1] < y1]
        gender, div = lab[4][:2], int(hw(lab[4][2]))
        blk = next((w for w in ws if re.fullmatch(r".ブロック", w[4])), None)
        block = {"Ａ": "a", "Ｂ": "b", "Ｃ": "c", "Ｄ": "d"}.get(blk[4][0], blk[4][0].lower()) if blk else ""
        # 見出しの大学名（ラベルより右・ラベルと同じ帯の上部）
        head_y = lab[1] + 20
        heads = sorted((w for w in ws if w[0] > 150 and w[1] < head_y + 15 and w[3] < head_y + 40
                        and re.search(r"大学?$", w[4]) and w[1] < lab[1] + 40), key=lambda w: w[0])
        rows = sorted((w for w in ws if w[0] < 150 and re.search(r"大学?$", w[4])), key=lambda w: w[1])
        n = len(rows)
        if n < 3 or len(heads) != n:
            continue
        names = [norm_team(w[4]) for w in heads]
        row_names = [norm_team(w[4]) for w in rows]
        if names != row_names:
            continue
        centers = [(w[0] + w[2]) / 2 for w in heads]
        row_y = [(w[1] + w[3]) / 2 for w in rows]
        cells, ranks = {}, {}
        for w in ws:
            if CELL.match(w[4]):
                s = hw(w[4])
                a, b = (int(x) for x in re.split(r"-", s[1:]))
                j = min(range(n), key=lambda q: abs(centers[q] - (w[0] + w[2]) / 2))
                i = min(range(n), key=lambda q: abs(row_y[q] - (w[1] + w[3]) / 2 - 8))
                cells[(i, j)] = (a, b)
            elif re.fullmatch(r"[0-9０-９]", w[4]) and w[0] > 500 and w[3] - w[1] > 20:
                i = min(range(n), key=lambda q: abs(row_y[q] - (w[1] + w[3]) / 2))
                ranks[i] = int(hw(w[4]))
        out.append((gender, div, block, names, cells, ranks))
    return out


def main():
    import pymupdf
    f, bf = Fetcher(), BinFetcher()
    html = f.get(INFO)
    pdfs = re.findall(r'href="([^"]+\.pdf)"', html)
    cand = []
    for u in pdfs:
        m = re.search(r"リーグ(\d+)日目結果\.pdf$", u)
        if m:
            cand.append((int(m.group(1)), u))
    if not cand:
        print("[warn] 関西バドミントン: 結果PDFが見つからないため既存データを維持", file=sys.stderr)
        return
    _, url = max(cand)
    doc = pymupdf.open(stream=bf.get(url), filetype="pdf")
    ok = 0
    order = {"男子": 400, "女子": 500}
    for pn in range(len(doc)):
        for gender, div, block, names, cells, ranks in parse_tables(doc[pn]):
            code = f"kansai-{'m' if gender == '男子' else 'w'}-{div}{block}"
            label = f"{div}部{block.upper()}ブロック" if block else f"{div}部"
            matches, standings, warn = build_round_robin(names, cells, ranks, tag=code)
            for w in warn:
                print("[warn]", w, file=sys.stderr)
            meta = {"label": label, "name": f"関西{gender} {label}", "group": f"関西{gender}リーグ",
                    "gender": gender, "kind": "league",
                    "order": order[gender] + div * 10 + (ord(block) - 96 if block else 0),
                    "season_year": YEAR, "federation": FED,
                    "federation_url": "https://kansai-gakusei-badminton.com/",
                    "source_urls": [INFO, url], "rank_from_order": False,
                    "season_name": "令和8年度秋季リーグ戦（ブロック戦）",
                    "source_method": "公式PDFの文字情報"}
            if save_league(code, meta, matches, standings):
                ok += 1
            print(f"  {code:10s} {label:10s} 試合{len(matches):3d} 順位表{len(standings)}行")
    print("関西バドミントン:", {"ok": ok, "requests": f.requests + bf.requests})


if __name__ == "__main__":
    main()

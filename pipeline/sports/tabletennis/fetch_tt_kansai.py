# -*- coding: utf-8 -*-
"""関西学生卓球連盟（kansai-sttf.net）2026年度秋季リーグ戦の最終結果PDF。

PDFの先頭2ページ（成績一覧と個人賞）は氏名が並ぶため開かない。3ページ目以降のうち、
総当たり表（「勝数敗数得点順位」の見出しがあるもの）から、大学名・団体スコア・順位だけを読む。
決定戦・入替戦の記録や各試合の詳細は使わない。
"""
import re
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[2]))
from _tt import BinFetcher, build_round_robin, hw, norm_team, save_league  # noqa: E402

URL = "https://www.kansai-sttf.net/siaikiroku/2026/2026autumnleague.pdf"
FED = "関西学生卓球連盟"
YEAR = 2026
TITLE = re.compile(r"^●(男子|女子)\s*([０-９0-9])\s*部校\s*([A-DＡ-Ｄ]?)\s*$")
_DIG = str.maketrans("０１２３４５６７８９", "0123456789")
CJK = re.compile(r"^[一-龥々ぁ-んァ-ヶー]+$")
ROWCELL = re.compile(r"^([一-龥々ぁ-んァ-ヶー]*)\s*(\d+)\s*[－ー\-]\s*(\d+)\s*$")


def parse_page(text: str):
    """1ページの中の総当たり表を順に読む。 [(性別, 部, ブロック, 名前, セル, 順位)]"""
    lines = [x.strip().translate(_DIG) for x in text.split("\n")]
    tables, cur, buf, row = [], None, "", None
    for ln in lines:
        m = TITLE.match(ln)
        if m or ln.startswith("●男子") or ln.startswith("●女子"):
            if cur and cur["rows"]:
                tables.append(cur)
            cur = None
            if m:
                blk = {"Ａ": "a", "Ｂ": "b", "Ｃ": "c", "Ｄ": "d"}.get(m.group(3), m.group(3).lower())
                cur = {"gender": m.group(1), "div": int(hw(m.group(2))), "blk": blk,
                       "rows": [], "head": True}
                buf, row = "", None
            continue
        if cur is None:
            continue
        if cur["head"]:
            if "勝数敗数得点順位" in ln:
                cur["head"] = False
                buf, row = "", None
            continue
        if CJK.match(ln):
            buf += ln
            continue
        m = ROWCELL.match(ln)
        if m:
            name = buf + m.group(1)
            if name:
                row = {"name": name, "cells": [], "nums": []}
                cur["rows"].append(row)
                buf = ""
            if row is None:
                continue
            row["cells"].append((int(m.group(2)), int(m.group(3))))
            continue
        if re.fullmatch(r"\d{1,3}", ln) and row is not None:
            row["nums"].append(int(ln))
    if cur and cur["rows"]:
        tables.append(cur)
    out = []
    for t in tables:
        rows = t["rows"]
        n = len(rows)
        if n < 3 or any(len(r["cells"]) != n - 1 or len(r["nums"]) < 4 for r in rows):
            continue
        # 勝敗が対戦のスコアから数えた値と一致するかを確かめる
        if any((sum(a > b for a, b in r["cells"]), sum(a < b for a, b in r["cells"])) != tuple(r["nums"][:2])
               for r in rows):
            continue
        names = [norm_team(r["name"]) for r in rows]
        cells = {}
        for i, r in enumerate(rows):
            for j, c in zip([q for q in range(n) if q != i], r["cells"]):
                cells[(i, j)] = c
        out.append((t["gender"], t["div"], t["blk"], names, cells, {i: r["nums"][3] for i, r in enumerate(rows)}))
    return out


def main():
    import pymupdf
    bf = BinFetcher()
    try:
        doc = pymupdf.open(stream=bf.get(URL), filetype="pdf")
    except Exception as e:  # noqa: BLE001
        print(f"[warn] 関西卓球 取得失敗のため既存データを維持: {e}", file=sys.stderr)
        return
    ok = 0
    for pn in range(2, len(doc)):  # 先頭2ページ（成績一覧・個人賞）は開かない
        for gender, div, blk, names, cells, ranks in parse_page(doc[pn].get_text()):
            code = f"kansai-{'m' if gender == '男子' else 'w'}-{div}{blk}"
            label = f"{div}部" + (f"{blk.upper()}ブロック" if blk else "")
            matches, standings, warn = build_round_robin(names, cells, ranks, tag=code)
            if warn:
                print(f"[warn] {code} 左右で食い違うため保存しない: {warn[:2]}", file=sys.stderr)
                continue
            meta = {"label": label, "name": f"関西{gender} {label}", "group": f"関西{gender}リーグ",
                    "gender": gender, "kind": "league",
                    "order": (400 if gender == "男子" else 500) + div * 10 + (ord(blk) - 96 if blk else 0),
                    "season_year": YEAR, "federation": FED, "federation_url": "https://www.kansai-sttf.net/",
                    "source_urls": [URL], "rank_from_order": False,
                    "season_name": "2026年度秋季リーグ戦", "source_method": "公式PDFの文字情報"}
            if save_league(code, meta, matches, standings):
                ok += 1
            print(f"  {code:10s} {label:10s} 試合{len(matches):3d} 順位表{len(standings)}行")
    print("関西卓球:", {"ok": ok, "requests": bf.requests})


if __name__ == "__main__":
    main()

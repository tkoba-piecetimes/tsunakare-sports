# -*- coding: utf-8 -*-
"""関東学生テニス連盟（kantotennisgakuren.r-cms.jp）2026年度関東大学テニスリーグの団体戦結果。

大会ページ（HTML）から「対戦結果表」PDFと「最終順位」PDFを辿る。
対戦結果表には全選手の氏名・個人戦の内容が並ぶが、使うのは各対戦の大学名・団体スコア（例 6-3）・開催日だけ。
氏名の語は読まず、保存しない。最終順位PDFは大学名と順位だけを読む。
"""
import re
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[2]))
from common import Fetcher  # noqa: E402
from _ten import BinFetcher, build_from_matches, hw, norm_team, save_league  # noqa: E402

BASE = "https://kantotennisgakuren.r-cms.jp"
EVENT = BASE + "/gametennis_detail/game_id=32"
FED = "関東学生テニス連盟"
YEAR = 2026
HEAD = re.compile(r"^(男子|女子)第?([1-7１-７])部(?:第(\d)戦|最終戦)(?:(\d+)/(\d+))?")
SCHOOL = re.compile(r"大[学學]$")


def parse_results(page, prev_heads=None):
    """1ページ分の対戦を読む。戻り値: (対戦のリスト, このページ最後の帯の見出し)"""
    words = page.get_text("words")
    heads = []
    for w in words:
        m = HEAD.match(hw(w[4]))
        if m:
            heads.append({"y": w[1], "x": (w[0] + w[2]) / 2, "gender": m.group(1), "div": int(m.group(2)),
                          "round": int(m.group(3)) if m.group(3) else 5,
                          "date": (int(m.group(4)), int(m.group(5))) if m.group(4) else None,
                          "x0": w[0], "x1": w[2]})
    # 日が複数ある節（見出しの直後に「12(土)」などが続く）は日付を確定できないので日付なしにする
    for h in heads:
        if any(abs(w[1] - h["y"]) < 3 and h["x1"] < w[0] < h["x1"] + 60 and re.fullmatch(r"\d+\(.\)", hw(w[4]))
               for w in words):
            h["date"] = None
    out = []
    vs = sorted((w for w in words if w[4] == "VS"), key=lambda w: (w[1], w[0]))
    for v in vs:
        cx, cy = (v[0] + v[2]) / 2, v[1]
        above = [h for h in heads if h["y"] < cy]
        pool = None
        if above:
            by = max(h["y"] for h in above)
            pool = [h for h in above if abs(h["y"] - by) < 4]
        elif prev_heads:
            pool = prev_heads
        if not pool:
            continue
        h = min(pool, key=lambda h: abs(h["x"] - cx))
        line = [w for w in words if abs(w[1] - v[1]) < 4 and SCHOOL.search(w[4]) and abs((w[0] + w[2]) / 2 - cx) < 90]
        left = [w for w in line if (w[0] + w[2]) / 2 < cx]
        right = [w for w in line if (w[0] + w[2]) / 2 > cx]
        if not left or not right:
            continue
        hm = max(left, key=lambda w: w[2])
        am = min(right, key=lambda w: w[0])
        sc = []
        for nm in (hm, am):
            c = (nm[0] + nm[2]) / 2
            d = [w for w in words if re.fullmatch(r"\d", w[4]) and 2 < w[1] - v[1] < 18 and abs((w[0] + w[2]) / 2 - c) < 20]
            sc.append(int(d[0][4]) if len(d) == 1 else None)
        out.append({"gender": h["gender"], "div": h["div"], "round": h["round"], "date": h["date"],
                    "home": norm_team(hm[4]), "away": norm_team(am[4]), "hs": sc[0], "as": sc[1],
                    "y": cy, "x": cx})
    last = None
    if heads:
        by = max(h["y"] for h in heads)
        last = [h for h in heads if abs(h["y"] - by) < 4]
    return out, last


def parse_final(page):
    """最終順位PDF。 {(性別, 部): {大学名: 順位}}"""
    words = page.get_text("words")
    divs = sorted((w for w in words if re.fullmatch(r"[1-9]部", hw(w[4]))), key=lambda w: w[1])
    out = {}
    for k, d in enumerate(divs):
        y1 = divs[k + 1][1] if k + 1 < len(divs) else 10_000
        for gender, (lo, hi), rx in (("男子", (100, 250), 82), ("女子", (290, 420), 266)):
            ranks = [(w[1], int(hw(w[4])[0])) for w in words if re.fullmatch(r"\d位", hw(w[4]))
                     and rx - 25 < w[0] < rx and d[1] < w[1] < y1]
            names = [w for w in words if SCHOOL.search(w[4]) and lo < w[0] < hi and d[1] < w[1] < y1]
            for nm in names:
                if not ranks:
                    continue
                r = min(ranks, key=lambda a: abs(a[0] - nm[1]))
                out.setdefault((gender, int(hw(d[4])[0])), {})[norm_team(nm[4])] = r[1]
    return out


def main():
    import pymupdf
    f, bf = Fetcher(), BinFetcher()
    html = f.get(EVENT)
    want = {"男子1部": "m1", "女子1部": "w1", "男子2～6部": "m26", "女子2～4部": "w24", "最終順位": "final"}
    urls = {}
    for u, t in re.findall(r'href="([^"]+\.pdf)"[^>]*>(.*?)</a>', html, re.S):
        t = re.sub(r"<[^>]+>", "", t).strip()
        if t in want and want[t] not in urls:
            if t == "最終順位" or "%E5%AF%BE%E6%88%A6%E7%B5%90%E6%9E%9C%E8%A1%A8" in u:
                urls[want[t]] = u
    if "final" not in urls:
        print("[warn] 関東テニス: 最終順位が見つからないため既存データを維持", file=sys.stderr)
        return
    final = parse_final(pymupdf.open(stream=bf.get(urls["final"]), filetype="pdf")[0])
    allm = []
    for key in ("m1", "w1", "m26", "w24"):
        if key not in urls:
            continue
        doc = pymupdf.open(stream=bf.get(urls[key]), filetype="pdf")
        prev = None
        for pg in doc:
            ms, prev = parse_results(pg, prev)
            allm += ms
    ok = 0
    for (gender, div), ranks in sorted(final.items()):
        if div > 6:
            continue
        ms = [m for m in allm if m["gender"] == gender and m["div"] == div]
        if not ms:
            continue
        ms.sort(key=lambda m: (m["round"], m["y"], m["x"]))
        matches = []
        for k, m in enumerate(ms, 1):
            iso = f"{YEAR}-{m['date'][0]:02d}-{m['date'][1]:02d}" if m["date"] else None
            played = m["hs"] is not None and m["as"] is not None
            matches.append({"no": f"{m['round']}-{k}", "date": iso, "time": None, "venue": None,
                            "home": m["home"], "away": m["away"], "quarters": [],
                            "status": "played" if played else "scheduled",
                            "home_score": m["hs"] if played else None,
                            "away_score": m["as"] if played else None, "id": f"m{k:02d}"})
        standings = build_from_matches(matches, ranks)
        code = f"kanto-{'m' if gender == '男子' else 'w'}-{div}"
        meta = {"label": f"{div}部", "name": f"関東{gender} {div}部", "group": f"関東{gender}リーグ",
                "gender": gender, "kind": "league", "order": (200 if gender == "男子" else 300) + div,
                "season_year": YEAR, "federation": FED, "federation_url": "https://kantotennisgakuren.r-cms.jp/",
                "source_urls": [EVENT] + [BASE + urls[k] if urls[k].startswith("/") else urls[k]
                                          for k in ("final", "m1" if gender == "男子" and div == 1 else
                                                    "w1" if gender == "女子" and div == 1 else
                                                    "m26" if gender == "男子" else "w24")],
                "rank_from_order": False, "season_name": "2026年度関東大学テニスリーグ",
                "source_method": "公式PDFの文字情報（順位は最終順位PDF、勝敗は対戦の団体スコアから数えた値）"}
        if save_league(code, meta, matches, standings):
            ok += 1
        print(f"  {code:10s} {div}部 試合{len(matches):3d} 順位表{len(standings)}行")
    print("関東テニス:", {"ok": ok, "requests": f.requests + bf.requests})


if __name__ == "__main__":
    main()

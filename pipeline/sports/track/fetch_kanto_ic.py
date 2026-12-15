# -*- coding: utf-8 -*-
"""関東インカレ（関東学生陸上競技対校選手権大会）の対校得点。
関東学生陸上競技連盟 https://www.kgrr.org/ 。大会一覧（UTF-8）から期日・会場・結果ページを辿り、
結果ページと同じフォルダの tok*.html（対校得点）から男女・部別の表を取得する。"""
import re
import sys
from _meet import CachedFetcher, YEARS, build_tables, date_range_iso, fetch_tok_pages, nfkc, save_meet
from common import strip_tags

FED = "関東学生陸上競技連盟"
FED_URL = "https://www.kgrr.org/"


def find_entry(html: str):
    """一覧から『関東学生陸上競技対校選手権大会』（ハーフマラソン等を除く）の項目を探す。"""
    for li in re.findall(r"<li[^>]*>\s*<section>.*?</section>\s*</li>", html, re.S):
        title = strip_tags(re.sub(r"<br\s*/?>", " ", re.search(r"<h1>(.*?)</h1>", li, re.S).group(1)))
        if "関東学生陸上競技対校選手権大会" not in title or "ハーフ" in title or "選考会" in title:
            continue
        dd = [strip_tags(x) for x in re.findall(r"<dd>(.*?)</dd>", li, re.S)]
        res = re.findall(r'href="(https://www\.kgrr\.org/event/event/[^"]+/)kyougi\.html"', li)
        m = re.search(r"第(\d+)回", title)
        if len(dd) >= 2 and res and m:
            return {"title": title, "edition": int(m.group(1)), "date": dd[0], "venue": dd[1], "base": res[0]}
    return None


def main():
    f = CachedFetcher()
    for year in YEARS:
        list_url = f"https://www.kgrr.org/competition/?year={year}"
        try:
            ent = find_entry(f.get(list_url))
            if not ent:
                print(f"[warn] 関東インカレ{year}: 一覧に見つからず", file=sys.stderr)
                continue
            pages = fetch_tok_pages(f, ent["base"])
        except Exception as e:
            print(f"[warn] 関東インカレ{year} 取得失敗: {e}", file=sys.stderr)
            continue
        start, end = date_range_iso(ent["date"])
        tables = build_tables(pages)
        notes = []
        for t in tables:
            if t["rows"] and all(r["raw_team"].endswith("院") for r in t["rows"]):
                notes.append(t["label"])
        meta = {"label": f"関東インカレ{year}", "short": "関東インカレ", "series": "kanto-ic",
                "name": f"第{ent['edition']}回関東学生陸上競技対校選手権大会", "group": "関東",
                "kind": "meet", "form": "tokuten", "year": year, "edition": ent["edition"],
                "order": 200 + (2026 - year), "date_start": start, "date_end": end, "venue": ent["venue"],
                "federation": FED, "federation_url": FED_URL,
                "source_urls": [ent["base"] + "tok001tv.html", list_url], "grad_divisions": notes}
        ok = save_meet(f"kanto-ic-{year}", meta, tables)
        print(f"  関東インカレ{year}: 表{len(tables)} 行{sum(len(t['rows']) for t in tables)} 保存={ok}")


if __name__ == "__main__":
    main()

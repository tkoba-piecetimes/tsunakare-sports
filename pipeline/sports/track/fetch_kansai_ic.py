# -*- coding: utf-8 -*-
"""関西インカレ（関西学生陸上競技対校選手権大会）の対校得点。
関西学生陸上競技連盟 https://gold.jaic.org/icaak/ 。大会一覧から『T&Fの部』を探し、
大会ページの『競技結果』リンク先と同じフォルダの tok*.html（対校得点）から男女・部別の表を取得する。
総合得点には、別日程のロードの部の得点も含まれる（公式の表のとおり）。"""
import re
import sys
from urllib.parse import urljoin
from _meet import CachedFetcher, YEARS, build_tables, date_range_iso, fetch_tok_pages, plain_text, save_meet
from common import strip_tags

FED = "関西学生陸上競技連盟"
FED_URL = "https://gold.jaic.org/icaak/"
LIST_URL = FED_URL + "convention/index.html"


def find_entries(html: str):
    out = {}
    for href, dt, dd in re.findall(r'href="([^"]+)"><dl>\s*<dt>(.*?)</dt>\s*<dd>(.*?)</dd>', html, re.S):
        title = strip_tags(dt)
        m = re.search(r"第(\d+)回関西学生陸上競技対校選手権大会[(（]T&Fの部[)）]", title)
        if m:
            d = strip_tags(dd)
            mm = re.search(r"日時：(.*?)\s+於：(.*)$", d)
            y = int(href.split("/")[0])
            venue = re.sub(r"[（(]予定[）)]$", "", mm.group(2).strip()) if mm else None  # 開催後も一覧に残る「予定」を除く
            out[y] = {"edition": int(m.group(1)), "href": href, "date": mm.group(1) if mm else d,
                      "venue": venue}
    return out


def main():
    f = CachedFetcher()
    try:
        entries = find_entries(f.get(LIST_URL))
    except Exception as e:
        print(f"[warn] 関西インカレ 一覧取得失敗: {e}", file=sys.stderr)
        return
    for year in YEARS:
        ent = entries.get(year)
        if not ent:
            print(f"[warn] 関西インカレ{year}: 一覧に見つからず", file=sys.stderr)
            continue
        try:
            detail_url = urljoin(FED_URL + "convention/", ent["href"])
            detail = f.get(detail_url)
            link = re.search(r'href="([^"]*record/[^"]*/kyougi\.html)"', detail)
            if not link:
                print(f"[warn] 関西インカレ{year}: 競技結果リンクなし", file=sys.stderr)
                continue
            base = urljoin(detail_url, link.group(1)).rsplit("/", 1)[0] + "/"
            pages = fetch_tok_pages(f, base)
        except Exception as e:
            print(f"[warn] 関西インカレ{year} 取得失敗: {e}", file=sys.stderr)
            continue
        start, end = date_range_iso(ent["date"])
        tables = build_tables(pages)
        meta = {"label": f"関西インカレ{year}", "short": "関西インカレ", "series": "kansai-ic",
                "name": f"第{ent['edition']}回関西学生陸上競技対校選手権大会", "group": "関西",
                "kind": "meet", "form": "tokuten", "year": year, "edition": ent["edition"],
                "order": 300 + (2026 - year), "date_start": start, "date_end": end, "venue": ent["venue"],
                "federation": FED, "federation_url": FED_URL,
                "source_urls": [base + "tok001tv.html", detail_url],
                "note": ("総合得点には、別日程で行われたロードの部の得点を含みます。"
                         if any("ロード" in t["part_kinds"] for t in tables) else "")}
        ok = save_meet(f"kansai-ic-{year}", meta, tables)
        print(f"  関西インカレ{year}: 表{len(tables)} 行{sum(len(t['rows']) for t in tables)} 保存={ok}")


if __name__ == "__main__":
    main()

# -*- coding: utf-8 -*-
"""日本インカレ（天皇賜盃 日本学生陸上競技対校選手権大会）の対校得点。
日本学生陸上競技連合 https://www.iuau.jp/ 。大会情報ページから期日・会場を、
速報サイト ev<年>/<回>ic/res/ の tok*.html（対校得点）から男女の表を取得する。"""
import re
import sys
from _meet import (CachedFetcher, SJIS, YEARS, build_tables, date_range_iso, fetch_tok_pages,
                   plain_text, save_meet)

FED = "公益社団法人日本学生陸上競技連合"
FED_URL = "https://www.iuau.jp/"


def main():
    f = CachedFetcher()
    for year in YEARS:
        edition = year - 1931  # 2026年=第95回
        base = f"https://iuau.jp/ev{year}/{edition}ic/res/"
        list_url = f"https://www.iuau.jp/taikaijoho{year}.html"
        try:
            pages = fetch_tok_pages(f, base)
            info = plain_text(f.get(list_url, encoding=SJIS))
        except Exception as e:
            print(f"[warn] 日本インカレ{year} 取得失敗: {e}", file=sys.stderr)
            continue
        m = re.search(r"天皇賜盃\s*第%d回日本学生陸上競技対校選手権大会\s*期日：(.*?)会場：(.*?)(?:申込|テレビ|詳細|大会要項|参加)" % edition, info)
        start = end = venue = None
        if m:
            start, end = date_range_iso(m.group(1))
            venue = m.group(2).strip()
        else:
            print(f"[warn] 日本インカレ{year}: 期日・会場を特定できず", file=sys.stderr)
        tables = build_tables(pages)
        meta = {"label": f"日本インカレ{year}", "short": "日本インカレ", "series": "nihon-ic",
                "name": f"天皇賜盃 第{edition}回日本学生陸上競技対校選手権大会", "group": "全国",
                "kind": "meet", "form": "tokuten", "year": year, "edition": edition,
                "order": 100 - (year - 2024) * 0 + (2026 - year) * 1, "date_start": start, "date_end": end,
                "venue": venue, "federation": FED, "federation_url": FED_URL,
                "source_urls": [base + "tok001tv.html", list_url], "note": ""}
        ok = save_meet(f"nihon-ic-{year}", meta, tables)
        print(f"  日本インカレ{year}: 表{len(tables)} 行{sum(len(t['rows']) for t in tables)} 保存={ok}")


if __name__ == "__main__":
    main()

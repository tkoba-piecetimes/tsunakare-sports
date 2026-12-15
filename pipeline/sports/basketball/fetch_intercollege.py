# -*- coding: utf-8 -*-
"""全国（インカレ）男子・女子（一般財団法人全日本大学バスケットボール連盟 jubf.jp）。
日程・結果のみ。組み合わせはPDFで公開されており順位表の形では公開されていない。"""
import sys
from _cms import Fetcher, parse_schedule, save_league


def main():
    f = Fetcher()
    year = 2026
    for sex, gender, order in (("men", "男子", 300), ("women", "女子", 301)):
        url = f"https://jubf.jp/game/index/type/intercollege/y/{year}/s/{sex}"
        try:
            matches = parse_schedule(f.get(url), year)
        except Exception as e:
            print(f"[warn] インカレ{gender} 取得失敗: {e}", file=sys.stderr)
            continue
        meta = {"label": f"インカレ{gender}", "name": f"全国 インカレ{gender}",
                "group": "全国（インカレ）", "gender": gender, "kind": "intercollege",
                "order": order, "season_year": year,
                "federation": "一般財団法人全日本大学バスケットボール連盟",
                "federation_url": "https://jubf.jp/", "source_urls": [url],
                "rank_from_order": False}
        save_league(f"inca-{'m' if sex == 'men' else 'w'}", meta, matches, [])
        print(f"  インカレ{gender}: 試合{len(matches)}")


if __name__ == "__main__":
    main()

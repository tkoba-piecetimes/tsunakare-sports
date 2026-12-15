# -*- coding: utf-8 -*-
"""関東女子（一般社団法人関東大学女子バスケットボール連盟 kanjyo.com）の2026年度リーグ戦。"""
from _cms import fetch_cms_league_set


def main():
    r = fetch_cms_league_set(base="https://www.kanjyo.com/", prefix="kanto-w", seed_id="143",
                             year=2026, gender="女子", group="関東女子リーグ",
                             federation="一般社団法人関東大学女子バスケットボール連盟",
                             fed_url="https://www.kanjyo.com/", order_start=200)
    print("関東女子:", r)


if __name__ == "__main__":
    main()

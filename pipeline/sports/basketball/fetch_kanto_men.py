# -*- coding: utf-8 -*-
"""関東男子（一般社団法人関東大学バスケットボール連盟 kcbbf.jp）の2026年度リーグ戦。"""
from _cms import fetch_cms_league_set


def main():
    r = fetch_cms_league_set(base="https://www.kcbbf.jp/", prefix="kanto-m", seed_id="408",
                             year=2026, gender="男子", group="関東男子リーグ",
                             federation="一般社団法人関東大学バスケットボール連盟",
                             fed_url="https://www.kcbbf.jp/", order_start=100)
    print("関東男子:", r)


if __name__ == "__main__":
    main()

# -*- coding: utf-8 -*-
"""大学野球の定義（pipeline/config.py の _load_sport_configs が読み込む）。データは pipeline/import_mania.py が取り込む。"""

ORDER = 111

SPORT = {
    "name": "野球",
    "form": "league",
    "kicker": "Baseball",
    "team_suffix": "硬式野球部",
    "schema_sport": "Baseball",
    "season_year": 2026,
    # アクセント色。ボタン・帯の地色（上にネイビー文字）、白地の文字・リンク用、薄い背景
    "accent": "#d2aa6a",  # ボタン・帯の地色（上にネイビー文字、4.5:1以上）
    "accent_dark": "#6e4b02",  # 文字・リンクと、白文字を載せる地色（4.5:1以上）
    "accent_soft": "#f8efe0",  # 薄い背景
    "fetchers": [],
    "groups": ["東京六大学野球連盟", "東都大学野球連盟", "東京新大学野球連盟", "中国地区大学野球連盟", "阪神大学野球連盟"],
    # 大学ページの名称に男子・女子を付けない
    "gender_in_label": False,
    "scope_text": "東京六大学・東都・東京新大学・中国地区・阪神の各連盟のリーグ戦",
    "sport_lead": "東京六大学・東都・東京新大学・中国地区・阪神の各連盟のリーグ戦。",
}

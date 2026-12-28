# -*- coding: utf-8 -*-
"""大学アメリカンフットボールの定義（pipeline/config.py の _load_sport_configs が読み込む）。データは pipeline/import_mania.py が取り込む。"""

ORDER = 116

SPORT = {
    "name": "アメリカンフットボール",
    "form": "league",
    "kicker": "American Football",
    "team_suffix": "アメリカンフットボール部",
    "schema_sport": "American football",
    "season_year": 2026,
    # アクセント色。ボタン・帯の地色（上にネイビー文字）、白地の文字・リンク用、薄い背景
    "accent": "#bfa2e2",  # ボタン・帯の地色（上にネイビー文字、4.5:1以上）
    "accent_dark": "#59377b",  # 文字・リンクと、白文字を載せる地色（4.5:1以上）
    "accent_soft": "#f3edfc",  # 薄い背景
    "fetchers": [],
    "groups": ["関東学生リーグ", "全国大会"],
    # 大学ページの名称に男子・女子を付けない
    "gender_in_label": False,
    "scope_text": "関東学生リーグ（TOP8・BIG8）と全日本大学選手権",
    "sport_lead": "関東学生リーグのTOP8・BIG8、入れ替え戦、全日本大学選手権。",
}

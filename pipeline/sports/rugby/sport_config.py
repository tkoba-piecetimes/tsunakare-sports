# -*- coding: utf-8 -*-
"""大学ラグビーの定義（pipeline/config.py の _load_sport_configs が読み込む）。データは pipeline/import_mania.py が取り込む。"""

ORDER = 113

SPORT = {
    "name": "ラグビー",
    "form": "league",
    "kicker": "Rugby",
    "team_suffix": "ラグビー部",
    "schema_sport": "Rugby",
    "season_year": 2026,
    # アクセント色。ボタン・帯の地色（上にネイビー文字）、白地の文字・リンク用、薄い背景
    "accent": "#cfa3a3",
    "accent_dark": "#8a3c43",
    "accent_soft": "#f6ecec",
    "fetchers": [],
    "groups": ["関東男子リーグ", "関西男子リーグ", "九州男子リーグ", "全国大会"],
    # 大学ページの名称に男子・女子を付けない
    "gender_in_label": False,
    "scope_text": "関東・関西・九州の大学リーグと大学選手権",
    "sport_lead": "関東の対抗戦・リーグ戦、関西、九州の大学リーグと大学選手権。",
}

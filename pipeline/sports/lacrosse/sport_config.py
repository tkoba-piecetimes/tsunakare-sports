# -*- coding: utf-8 -*-
"""大学ラクロスの定義（pipeline/config.py の _load_sport_configs が読み込む）。データは pipeline/import_mania.py が取り込む。"""

ORDER = 110

SPORT = {
    "name": "ラクロス",
    "form": "league",
    "kicker": "Lacrosse",
    "team_suffix": "ラクロス部",
    "schema_sport": "Lacrosse",
    "season_year": 2026,
    # アクセント色。ボタン・帯の地色（上にネイビー文字）、白地の文字・リンク用、薄い背景
    "accent": "#6cc5aa",  # ボタン・帯の地色（上にネイビー文字、4.5:1以上）
    "accent_dark": "#015543",  # 文字・リンクと、白文字を載せる地色（4.5:1以上）
    "accent_soft": "#e2f5ee",  # 薄い背景
    "fetchers": [],
    "groups": ["関東男子リーグ", "関東女子リーグ", "関西男子リーグ", "関西女子リーグ", "東海男子リーグ", "東海女子リーグ", "北海道男子リーグ", "北海道女子リーグ", "東北男子リーグ", "東北女子リーグ", "中四国男子リーグ", "中四国女子リーグ", "九州男子リーグ", "九州女子リーグ", "全国大会"],
    "scope_text": "全国7地区の学生リーグと全日本大学選手権",
    "sport_lead": "全国7地区の男子・女子の学生リーグと全日本大学選手権。",
}

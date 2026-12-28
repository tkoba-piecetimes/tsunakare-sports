# -*- coding: utf-8 -*-
"""大学サッカーの定義（pipeline/config.py の _load_sport_configs が読み込む）。データは pipeline/import_mania.py が取り込む。"""

ORDER = 112

SPORT = {
    "name": "サッカー",
    "form": "league",
    "kicker": "Soccer",
    "team_suffix": "サッカー部",
    "schema_sport": "Soccer",
    "season_year": 2026,
    # アクセント色。ボタン・帯の地色（上にネイビー文字）、白地の文字・リンク用、薄い背景
    "accent": "#85c291",  # ボタン・帯の地色（上にネイビー文字、4.5:1以上）
    "accent_dark": "#23723b",  # 文字・リンクと、白文字を載せる地色（4.5:1以上）
    "accent_soft": "#e6f5e8",  # 薄い背景
    "fetchers": [],
    "groups": ["関東男子リーグ", "関西男子リーグ", "東北男子リーグ", "北信越男子リーグ", "全国大会"],
    "scope_text": "関東・関西・東北・北信越の大学リーグと全国大会",
    "sport_lead": "関東・関西・東北・北信越の大学リーグと、男子・女子の全国大会。",
}

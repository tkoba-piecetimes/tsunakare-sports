# -*- coding: utf-8 -*-
"""大学ハンドボールの定義。config.py の _load_sport_configs が読み込む。"""

ORDER = 40

SPORT = {
    "name": "ハンドボール",
    "form": "league",
    "kicker": "Handball",
    "team_suffix": "ハンドボール部",
    "schema_sport": "Handball",
    "season_year": 2026,
    # 赤系。ネイビー文字・白文字との組み合わせでコントラストを確保する。
    "accent": "#d49bce",  # ボタン・帯の地色（上にネイビー文字、4.5:1以上）
    "accent_dark": "#874882",  # 文字・リンクと、白文字を載せる地色（4.5:1以上）
    "accent_soft": "#f9ebf7",  # 薄い背景
    "fetchers": ["fetch_kansai", "fetch_kanto_old"],
    # 表示する大会グループの順序（meta.json の group と対応）
    "groups": [
        "関西男子リーグ 2026年度秋季", "関西女子リーグ 2026年度秋季",
        "関西男子リーグ 2026年度春季", "関西女子リーグ 2026年度春季",
        "関東男子リーグ 2024年度秋季", "関東女子リーグ 2024年度秋季",
        "関東男子リーグ 2024年度春季", "関東女子リーグ 2024年度春季",
    ],
}

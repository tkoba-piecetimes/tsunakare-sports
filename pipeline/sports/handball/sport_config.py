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
    "accent": "#ee5a5a",        # ボタン・帯の地色（上にネイビー文字: 約5.5:1）
    "accent_dark": "#b3261e",   # 白地の上の文字・リンク用（約6.5:1）
    "accent_soft": "#fdeaea",
    "fetchers": ["fetch_kansai", "fetch_kanto_old"],
    # 表示する大会グループの順序（meta.json の group と対応）
    "groups": [
        "関西男子リーグ 2026年度秋季", "関西女子リーグ 2026年度秋季",
        "関西男子リーグ 2026年度春季", "関西女子リーグ 2026年度春季",
        "関東男子リーグ 2024年度秋季", "関東女子リーグ 2024年度秋季",
        "関東男子リーグ 2024年度春季", "関東女子リーグ 2024年度春季",
    ],
}

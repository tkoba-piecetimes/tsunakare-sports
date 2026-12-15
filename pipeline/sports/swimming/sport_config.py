# -*- coding: utf-8 -*-
"""大学水泳（競泳）の競技定義。config.py の _load_sport_configs が読み込む。"""

ORDER = 80

SPORT = {
    "name": "水泳",
    "kicker": "Swimming",
    "team_suffix": "水泳部",
    "schema_sport": "Swimming",
    "season_year": 2026,
    # 大会型（大会ごとの学校対抗得点）
    "form": "meet",
    # アクセント色（バスケのオレンジ・陸上の緑と区別できる水色系）。
    "accent": "#22c3e0",        # ボタン・帯の地色（上にネイビー文字: 約8:1）
    "accent_dark": "#0b6f86",   # 白地の上の文字・リンク用（約5.8:1）
    "accent_soft": "#e0f6fa",
    "fetchers": ["fetch_swim_g"],
    "groups": ["全国", "関東"],
    # 共通の generate_meet が将来読めるようにしておく文言（現状の generate_meet は陸上向けの固定文言。報告参照）
    "meet_text": {
        "score_term": "学校対抗得点",
        "team_page_title": "大学水泳 大会別の順位・学校対抗得点",
        "sport_hero": "大学水泳の学校対抗得点・順位を、大会ごとに掲載",
    },
}

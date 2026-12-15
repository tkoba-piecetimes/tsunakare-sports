# -*- coding: utf-8 -*-
"""大学ゴルフ（団体リーグ・ブロック対抗戦の順位）の競技定義。config.py の _load_sport_configs が読み込む。"""

ORDER = 90

SPORT = {
    "name": "ゴルフ",
    "kicker": "Golf",
    "team_suffix": "ゴルフ部",
    "schema_sport": "Golf",
    "season_year": 2026,
    "form": "meet",
    # アクセント色（バスケのオレンジ・陸上の緑・水泳の水色と区別できる紫系）。
    "accent": "#a78bfa",        # ボタン・帯の地色（上にネイビー文字: 約6.4:1）
    "accent_dark": "#5b3fb0",   # 白地の上の文字・リンク用（約7.5:1）
    "accent_soft": "#f0ecfd",
    "fetchers": ["fetch_ksgu", "fetch_ksga"],
    "groups": ["関西", "関東"],
    "meet_text": {
        "score_term": "勝ち点・順位",
        "team_page_title": "大学ゴルフ 大会別の団体順位",
        "sport_hero": "大学ゴルフの団体リーグ順位を、大会ごとに掲載",
    },
}

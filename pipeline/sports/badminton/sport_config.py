# -*- coding: utf-8 -*-
"""大学バドミントン（団体リーグ戦）の競技定義。config.py の SPORTS と同じ項目。"""
ORDER = 50

SPORT = {
    "name": "バドミントン",
    "form": "league",
    "kicker": "Badminton",
    "team_suffix": "バドミントン部",
    "schema_sport": "Badminton",
    "season_year": 2026,
    # アクセント色（バスケ=オレンジ、陸上=緑、バレー=青紫、ハンド=赤と区別できる水色寄りのティール）。
    "accent": "#1fb5c9",        # ボタン・帯の地色（上にネイビー文字）
    "accent_dark": "#0a6a78",   # 白地の上の文字・リンク用
    "accent_soft": "#e3f6f9",
    "fetchers": ["fetch_bad_kanto", "fetch_bad_kansai"],
    "groups": ["関東男子リーグ", "関東女子リーグ", "関西男子リーグ", "関西女子リーグ"],
}

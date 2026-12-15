# -*- coding: utf-8 -*-
"""大学硬式テニス（団体リーグ戦）の競技定義。config.py の SPORTS と同じ項目。"""
ORDER = 60

SPORT = {
    "name": "硬式テニス",
    "form": "league",
    "kicker": "Tennis",
    "team_suffix": "硬式テニス部",
    "schema_sport": "Tennis",
    "season_year": 2026,
    # アクセント色（バスケ=オレンジ、陸上=緑、バレー=青紫、ハンド=赤、バドミントン=ティールと区別できる黄緑）。
    "accent": "#b5d62c",        # ボタン・帯の地色（上にネイビー文字）
    "accent_dark": "#5a6e0a",   # 白地の上の文字・リンク用
    "accent_soft": "#f3f8de",
    "fetchers": ["fetch_ten_kanto"],
    "groups": ["関東男子リーグ", "関東女子リーグ"],
}

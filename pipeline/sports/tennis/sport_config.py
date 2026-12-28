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
    "accent": "#b7b66d",  # ボタン・帯の地色（上にネイビー文字、4.5:1以上）
    "accent_dark": "#6a6702",  # 文字・リンクと、白文字を載せる地色（4.5:1以上）
    "accent_soft": "#f1f2e1",  # 薄い背景
    "fetchers": ["fetch_ten_kanto"],
    "groups": ["関東男子リーグ", "関東女子リーグ"],
}

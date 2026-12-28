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
    "accent": "#63c0d8",  # ボタン・帯の地色（上にネイビー文字、4.5:1以上）
    "accent_dark": "#005768",  # 文字・リンクと、白文字を載せる地色（4.5:1以上）
    "accent_soft": "#e1f4fa",  # 薄い背景
    "fetchers": ["fetch_bad_kanto", "fetch_bad_kansai"],
    "groups": ["関東男子リーグ", "関東女子リーグ", "関西男子リーグ", "関西女子リーグ"],
}

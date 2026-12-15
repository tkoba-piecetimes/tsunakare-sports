# -*- coding: utf-8 -*-
"""大学卓球（団体リーグ戦）の競技定義。config.py の SPORTS と同じ項目。"""
ORDER = 70

SPORT = {
    "name": "卓球",
    "form": "league",
    "kicker": "Table Tennis",
    "team_suffix": "卓球部",
    "schema_sport": "Table tennis",
    "season_year": 2026,
    # アクセント色（バスケ=オレンジ、陸上=緑、バレー=青紫、ハンド=赤、バドミントン=ティール、テニス=黄緑と区別できるピンク）。
    "accent": "#f06fa6",        # ボタン・帯の地色（上にネイビー文字）
    "accent_dark": "#b01a5f",   # 白地の上の文字・リンク用
    "accent_soft": "#fdebf3",
    "fetchers": ["fetch_tt_kanto", "fetch_tt_kansai"],
    "groups": ["関東男子リーグ", "関東女子リーグ", "関西男子リーグ", "関西女子リーグ"],
}

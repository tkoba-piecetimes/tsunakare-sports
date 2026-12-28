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
    "accent": "#e298b4",  # ボタン・帯の地色（上にネイビー文字、4.5:1以上）
    "accent_dark": "#a14f72",  # 文字・リンクと、白文字を載せる地色（4.5:1以上）
    "accent_soft": "#fdeaf1",  # 薄い背景
    "fetchers": ["fetch_tt_kanto", "fetch_tt_kansai"],
    "groups": ["関東男子リーグ", "関東女子リーグ", "関西男子リーグ", "関西女子リーグ"],
}

# -*- coding: utf-8 -*-
"""大学バレーボールの定義（pipeline/config.py の _load_sport_configs が読み込む）。"""

ORDER = 30

SPORT = {
    "name": "バレーボール",
    "form": "league",
    "kicker": "Volleyball",
    "team_suffix": "バレーボール部",
    "schema_sport": "Volleyball",
    "season_year": 2026,
    # アクセント色（青紫系）。ネイビー文字・白文字との組み合わせでコントラストを確保する。
    "accent": "#a5abed",  # ボタン・帯の地色（上にネイビー文字、4.5:1以上）
    "accent_dark": "#575aa3",  # 文字・リンクと、白文字を載せる地色（4.5:1以上）
    "accent_soft": "#edeffe",  # 薄い背景
    # 取得モジュール（pipeline/sports/volleyball/<module>.py の main()）
    "fetchers": ["fetch_vb_kanto", "fetch_vb_kansai"],
    # 表示する大会グループの順序（meta.json の group と対応）
    "groups": ["関東男子リーグ", "関東女子リーグ", "関西男子リーグ", "関西女子リーグ"],
}

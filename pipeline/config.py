# -*- coding: utf-8 -*-
"""サイト全体の設定と、競技ごとの定義（1か所に集約）。

競技を足すときは SPORTS に1項目を追加し、pipeline/sports/<sport>/ に fetch_*.py を置く。
"""

# ---- サイト全体（仮置き。ここ1行で変えられる） ----
SITE_BASE = "https://sports.tunakare.jp/"   # 仮のURL（未取得・未設定）
SITE_NAME = "ツナカレ スポーツ"               # 仮のサイト名
GA_MEASUREMENT_ID = ""                       # 空ならGA4タグを出さない

# ---- 就活相談の帯（大学ページの末尾にだけ置く） ----
SHUKATSU_URL_TMPL = ("https://shukatsu.tunakare.jp/register?utm_source=sports_{sport}"
                     "&utm_medium=cta&utm_campaign=shukatsu_band")
SHUKATSU_EVENT = "cv_shukatsu_click"

# ---- 競技ごとの定義 ----
SPORTS = {
    "basketball": {
        "name": "バスケットボール",
        "form": "league",
        "kicker": "Basketball",
        "team_suffix": "バスケットボール部",
        "schema_sport": "Basketball",
        "season_year": 2026,
        # アクセント色。文字色(navy)との組み合わせでコントラストを確保する。
        "accent": "#f28c28",        # ボタン・帯の地色（上にネイビー文字: 約7:1）
        "accent_dark": "#b34700",   # 白地の上の文字・リンク用（約5.8:1）
        "accent_soft": "#fdf0e0",
        # 取得モジュール（pipeline/sports/<sport>/<module>.py の main()）
        "fetchers": ["fetch_kanto_men", "fetch_kanto_women", "fetch_intercollege"],
        # 表示する大会グループの順序（meta.json の group と対応）
        "groups": ["関東男子リーグ", "関東女子リーグ", "全国（インカレ）"],
    },
    "track": {
        "name": "陸上競技",
        "kicker": "Track & Field",
        "team_suffix": "陸上競技部",
        "schema_sport": "Track and field athletics",
        "season_year": 2026,
        # 競技のページの型。league=順位表と試合（リーグ型）、meet=大会ごとの対校得点（大会型）
        "form": "meet",
        # アクセント色（バスケのオレンジと区別できる緑）。ネイビー文字・白文字との組み合わせでコントラストを確保する。
        "accent": "#2fb67c",        # ボタン・帯の地色（上にネイビー文字: 約6.7:1）
        "accent_dark": "#0b7a4b",   # 白地の上の文字・リンク用（約5.4:1）
        "accent_soft": "#e6f6ee",
        "fetchers": ["fetch_nihon_ic", "fetch_kanto_ic", "fetch_kansai_ic", "fetch_ekiden"],
        # 表示する大会グループの順序（meta.json の group と対応）
        "groups": ["全国", "関東", "関西", "駅伝"],
    },
    # "volleyball": {...}  ← 追加はここ
}


# ---- 競技ごとの定義を各競技のフォルダから読み込む ----
# pipeline/sports/<sport>/sport_config.py に SPORT = {...}（上の項目と同じ形）を置くと、
# このファイルを直さずに競技を足せる。ORDER（数値）が小さい順に上の定義の後ろへ並ぶ。
def _load_sport_configs():
    import importlib.util
    from pathlib import Path
    found = []
    for f in sorted((Path(__file__).resolve().parent / "sports").glob("*/sport_config.py")):
        key = f.parent.name
        if key in SPORTS:
            continue
        spec = importlib.util.spec_from_file_location(f"sport_config_{key}", f)
        mod = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(mod)
        found.append((getattr(mod, "ORDER", 100), key, mod.SPORT))
    for _, key, sp in sorted(found, key=lambda x: (x[0], x[1])):
        SPORTS[key] = sp


_load_sport_configs()

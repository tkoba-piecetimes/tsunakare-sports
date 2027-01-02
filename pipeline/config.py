# -*- coding: utf-8 -*-
"""サイト全体の設定と、競技ごとの定義（1か所に集約）。

競技を足すときは SPORTS に1項目を追加し、pipeline/sports/<sport>/ に fetch_*.py を置く。
"""
from datetime import datetime, timedelta, timezone

JST = timezone(timedelta(hours=9))


def today_jst(now=None):
    """日本時間の今日。公開環境は UTC で動くため date.today() は使わない。now はタイムゾーン付きの日時。"""
    return (now or datetime.now(timezone.utc)).astimezone(JST).date()


# ---- サイト全体（仮置き。ここ1行で変えられる） ----
SITE_BASE = "https://sports.tunakare.jp/"   # 本番のURL
SITE_NAME = "ツナカレスポーツ"            # サイト名(2027-01-01 高校を含む名前に変更)
GA_MEASUREMENT_ID = "G-4VZD784MP6"                       # 空ならGA4タグを出さない
SHOW_CLUBS = False   # 部の自己紹介(/clubs/)のページと入口を出すか
SHOW_INDIVIDUAL = True   # 大学の個人成績（選手名つき）のページと入口を出すか。申し入れが来たら False にして push するとすべて下がる
SHOW_HIGHSCHOOL = True   # 高校スポーツ(/highschool/)のページと入口を出すか。申し入れが来たら False にして push するとすべて下がる

# ---- お問い合わせの窓口(/contact/) ----
CONTACT_API = "https://shukatsu.tunakare.jp/api/sports-contact"   # 受け取った内容をCRMへ渡すAPI（shukatsu-media）

# ---- 就活相談の帯（大学ページの末尾にだけ置く） ----
SHUKATSU_URL_TMPL = ("https://shukatsu.tunakare.jp/register?utm_source=sports_{sport}"
                     "&utm_medium=cta&utm_campaign=shukatsu_band")
SHUKATSU_EVENT = "cv_shukatsu_click"

# ---- 就活相談バナー（画像）。大学ページと大会ページの末尾に置く ----
SHUKATSU_BANNER_URL_TMPL = ("https://shukatsu.tunakare.jp/register?utm_source=sports_{sport}"
                            "&utm_medium=banner&utm_campaign=shukatsu_banner_general")
SHUKATSU_BANNER_POSITION = "shukatsu_banner_general"
# 競技ごとの画像の代わりの文(画像の文言と同じ)
SHUKATSU_BANNER_ALT = {
    "basketball": "PR ツナカレ就活　バスケットボールが好きな大学生へ　部活に入っていなくても大丈夫。　45分・オンライン・日時を選んで予約　無料で就活相談する",
    "track": "PR ツナカレ就活　陸上競技が好きな大学生へ　部活に入っていなくても大丈夫。　45分・オンライン・日時を選んで予約　無料で就活相談する",
    "volleyball": "PR ツナカレ就活　バレーボールが好きな大学生へ　部活に入っていなくても大丈夫。　45分・オンライン・日時を選んで予約　無料で就活相談する",
    "handball": "PR ツナカレ就活　ハンドボールが好きな大学生へ　部活に入っていなくても大丈夫。　45分・オンライン・日時を選んで予約　無料で就活相談する",
    "badminton": "PR ツナカレ就活　バドミントンが好きな大学生へ　部活に入っていなくても大丈夫。　45分・オンライン・日時を選んで予約　無料で就活相談する",
    "tennis": "PR ツナカレ就活　テニスが好きな大学生へ　部活に入っていなくても大丈夫。　45分・オンライン・日時を選んで予約　無料で就活相談する",
    "tabletennis": "PR ツナカレ就活　卓球が好きな大学生へ　部活に入っていなくても大丈夫。　45分・オンライン・日時を選んで予約　無料で就活相談する",
    "swimming": "PR ツナカレ就活　水泳が好きな大学生へ　部活に入っていなくても大丈夫。　45分・オンライン・日時を選んで予約　無料で就活相談する",
    "golf": "PR ツナカレ就活　ゴルフが好きな大学生へ　部活に入っていなくても大丈夫。　45分・オンライン・日時を選んで予約　無料で就活相談する",
}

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
        "accent": "#e0a176",  # ボタン・帯の地色（上にネイビー文字、4.5:1以上）
        "accent_dark": "#9d571e",  # 文字・リンクと、白文字を載せる地色（4.5:1以上）
        "accent_soft": "#fdede3",  # 薄い背景
        # 取得モジュール（pipeline/sports/<sport>/<module>.py の main()）
        "fetchers": ["fetch_kanto_men", "fetch_kanto_women", "fetch_intercollege"],
        # 表示する大会グループの順序（meta.json の group と対応）
        "groups": ["関東男子リーグ", "関東女子リーグ", "全国（インカレ）"],
        # 競技トップの説明文（省略すると、実際にあるグループ名から作る）
        "scope_text": "関東の男子・女子リーグ戦と全国大会（インカレ）",
        "sport_lead": "関東の男子・女子リーグ戦と全国大会（インカレ）。",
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
        "accent": "#e79b8b",  # ボタン・帯の地色（上にネイビー文字、4.5:1以上）
        "accent_dark": "#9a4737",  # 文字・リンクと、白文字を載せる地色（4.5:1以上）
        "accent_soft": "#ffebe7",  # 薄い背景
        "fetchers": ["fetch_nihon_ic", "fetch_kanto_ic", "fetch_kansai_ic", "fetch_ekiden"],
        # 表示する大会グループの順序（meta.json の group と対応）
        "groups": ["全国", "関東", "関西", "駅伝"],
        # 大会型のページの文言（pipeline/generate_meet.py が読む。競技ごとに書く）
        "meet_text": {
            "score_term": "対校得点",
            "nav_label": "大学陸上競技",
            "footer": "対校得点・順位は各連盟の公式サイトの公開情報をもとに毎日更新しています。掲載内容の確定情報は、各連盟の公式サイトでご確認ください。",
            # 競技トップ
            "sport_h1": "大学陸上競技の対校得点・順位を、大会ごとに毎日更新",
            "sport_sub": "日本インカレ・関東インカレ・関西インカレの男女・部別の対校得点と、全日本大学女子駅伝のチーム成績。全{n_meets}大会・{n_teams}校・{n_tables}の表を掲載。",
            "sport_title": "大学陸上競技の対校得点・順位表",
            "sport_desc": "日本インカレ・関東インカレ・関西インカレの男女・部別の対校得点と、全日本大学女子駅伝のチーム成績を毎日更新。",
            # 大学一覧
            "teams_h1": "大学陸上競技 掲載校一覧",
            "teams_lead": "{n}校。大学名から、大会ごとの順位と対校得点のページに進めます。",
            "teams_desc": "陸上競技の対校得点に載っている{n}校の一覧。",
            # 大学ページ
            "team_h1": "{name} 陸上競技 大会別の順位・対校得点",
            "team_lead": "{name}の{suffix}が、日本インカレ・関東インカレ・関西インカレ・全日本大学女子駅伝の公式の表に載っている大会ごとの順位と得点です。{n_meets}大会・{n_entries}件を掲載しています。",
            "team_desc": "{name}の陸上競技部の大会別の順位と対校得点（日本インカレ・関東インカレ・関西インカレなど）。{n_meets}大会を掲載。",
            "team_result_head": "得点・記録",
            "team_source_what": "対校得点・総合成績",
            "division_term": "男女・部",
            # 大会ページ
            "h1_fmt": "{title} {year}年度の{tail}",
            "tail": "対校得点・順位",
            "what": "男女・部別の大学ごとの対校得点（総合得点と順位）",
            "desc_what": "男女・部別の対校得点と順位",
            "title_tail": "対校得点・順位",
            "source_what": "大学別の対校得点（総合得点と順位）",
            "total_term": "合計得点",
            "tie_note": "同じ得点の大学は、公式の表のとおり同じ順位で表示しています。",
            "abbr_note": "大学名は、公式の表の略称（例: 順大・早大）を正式名称に直して表記しています。",
            "source_label": "対校得点ページ",
            "info_label": "大会情報ページ",
        },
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

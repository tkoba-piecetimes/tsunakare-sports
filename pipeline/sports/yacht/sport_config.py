# -*- coding: utf-8 -*-
"""大学ヨットの定義（pipeline/config.py の _load_sport_configs が読み込む）。データは pipeline/import_mania.py が取り込む。"""

ORDER = 115

SPORT = {
    "name": "ヨット",
    "form": "meet",
    "kicker": "Sailing",
    "team_suffix": "ヨット部",
    "schema_sport": "Sailing",
    "season_year": 2025,
    # アクセント色。ボタン・帯の地色（上にネイビー文字）、白地の文字・リンク用、薄い背景
    "accent": "#5ec4c4",  # ボタン・帯の地色（上にネイビー文字、4.5:1以上）
    "accent_dark": "#017272",  # 文字・リンクと、白文字を載せる地色（4.5:1以上）
    "accent_soft": "#e0f5f5",  # 薄い背景
    "fetchers": [],
    "groups": ["北海道水域", "東北水域", "関東水域", "中部水域", "近畿北陸水域", "関西水域", "中国水域", "四国水域", "九州水域"],
    # 大会型のページの文言（pipeline/generate_meet.py が読む）
    "meet_text": {
        "score_term": "団体得点",
        "nav_label": "大学ヨット",
        "footer": "団体順位と得点は各学生ヨット連盟の公式サイトの公開情報をもとにしています。掲載内容の確定情報は、各連盟の公式サイトでご確認ください。",
        "team_h1": "{name} ヨット 大会別の順位",
        "team_result_head": "団体得点",
        "teams_h1": "大学ヨット 掲載校一覧",
        "teams_lead": "{n}校。大学名から、大会ごとの順位のページに進めます。",
        "teams_desc": "ヨットの大会の成績表に載っている{n}校の一覧。",
        "team_source_what": "大学ごとの団体順位と団体得点",
        "total_term": "団体得点",
        "what": "大学ごとの団体順位と団体得点",
        "desc_what": "大学ごとの団体順位と団体得点",
        "source_what": "大学ごとの団体順位と団体得点",
        "sport_sub": "水域ごとの大会の、470級・スナイプ級の団体順位と得点。全{n_meets}大会・{n_teams}校・{n_tables}の表を掲載。",
        "sport_h1": "大学ヨットの団体順位を、水域ごとに掲載",
        "sport_title": "大学ヨットの水域別の団体順位表",
        "sport_desc": "全国の水域ごとの大会の、470級・スナイプ級の団体順位と団体得点。",
        "team_lead": "{name}の{suffix}が、水域ごとの大会の団体順位の表に載っている成績です。{n_meets}大会・{n_entries}件を掲載しています。",
        "team_desc": "{name}のヨット部の水域大会の団体順位と団体得点。{n_meets}大会を掲載。",
        "division_term": "クラス",
        "h1_fmt": "{name_year}の{tail}",
        "tail": "団体順位",
        "title_tail": "団体順位・得点",
        "tie_note": "順位は公式の成績表のとおりです。",
        "abbr_note": "大学名は正式名称で表記しています。",
        "source_label": "公式の成績表",
        "info_label": "連盟の成績掲載ページ",
    },
}

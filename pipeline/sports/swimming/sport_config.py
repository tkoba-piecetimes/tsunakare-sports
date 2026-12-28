# -*- coding: utf-8 -*-
"""大学水泳（競泳）の競技定義。config.py の _load_sport_configs が読み込む。"""

ORDER = 80

SPORT = {
    "name": "水泳",
    "kicker": "Swimming",
    "team_suffix": "水泳部",
    "schema_sport": "Swimming",
    "season_year": 2026,
    # 大会型（大会ごとの学校対抗得点）
    "form": "meet",
    # アクセント色（バスケのオレンジ・陸上の緑と区別できる水色系）。
    "accent": "#77b9e8",  # ボタン・帯の地色（上にネイビー文字、4.5:1以上）
    "accent_dark": "#0d70a4",  # 文字・リンクと、白文字を載せる地色（4.5:1以上）
    "accent_soft": "#e4f3fe",  # 薄い背景
    "fetchers": ["fetch_swim_g"],
    "groups": ["全国", "関東"],
    # 大会型のページの文言（pipeline/generate_meet.py が読む）
    "meet_text": {
        "score_term": "学校対抗得点",
        "nav_label": "大学水泳",
        "footer": "学校対抗得点・順位は日本水泳連盟 学生委員会の公式サイトの公開情報をもとに毎日更新しています。掲載内容の確定情報は、公式サイトでご確認ください。",
        "sport_h1": "大学水泳の学校対抗得点・順位を、大会ごとに毎日更新",
        "sport_sub": "{names}の男女別の学校対抗得点と順位。全{n_meets}大会・{n_teams}校・{n_tables}の表を掲載。",
        "sport_title": "大学水泳の学校対抗得点・順位表",
        "sport_desc": "{names}の学校対抗得点と順位を、男女別に毎日更新。",
        "teams_h1": "大学水泳 掲載校一覧",
        "teams_lead": "{n}校。大学名から、大会ごとの順位と学校対抗得点のページに進めます。",
        "teams_desc": "水泳の学校対抗得点に載っている{n}校の一覧。",
        "team_h1": "{name} 水泳 大会別の順位・学校対抗得点",
        "team_lead": "{name}の{suffix}が、{names}の公式の表に載っている大会ごとの順位と学校対抗得点です。{n_meets}大会・{n_entries}件を掲載しています。",
        "team_desc": "{name}の水泳部の大会別の順位と学校対抗得点（{names}）。{n_meets}大会を掲載。",
        "team_result_head": "学校対抗得点",
        "team_source_what": "学校対抗得点",
        "division_term": "男女・部",
        "h1_fmt": "{title} {year}年度の{tail}",
        "tail": "学校対抗得点・順位",
        "what": "男女別の大学ごとの学校対抗得点と順位",
        "desc_what": "男女別の学校対抗得点と順位",
        "title_tail": "学校対抗得点・順位",
        "source_what": "大学別の学校対抗得点と順位",
        "total_term": "学校対抗得点",
        "tie_note": "同じ得点の大学は、公式の表のとおり同じ順位で表示しています。",
        "abbr_note": "大学名は、公式の表の略称（例: 明治大・神奈川大）を正式名称に直して表記しています。",
        "source_label": "学校対抗得点ページ",
        "source_label_pdf": "公式の成績表(PDF)",
        "info_label": "学校対抗得点の一覧ページ",
    },
}

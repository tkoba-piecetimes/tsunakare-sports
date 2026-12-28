# -*- coding: utf-8 -*-
"""大学ゴルフ（団体リーグ・ブロック対抗戦の順位）の競技定義。config.py の _load_sport_configs が読み込む。"""

ORDER = 90

SPORT = {
    "name": "ゴルフ",
    "kicker": "Golf",
    "team_suffix": "ゴルフ部",
    "schema_sport": "Golf",
    "season_year": 2026,
    "form": "meet",
    # アクセント色（バスケのオレンジ・陸上の緑・水泳の水色と区別できる紫系）。
    "accent": "#9dbe7d",  # ボタン・帯の地色（上にネイビー文字、4.5:1以上）
    "accent_dark": "#385800",  # 文字・リンクと、白文字を載せる地色（4.5:1以上）
    "accent_soft": "#ebf3e4",  # 薄い背景
    "fetchers": ["fetch_ksgu", "fetch_ksga"],
    "groups": ["関西", "関東"],
    # 大会型のページの文言（pipeline/generate_meet.py が読む）。勝ち点の無い表（順位のみ）には _ranked の文言を使う
    "meet_text": {
        "score_term": "勝ち点",
        "nav_label": "大学ゴルフ",
        "footer": "団体順位・勝ち点は各学生ゴルフ連盟の公式サイトの公開情報をもとに毎日更新しています。掲載内容の確定情報は、各連盟の公式サイトでご確認ください。",
        "sport_h1": "大学ゴルフの団体順位を、大会ごとに毎日更新",
        "sport_sub": "{names}の大学別の順位。勝ち点の記載がある大会は勝ち点つきです。全{n_meets}大会・{n_teams}校・{n_tables}の表を掲載。",
        "sport_title": "大学ゴルフの団体順位表",
        "sport_desc": "{names}の大学別の順位と、表に記載のある大会の勝ち点を毎日更新。",
        "teams_h1": "大学ゴルフ 掲載校一覧",
        "teams_lead": "{n}校。大学名から、大会ごとの団体順位のページに進めます。",
        "teams_desc": "ゴルフの団体順位に載っている{n}校の一覧。",
        "team_h1": "{name} ゴルフ 大会別の団体順位",
        "team_lead": "{name}の{suffix}が、{names}の公式の表に載っている大会ごとの順位です。{n_meets}大会・{n_entries}件を掲載しています。",
        "team_desc": "{name}のゴルフ部の大会別の団体順位（{names}）。{n_meets}大会を掲載。",
        "team_result_head": "勝ち点",
        "team_source_what": "団体順位（勝ち点の記載がある大会は勝ち点）",
        "division_term": "男女・部・ブロック",
        "h1_fmt": "{name_year} {tail}",
        "tail": "勝ち点・順位",
        "tail_ranked": "大学別の順位",
        "what": "大学ごとの勝ち点と順位",
        "what_ranked": "大学ごとの順位",
        "desc_what": "大学別の勝ち点と順位",
        "desc_what_ranked": "大学別の順位",
        "title_tail": "勝ち点・順位",
        "title_tail_ranked": "大学別の順位",
        "source_what": "大学別の勝ち点と順位",
        "source_what_ranked": "大学別の順位",
        "total_term": "勝ち点",
        "tie_note": "同じ勝ち点の大学は、公式の表のとおり同じ順位で表示しています。",
        "abbr_note": "大学名は、公式の表の略称を正式名称に直して表記しています。",
        "source_label": "公式の成績表",
        "source_label_pdf": "公式の成績表(PDF)",
        "info_label": "連盟の成績掲載ページ",
    },
}

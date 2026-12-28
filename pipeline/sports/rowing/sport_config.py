# -*- coding: utf-8 -*-
"""大学ローイングの定義（pipeline/config.py の _load_sport_configs が読み込む）。データは pipeline/import_mania.py が取り込む。"""

ORDER = 114

SPORT = {
    "name": "ローイング",
    "form": "meet",
    "kicker": "Rowing",
    "team_suffix": "ローイング部",
    "schema_sport": "Rowing",
    "season_year": 2025,
    # アクセント色。ボタン・帯の地色（上にネイビー文字）、白地の文字・リンク用、薄い背景
    "accent": "#8bb3ed",  # ボタン・帯の地色（上にネイビー文字、4.5:1以上）
    "accent_dark": "#184381",  # 文字・リンクと、白文字を載せる地色（4.5:1以上）
    "accent_soft": "#e8f1fe",  # 薄い背景
    "fetchers": [],
    "groups": ["全日本大学選手権"],
    # 大会型のページの文言（pipeline/generate_meet.py が読む）
    "meet_text": {
        "score_term": "記録タイム",
        "nav_label": "大学ローイング",
        "footer": "順位と記録は日本ローイング協会の公式サイトの公開情報をもとにしています。掲載内容の確定情報は、協会の公式サイトでご確認ください。",
        "team_h1": "{name} ローイング 大会別の順位",
        "team_result_head": "記録",
        "teams_h1": "大学ローイング 掲載校一覧",
        "teams_lead": "{n}校。大学名から、大会ごとの順位のページに進めます。",
        "teams_desc": "ローイングの大会の成績表に載っている{n}校の一覧。",
        "team_source_what": "決勝Aの順位と記録",
        "total_term": "記録タイム",
        "what": "決勝Aの順位と記録",
        "desc_what": "決勝Aの順位と記録",
        "source_what": "決勝Aの順位と記録",
        "sport_sub": "全日本大学ローイング選手権大会の種目ごとの決勝Aの順位と記録。全{n_meets}大会・{n_teams}校・{n_tables}の表を掲載。",
        "sport_h1": "大学ローイングの順位と記録を、種目ごとに掲載",
        "sport_title": "大学ローイングの全日本大学選手権の順位と記録",
        "sport_desc": "全日本大学ローイング選手権大会の種目ごとの決勝Aの順位と記録を、年度ごとに掲載。",
        "team_lead": "{name}の{suffix}が、全日本大学ローイング選手権大会の決勝Aに出た種目の順位と記録です。{n_meets}大会・{n_entries}件を掲載しています。",
        "team_desc": "{name}のローイング部の全日本大学選手権の順位と記録。{n_meets}大会を掲載。",
        "division_term": "種目",
        "record_head": "記録タイム",
        "h1_fmt": "{title} {year}年度の{tail}",
        "tail": "順位と記録",
        "title_tail": "順位・記録",
        "tie_note": "",
        "abbr_note": "大学名は正式名称で表記しています。",
        "source_label": "大会の公式結果ページ",
        "info_label": "大会の公式結果ページ",
    },
}

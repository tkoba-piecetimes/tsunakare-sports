# -*- coding: utf-8 -*-
"""大会のページの題名・見出しに使う名前を作る。競技名を入れ、検索で使われる言い方に寄せる。

例: 関東男子 1部 → 関東大学バスケ 男子1部 ／ 全国 インカレ女子 → インカレバスケ女子
部活マニアにある競技（SHORT に無い競技）は、もとの名前のまま返す。
"""
import re

SHORT = {"basketball": "バスケ", "tabletennis": "卓球", "volleyball": "バレー", "tennis": "テニス",
         "badminton": "バドミントン", "handball": "ハンドボール"}
MEET_SHORT = {"track": "陸上", "swimming": "水泳"}


def league_name(sport, name):
    """リーグ型の大会名に競技名を入れる。"""
    s = SHORT.get(sport)
    if not s:
        return name
    m = re.fullmatch(r"全国 インカレ(男子|女子)", name)
    if m:
        return f"インカレ{s}{m.group(1)}"
    m = re.fullmatch(r"(関東|関西)(男子|女子)リーグ (\d{4}年度[春秋]季) (.+)", name)   # ハンドボール
    if m:
        return f"{m.group(1)}大学{s} {m.group(2)}{m.group(4)} {m.group(3)}"
    m = re.fullmatch(r"(関東|関西)(男子|女子) (.+)", name)
    if m:
        gap = " " if m.group(3)[0] in "春秋" else ""
        return f"{m.group(1)}大学{s} {m.group(2)}{gap}{m.group(3)}"
    return name if s in name else f"大学{s} {name}"   # 新しい形の大会名が増えても競技名は必ず入る


def meet_label(sport, label):
    """大会型の短い大会名（例: 関東インカレ2026）に競技名を入れる。"""
    if sport == "golf":
        return label if "ゴルフ" in label else f"大学ゴルフ {label}"
    s = MEET_SHORT.get(sport)
    if not s or s in label or "駅伝" in label:
        return label
    m = re.fullmatch(r"(.+?)(\d{4})", label)
    return f"{m.group(1)} {s} {m.group(2)}" if m else f"{label} {s}"

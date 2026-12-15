# -*- coding: utf-8 -*-
"""水泳の学校対抗得点表の大学名を正式名称にそろえる。

陸上の pipeline/sports/track/names.py（略称→正式名称の表と、末尾の「大」→「大学」の規則）を読み込んで使い、
水泳の表にだけ出る略称（「日本女子体大」など）をここで足す。陸上のファイルは変更しない。
"""
import importlib.util
from pathlib import Path

_p = Path(__file__).resolve().parents[1] / "track" / "names.py"
_spec = importlib.util.spec_from_file_location("track_names_for_swim", _p)
_track = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(_track)

# 水泳の表の略称 → 正式名称（陸上の表に無いもの）
EXTRA = {
    "日本女子体大": "日本女子体育大学", "東京女子体大": "東京女子体育大学",
    "東京医歯大": "東京医科歯科大学", "お茶の水女大": "お茶の水女子大学",
    "防衛大": "防衛大学校", "防衛医科大": "防衛医科大学校",
    "国際医福大": "国際医療福祉大学",
}


def normalize_team(raw: str) -> str:
    raw = raw.strip()
    if raw in EXTRA:
        return EXTRA[raw]
    return _track.normalize_team(raw)

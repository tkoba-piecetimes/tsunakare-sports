# -*- coding: utf-8 -*-
"""ゴルフの順位表の大学名を正式名称にそろえる。

陸上の pipeline/sports/track/names.py の規則（略称→正式名称、末尾の「大」→「大学」）を読み込んで使う。
連盟のPDFは正式名称で書かれているため、通常はそのまま返る。陸上のファイルは変更しない。
"""
import importlib.util
from pathlib import Path

_p = Path(__file__).resolve().parents[1] / "track" / "names.py"
_spec = importlib.util.spec_from_file_location("track_names_for_golf", _p)
_track = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(_track)

# 表記ゆれ（バスケ・陸上と同じスラッグにそろえるため）
EXTRA = {"白鴎大学": "白鷗大学", "國學院大学": "國學院大學"}


def normalize_team(raw: str) -> str:
    raw = raw.strip()
    raw = EXTRA.get(raw, raw)
    return _track.normalize_team(raw)

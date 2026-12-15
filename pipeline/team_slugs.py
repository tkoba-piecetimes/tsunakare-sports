# -*- coding: utf-8 -*-
"""大学名 → URLスラッグ。手動の対応表 → pykakasiのローマ字化 → ハッシュ の順に解決する。"""
import hashlib
import re
import sys

TEAM_SLUGS = {
    "國學院大學": "kokugakuin",
    "白鷗大学": "hakuoh",
    "日本ウェルネススポーツ大学": "nihon-wellness-sports",
    "北海道教育大学岩見沢校": "hokkaido-kyoiku-iwamizawa",
    "東海大学札幌キャンパス": "tokai-sapporo",
    "東海大学九州": "tokai-kyushu",
}

_kks = None


def _romaji(name: str):
    global _kks
    try:
        if _kks is None:
            import pykakasi
            _kks = pykakasi.kakasi()
        base = re.sub(r"(大学校|大学院|大學|大学|大)$", "", name.strip())
        base = base.replace("大学", "")
        s = "-".join(x["hepburn"] for x in _kks.convert(base))
        s = re.sub(r"[^a-z0-9]+", "-", s.lower()).strip("-")
        s = s.replace("ou", "o").replace("uu", "u")  # 長音を詰める（toukai→tokai）
        return s or None
    except Exception:
        return None


def slug_for(team: str) -> str:
    if team in TEAM_SLUGS:
        return TEAM_SLUGS[team]
    r = _romaji(team)
    if r:
        return r
    print(f"[warn] スラッグ生成不可: {team}", file=sys.stderr)
    return "team-" + hashlib.md5(team.encode("utf-8")).hexdigest()[:8]

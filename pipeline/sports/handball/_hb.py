# -*- coding: utf-8 -*-
"""ハンドボールの取得・保存の共通部品。

保存形式はバスケットボール（pipeline/sports/basketball/_cms.py）と同じ
meta / matches / standings / teams の4つのJSON。取得するのは対戦校・スコア・順位表のみで、
個人名（得点ランキングなど）は読み取らない。
"""
import json
import re
import sys
import time
import urllib.request
from datetime import datetime, timezone, timedelta
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[2]))
from common import Fetcher, UA, INTERVAL  # noqa: E402

ROOT = Path(__file__).resolve().parents[3]
DATA = ROOT / "data" / "handball" / "leagues"
JST = timezone(timedelta(hours=9))


class BinFetcher(Fetcher):
    """Fetcher と同じ間隔・同一URL再取得なしで、PDFなどのバイト列を取る。"""

    def get_bytes(self, url: str, retries: int = 2) -> bytes:
        key = "bin:" + url
        if key in self._cache:
            return self._cache[key]
        for attempt in range(retries):
            wait = INTERVAL - (time.time() - self._last)
            if wait > 0:
                time.sleep(wait)
            self._last = time.time()
            req = urllib.request.Request(url, headers={"User-Agent": UA})
            try:
                with urllib.request.urlopen(req, timeout=60) as res:
                    raw = res.read()
                self.requests += 1
                self._cache[key] = raw
                return raw
            except Exception as e:
                if attempt == retries - 1:
                    raise
                print(f"[warn] fetch failed ({e}); retry", file=sys.stderr)
                time.sleep(10 * (attempt + 1))


def finish_standings(rows):
    """games/win_rate など generate_site が読む項目を補う。引き分けがあるため勝率は出さない。"""
    for r in rows:
        r.setdefault("draws", 0)
        r["games"] = r["wins"] + r["draws"] + r["losses"] if r.get("games") is None else r["games"]
        r["win_rate_official"] = None
        r["win_rate"] = None
        r["win_rate_is_computed"] = False
    return rows


def save_league(code, meta, matches, standings):
    """取得に成功した場合だけ保存する。既存より極端に減っている場合は既存を維持する。"""
    d = DATA / code
    # 引き分け（ハンドボールにはある）は、共通の生成処理が勝敗を前提にしているため matches.json には入れず、
    # draws.json に別保存する（共通側が引き分けに対応したら matches.json に戻す）。
    draws = [m for m in matches if m["status"] == "played" and m["home_score"] == m["away_score"]]
    all_matches = matches
    matches = [m for m in matches if m not in draws]
    old = d / "matches.json"
    if old.exists():
        prev = json.loads(old.read_text(encoding="utf-8"))
        if prev and len(matches) < len(prev) * 0.5:
            print(f"[warn] {code}: 試合数が半分未満のため既存を維持", file=sys.stderr)
            return False
    d.mkdir(parents=True, exist_ok=True)
    teams = sorted({m["home"] for m in all_matches} | {m["away"] for m in all_matches}
                   | {s["team"] for s in standings})
    meta = dict(meta, code=code, draws_excluded=len(draws), fetched_at=datetime.now(JST).isoformat(timespec="seconds"))
    for name, obj in (("meta", meta), ("matches", matches), ("draws", draws), ("standings", standings), ("teams", teams)):
        (d / f"{name}.json").write_text(json.dumps(obj, ensure_ascii=False, indent=1), encoding="utf-8")
    return True

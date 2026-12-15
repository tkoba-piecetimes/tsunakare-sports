# -*- coding: utf-8 -*-
"""硬式テニス用の共通処理（PDFの取得・大学名の正規化・リーグの保存）。

取得するのは大学名・勝敗・団体スコア（例 3-2）・順位だけ。選手の氏名は読まず、保存しない。
保存形式はバスケットボール（pipeline/sports/basketball/_cms.py）と同じ meta/matches/standings/teams。
"""
import json
import re
import sys
import time
import urllib.parse
import urllib.request
from datetime import datetime, timezone, timedelta
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[2]))
from common import INTERVAL, UA  # noqa: E402

SPORT = "tennis"
ROOT = Path(__file__).resolve().parents[3]
DATA = ROOT / "data" / SPORT / "leagues"
JST = timezone(timedelta(hours=9))

_FW = str.maketrans("０１２３４５６７８９－―‐", "0123456789---")

EXC = {
    "日体大": "日本体育大学", "日本体育大": "日本体育大学", "日本体育大学": "日本体育大学",
    "東京外語大": "東京外国語大学", "東京女体大": "東京女子体育大学", "日本女体大": "日本女子体育大学",
    "国際医福大": "国際医療福祉大学", "神奈川工大": "神奈川工科大学",
    "白鴎大": "白鷗大学", "防衛大": "防衛大学校", "防衛大学": "防衛大学校", "白鴎大学": "白鷗大学", "白鷗大": "白鷗大学",
    "國學院大": "國學院大學", "國學院大学": "國學院大學", "國學院大學": "國學院大學",
    "大阪経法大": "大阪経済法科大学", "関西医大": "関西医科大学", "兵庫県立大学姫路": "兵庫県立大学",
    "兵庫県立大学神戸": "兵庫県立大学",
}


def hw(s: str) -> str:
    """全角数字・ハイフンを半角に。"""
    return s.translate(_FW)


def norm_team(name: str) -> str:
    n = re.sub(r"[\s　]+", "", name)
    if n in EXC:
        return EXC[n]
    if n.endswith("大学校") or n.endswith("大学"):
        return n
    if n.endswith("大"):
        return n + "学"
    return n


def quote_url(url: str) -> str:
    p = urllib.parse.urlsplit(url)
    return urllib.parse.urlunsplit((p.scheme, p.netloc, urllib.parse.quote(p.path, safe="/%"),
                                    p.query, p.fragment))


class BinFetcher:
    """Fetcher と同じ作法（間隔 INTERVAL 秒・同じURLは二度取らない・ブラウザ風UA）でバイナリを取る。"""

    def __init__(self):
        self._cache: dict[str, bytes] = {}
        self._last = 0.0
        self.requests = 0

    def get(self, url: str, retries: int = 2) -> bytes:
        if url in self._cache:
            return self._cache[url]
        for attempt in range(retries):
            wait = INTERVAL - (time.time() - self._last)
            if wait > 0:
                time.sleep(wait)
            self._last = time.time()
            req = urllib.request.Request(quote_url(url), headers={"User-Agent": UA})
            try:
                with urllib.request.urlopen(req, timeout=60) as res:
                    raw = res.read()
                self.requests += 1
                self._cache[url] = raw
                return raw
            except Exception as e:  # noqa: BLE001
                if attempt == retries - 1:
                    raise
                print(f"[warn] fetch failed ({e}); retry", file=sys.stderr)
                time.sleep(10 * (attempt + 1))
        raise RuntimeError("unreachable")


def build_round_robin(teams: list[str], cells: dict, ranks: dict, *, tag: str = ""):
    """総当たりの表から matches / standings を作る。

    cells[(i, j)] = (行の大学の得点, 列の大学の得点)。勝敗は団体スコアの大小から数える。
    ranks[i] = 公式の順位。
    """
    matches, warn = [], []
    n = len(teams)
    k = 0
    for i in range(n):
        for j in range(i + 1, n):
            a, b = cells.get((i, j), (None, None)), cells.get((j, i), (None, None))
            if a[0] is None and b[0] is None:
                continue
            if a[0] is None:
                a = (b[1], b[0])
            elif b[0] is not None and (a[0], a[1]) != (b[1], b[0]):
                warn.append(f"{tag} {teams[i]}-{teams[j]}: {a} と {b} が食い違う")
            k += 1
            matches.append({"no": str(k), "date": None, "time": None, "venue": None,
                            "home": teams[i], "away": teams[j], "quarters": [],
                            "status": "played", "home_score": a[0], "away_score": a[1], "id": f"m{k:02d}"})
    wl = {t: [0, 0] for t in teams}
    for m in matches:
        if m["home_score"] > m["away_score"]:
            wl[m["home"]][0] += 1
            wl[m["away"]][1] += 1
        elif m["home_score"] < m["away_score"]:
            wl[m["away"]][0] += 1
            wl[m["home"]][1] += 1
    standings = []
    for i, t in enumerate(teams):
        w, l = wl[t]
        g = w + l
        standings.append({"team": t, "rank": ranks.get(i), "wins": w, "losses": l,
                          "win_rate_official": None, "points": None, "games": g,
                          "win_rate": f"{w / g:.3f}" if g else None, "win_rate_is_computed": g > 0})
    standings.sort(key=lambda s: (s["rank"] is None, s["rank"] or 0))
    return matches, standings, warn


def save_league(code: str, meta: dict, matches: list[dict], standings: list[dict]) -> bool:
    """取得に成功した場合だけ保存する。既存より極端に減っている場合は既存を維持する。"""
    d = DATA / code
    old = d / "matches.json"
    if old.exists():
        prev = json.loads(old.read_text(encoding="utf-8"))
        if prev and len(matches) < len(prev) * 0.5:
            print(f"[warn] {code}: 試合数が半分未満({len(matches)}<{len(prev)})のため既存を維持", file=sys.stderr)
            return False
    d.mkdir(parents=True, exist_ok=True)
    teams = sorted({m["home"] for m in matches} | {m["away"] for m in matches}
                   | {s["team"] for s in standings})
    meta = dict(meta, code=code, fetched_at=datetime.now(JST).isoformat(timespec="seconds"))
    for name, obj in (("meta", meta), ("matches", matches), ("standings", standings), ("teams", teams)):
        (d / f"{name}.json").write_text(json.dumps(obj, ensure_ascii=False, indent=1), encoding="utf-8")
    return True


def build_from_matches(matches: list[dict], ranks: dict):
    """対戦の一覧（団体スコア）から勝敗を数えて順位表を作る。ranks[大学名] = 公式の順位（無ければ勝敗順）。"""
    teams = sorted({m["home"] for m in matches} | {m["away"] for m in matches})
    wl = {t: [0, 0] for t in teams}
    for m in matches:
        if m["status"] != "played" or m["home_score"] == m["away_score"]:
            continue
        w, l = (m["home"], m["away"]) if m["home_score"] > m["away_score"] else (m["away"], m["home"])
        wl[w][0] += 1
        wl[l][1] += 1
    rows = []
    for t in teams:
        w, l = wl[t]
        g = w + l
        rows.append({"team": t, "rank": ranks.get(t), "wins": w, "losses": l,
                     "win_rate_official": None, "points": None, "games": g,
                     "win_rate": f"{w / g:.3f}" if g else None, "win_rate_is_computed": g > 0})
    # 最終順位PDFは入替戦の結果を反映した所属で書かれているため、入替戦で所属が変わった大学は表に載らない。
    # その大学には、載っている大学に使われていない順位の数字を、勝敗の順に割り当てる（rank_inferred=True）。
    used = {r["rank"] for r in rows if r["rank"] is not None}
    free = sorted(set(range(1, len(rows) + 1)) - used)
    pd = {t: 0 for t in teams}  # 団体スコアの得失差（同じ勝敗のときの並びに使う）
    h2h = {}
    for m in matches:
        if m["status"] == "played":
            pd[m["home"]] += m["home_score"] - m["away_score"]
            pd[m["away"]] += m["away_score"] - m["home_score"]
            h2h[(m["home"], m["away"])] = m["home_score"] - m["away_score"]
            h2h[(m["away"], m["home"])] = m["away_score"] - m["home_score"]

    def order(r):
        tied = [x for x in rows if x["wins"] == r["wins"]]
        direct = sum(1 for x in tied if x is not r and h2h.get((r["team"], x["team"]), 0) > 0) if len(tied) == 2 else 0
        return (-r["wins"], -direct, -pd[r["team"]], r["team"])

    unranked = sorted((r for r in rows if r["rank"] is None), key=order)
    if unranked and len(unranked) == len(free):
        for r, k in zip(unranked, free):
            r["rank"] = k
            r["rank_inferred"] = True
    elif any(r["rank"] is None for r in rows):
        rows.sort(key=order)
        for i, r in enumerate(rows, 1):
            r["rank"] = i
            r["rank_inferred"] = True
    rows.sort(key=lambda r: r["rank"])
    return rows

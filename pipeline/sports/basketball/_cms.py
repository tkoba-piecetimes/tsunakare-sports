# -*- coding: utf-8 -*-
"""kcbbf.jp / kanjyo.com / jubf.jp が共通で使っているHTML（同じCMS）の解析と保存。

取得するのは 日付・時間・会場・対戦校・スコア（ピリオド別と合計）と順位表のみ。
BOXスコア（/game/detail/…）と個人成績ページは取得しない（選手の個人名を扱わない）。
"""
import json
import re
import sys
from datetime import date, datetime, timezone, timedelta
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[2]))
from common import Fetcher, strip_comments, strip_tags  # noqa: E402

ROOT = Path(__file__).resolve().parents[3]
DATA = ROOT / "data" / "basketball" / "leagues"
JST = timezone(timedelta(hours=9))

# 連盟サイト間の表記ゆれ（鴎/鷗）を大学の正式表記に寄せる
NAME_FIX = {"白鴎大学": "白鷗大学"}


def norm_team(name: str) -> str:
    name = name.strip()
    return NAME_FIX.get(name, name)


def parse_options(html: str, select_class: str = "select-league") -> list[tuple[str, str]]:
    m = re.search(r'<select class="%s">(.*?)</select>' % select_class, html, re.S)
    if not m:
        return []
    return [(v, strip_tags(t)) for v, t in
            re.findall(r'<option value="([^"]*)"[^>]*>(.*?)</option>', m.group(1), re.S)]


def parse_ranking(html: str) -> list[dict]:
    """順位表。列は見出し行から判定する（勝率の列／勝ち点の列がある連盟とない連盟がある）。"""
    html = strip_comments(html)
    m = re.search(r'<table class="league-ranking">(.*?)</table>', html, re.S)
    if not m:
        return []
    t = m.group(1)
    heads = [strip_tags(h) for h in re.findall(r"<th[^>]*>(.*?)</th>", t, re.S)]
    colmap = {"順位": "rank", "大学": "team", "勝": "wins", "負": "losses",
              "勝率": "win_rate", "勝ち点": "points"}
    cols = [colmap.get(h, h) for h in heads]
    body = t[t.find("<tbody"):]
    rows = []
    for tr in re.findall(r"<tr[^>]*>(.*?)</tr>", body, re.S):
        cells = [strip_tags(c) for c in re.findall(r"<td[^>]*>(.*?)</td>", tr, re.S)]
        if len(cells) < len(cols):
            continue
        d = dict(zip(cols, cells))
        row = {"team": norm_team(d["team"]),
               "rank": int(d["rank"]) if d.get("rank", "").isdigit() else None,
               "wins": int(d["wins"]), "losses": int(d["losses"]),
               "win_rate_official": d.get("win_rate") or None,
               "points": int(d["points"]) if d.get("points", "").isdigit() else None}
        rows.append(row)
    # 順位の列が無い連盟（関東女子）は、公式表の並び順を順位として扱う
    rank_from_order = any(r["rank"] is None for r in rows)
    if rank_from_order:
        for i, r in enumerate(rows, 1):
            r["rank"] = i
    for r in rows:
        g = r["wins"] + r["losses"]
        r["games"] = g
        r["win_rate"] = (r["win_rate_official"] or
                         (f"{r['wins'] / g:.3f}" if g else None))
        r["win_rate_is_computed"] = not r["win_rate_official"] and g > 0
    return rows, rank_from_order


def _pair(cell: str):
    parts = re.split(r"<br\s*/?>", cell)
    vals = [strip_tags(p) for p in parts]
    return vals


def parse_schedule(html: str, season_year: int) -> list[dict]:
    html = strip_comments(html)
    matches = []
    for wrap in re.split(r'<div class="game-date-wrap', html)[1:]:
        dm = re.search(r'<h3 class="game-date">\s*(\d+)月(\d+)日', wrap)
        if not dm:
            continue
        mo, dd = int(dm.group(1)), int(dm.group(2))
        year = season_year + 1 if mo <= 3 else season_year
        try:
            iso = date(year, mo, dd).isoformat()
        except ValueError:
            iso = None
        for tr in re.findall(r'<tr class="game-row[^"]*">(.*?)</tr>', wrap, re.S):
            cells = re.findall(r"<td[^>]*>(.*?)</td>", tr, re.S)
            if len(cells) < 11:
                continue
            no = strip_tags(cells[0])
            venue = strip_tags(cells[1])
            tm = strip_tags(cells[2])
            teams = [norm_team(x) for x in _pair(cells[3]) if x]
            if len(teams) != 2:
                continue
            quarters = []
            for c in cells[4:10]:
                p = _pair(c)
                if len(p) == 2 and p[0].isdigit() and p[1].isdigit():
                    quarters.append([int(p[0]), int(p[1])])
            tot = _pair(cells[10])
            m = {"no": no, "date": iso, "time": tm if re.fullmatch(r"\d{1,2}:\d{2}", tm) else None,
                 "venue": venue or None, "home": teams[0], "away": teams[1],
                 "quarters": quarters}
            if len(tot) == 2 and tot[0].isdigit() and tot[1].isdigit():
                m.update(status="played", home_score=int(tot[0]), away_score=int(tot[1]))
            else:
                raw = " ".join(x for x in tot if x)
                m.update(status="scheduled" if not raw else "other",
                         home_score=None, away_score=None, note=raw or None)
            matches.append(m)
    # 試合ID（リーグ内で一意）
    seen = {}
    for m in matches:
        base = re.sub(r"[^0-9A-Za-z-]", "", m["no"]) or "x"
        n = seen.get(base, 0)
        seen[base] = n + 1
        m["id"] = base if n == 0 else f"{base}-{n + 1}"
    return matches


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


def league_code(prefix: str, label: str, league_id: str) -> str:
    """選択肢の表記からURL用コードを作る。判定できないものはIDで安定させる。"""
    m = re.fullmatch(r"(\d)部", label)
    if m:
        return f"{prefix}-{m.group(1)}"
    m = re.fullmatch(r"(\d)部([A-D])ブロック", label)
    if m:
        return f"{prefix}-{m.group(1)}{m.group(2).lower()}"
    m = re.fullmatch(r"(\d)部(上位|下位)リーグ", label)
    if m:
        return f"{prefix}-{m.group(1)}-{'upper' if m.group(2) == '上位' else 'lower'}"
    m = re.fullmatch(r"(\d)部2次リーグ", label)
    if m:
        return f"{prefix}-{m.group(1)}-2nd"
    m = re.fullmatch(r"(\d)部入れ替え戦", label)
    if m:
        return f"{prefix}-{m.group(1)}-playoff"
    m = re.fullmatch(r"(\d)部順位決定戦", label)
    if m:
        return f"{prefix}-{m.group(1)}-final"
    return f"{prefix}-l{league_id}"


def fetch_cms_league_set(*, base: str, prefix: str, seed_id: str, year: int, gender: str,
                         group: str, federation: str, fed_url: str, order_start: int) -> dict:
    """リーグ選択肢（select）から2026年度の全リーグを辿り、順位表と日程・結果を取得する。"""
    f = Fetcher()
    rank_url = lambda lid: f"{base}game/ranking/type/league/year/{year}/league_id/{lid}"
    sched_url = lambda lid: f"{base}game/index/type/league/year/{year}/league_id/{lid}"
    seed = f.get(rank_url(seed_id))
    options = parse_options(seed)
    if not options:
        raise RuntimeError("リーグ一覧を取得できませんでした")
    ok = ng = 0
    for i, (lid, label) in enumerate(options):
        code = league_code(prefix, label, lid)
        try:
            standings, rank_from_order = parse_ranking(f.get(rank_url(lid)))
            matches = parse_schedule(f.get(sched_url(lid)), year)
        except Exception as e:  # 失敗しても既存データを維持して次へ
            print(f"[warn] {code}({label}) 取得失敗: {e}", file=sys.stderr)
            ng += 1
            continue
        meta = {"label": label, "name": f"{group.replace('リーグ', '')} {label}",
                "group": group, "gender": gender, "kind": "league", "order": order_start + i,
                "season_year": year, "league_id": lid,
                "federation": federation, "federation_url": fed_url,
                "source_urls": [rank_url(lid), sched_url(lid)],
                "rank_from_order": rank_from_order}
        if save_league(code, meta, matches, standings):
            ok += 1
        print(f"  {code:14s} {label:12s} 試合{len(matches):4d} 順位表{len(standings):3d}行")
    return {"ok": ok, "ng": ng, "requests": f.requests}

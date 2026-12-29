# -*- coding: utf-8 -*-
"""試合ページの見どころ1文と、次に見る1ページ。

見どころは、掲載している試合・順位・得点表から言える事実に限る。日付のない試合では、前後の順番に触れない。
言えることがない試合は None を返し、もとの説明文を残す。"""
from collections import Counter
from html import escape

from . import store

# close: 接戦とする点差、void: 0点の側がある試合を根拠にしない、table: 順位表の1位・2位を見どころに使う
RULES = {
    "basketball": {"close": 3, "void": True, "table": False},
    "handball": {"close": 2, "void": True, "table": True},
    "volleyball": {"close": 1, "void": False, "table": True},
    "badminton": {"close": 1, "void": False, "table": True},
    "tennis": {"close": 1, "void": False, "table": True},
    "tabletennis": {"close": 1, "void": False, "table": True},
}
SMALL_LEAGUE, SMALL_GAP = 8, 3  # この校数までのリーグは、最終順位の差をこの数から見る
FIRST_HALF_GAP = 3              # 前後半の競技で、逆転とする前半の点差
LATE_GAP, HALF_GAP = 3, 5       # 逆転とする、第3クォーター終了時・前半終了時の点差
RANK_GAP, FINAL_GAP = 3, 5      # 別の大会の順位・同じリーグの最終順位で、上の相手に勝ったとする差
STOP, SKID, RUN = 4, 4, 5       # 止めた連勝・止めた連敗・続いている連勝の数

STYLE = """
/* 試合の見どころと次の1ページ */
.hook { margin:.9rem 0 1.2rem; }
.hook-text { margin:0 0 .8rem; font-size:1.15rem; font-weight:700; line-height:1.6; color:var(--navy); }
.hook .report { margin:0 0 .8rem; }
.hook-next { display:flex; align-items:center; justify-content:space-between; gap:.8rem; min-height:64px; padding:.7rem 1rem;
  background:var(--accent-soft); color:var(--navy); border:1px solid var(--line); border-radius:12px; text-decoration:none; }
.hook-next:hover { text-decoration:underline; }
.hook-next small { display:block; font-size:.78rem; color:var(--sub); }
.hook-next strong { font-size:1rem; line-height:1.5; }
.hook-next svg { flex:none; }
@media (min-width:720px) { .hook-next { max-width:32rem; } }
"""


def is_target(c):
    return c.sport in RULES


def _dated(m):
    """前後の順番に使える日付があるか。前後の試合から補った日付は使わない。"""
    return bool(m.get("date")) and not m.get("date_inferred")


def _clock(m):
    return m["date"], (m.get("time") or "").zfill(5)


def _sides(c, m):
    """(勝った大学, 負けた大学, 勝った側から見た得点表)。引き分け・未実施は None。
    0点の側がある試合は、0点が通常ありえない競技では None（通常の試合と分けられないため）。"""
    if m["status"] != "played" or m.get("home_score") is None or m["home_score"] == m["away_score"]:
        return None
    if RULES[c.sport]["void"] and 0 in (m["home_score"], m["away_score"]):
        return None
    home = m["home_score"] > m["away_score"]
    qs = [(a, b) if home else (b, a) for a, b in m.get("quarters") or m.get("halves") or []]
    if (sum(a for a, _ in qs), sum(b for _, b in qs)) != (max(m["home_score"], m["away_score"]),
                                                       min(m["home_score"], m["away_score"])):
        qs = []         # 合計が合わない得点表は根拠に使わない
    return (m["home"], m["away"], qs) if home else (m["away"], m["home"], qs)


def _order(c, m, x, y):
    """c の試合 m から見て、同じ年度の x の試合 y が前なら -1、後なら 1、分からなければ 0。"""
    a, b = store.season_order(x.meta), store.season_order(c.meta)
    if {a, b} == {0, 2}:        # 春季と秋季
        return -1 if a < b else 1
    if not _dated(m) or not _dated(y) or y["date"] == m["date"]:
        return 0
    return -1 if y["date"] < m["date"] else 1


def _pair(ix, c, m, win, lose):
    """同じ年度・同じ男女の、2校のほかの対戦を (順番, 大会, 試合) で返す。"""
    return [(_order(c, m, x, y), x, y) for pair in ((win, lose), (lose, win)) for x, y in ix.pairs.get(pair, [])
            if (x.sport, x.meta.get("gender"), x.year) == (c.sport, c.meta.get("gender"), c.year)
            and not (x is c and y is m)
            and not _copy(c, m, x, y)]


def _copy(c, m, x, y):
    """複数の大会データに入っている同じ試合か。"""
    return x is not c and bool(m.get("date")) and _key(m) == _key(y)


def _key(m):
    return m.get("date"), tuple(sorted(((m["home"], m["home_score"]), (m["away"], m["away_score"]))))


def _earlier(ix, c, m, win, lose):
    """この試合より前にあった2校の対戦（新しい順）。順番の分からない対戦があれば空。"""
    ms = _pair(ix, c, m, win, lose)
    if any(o == 0 for o, _, _ in ms):
        return []
    return sorted(((x, y) for o, x, y in ms if o < 0), key=lambda x: (store.season_order(x[0].meta), x[1]["date"] or ""),
                  reverse=True)


def _ranks(ix, c, m, win, lose):
    """両校が出ているリーグ戦の順位。大会より前に終わったリーグに限る。"""
    if not _dated(m):
        return None

    def own(name):
        u = ix.data.unis.get(name)
        return {e["comp"].path: e for e in (u["entries"] if u else [])
                if e["sport"] == c.sport and e["gender"] == c.meta.get("gender") and e["rank"] is not None
                and not e["inferred"] and not e["reference"] and e["comp"].year == c.year
                and e["comp"].path != c.path and len(e["comp"].matches) >= 30
                and all(x["status"] == "played" and x.get("date") and x["date"] < m["date"] for x in e["comp"].matches)}
    a, b = own(win), own(lose)
    return next(((a[p], b[p]) for p in a if p in b), None)


def _table(c):
    """全試合が終わったリーグの順位 {大学: 順位}。推定や組ごとの順位、勝数が合わない順位表は使わない。"""
    if any(x["status"] != "played" for x in c.matches) or c.computed or not c.standings:
        return {}
    ranks = {x["team"]: x.get("rank") for x in c.standings}
    if None in ranks.values() or len(set(ranks.values())) != len(ranks) or any(x.get("rank_inferred") for x in c.standings):
        return {}
    wins = Counter(x["home"] if x["home_score"] > x["away_score"] else x["away"] for x in c.matches
                   if x["home_score"] != x["away_score"])
    if not RULES[c.sport]["table"]:
        return ranks
    return ranks if all(x.get("wins") in (None, wins[x["team"]]) for x in c.standings) else {}


def _losses(c, name):
    """リーグで敗れた試合。"""
    return [x for x in c.matches if name in (x["home"], x["away"]) and x["home_score"] != x["away_score"]
            and (x["home"] == name) == (x["home_score"] < x["away_score"])]


def _final_ranks(c, win, lose):
    """同じリーグの最終順位（勝った大学, 負けた大学）。"""
    t = _table(c) if c.kind == "league" and (len(c.matches) >= 20 or RULES[c.sport]["table"]) else {}
    return (t[win], t[lose]) if win in t and lose in t else None


def _streak(ix, c, m, name, won):
    """この試合の直前まで、同じ大会で続いていた連勝（won=False なら連敗）の数と、開幕からかどうか。"""
    ms = [x for x in ix.ordered(c) if name in (x["home"], x["away"])]
    if not all(map(_dated, ms)) or len({_clock(x) for x in ms}) != len(ms):
        return 0, False         # 順番が決まらない
    before, n = ms[:ms.index(m)][::-1], 0
    for x in before:
        s = _sides(c, x)
        if not s or (s[0] == name) != won:
            break
        n += 1
    return n, n == len(before)


def _table_fact(c, m, win, lose, ranks):
    """順位表の上位どうし・上位校の敗戦から言えること。"""
    score = f'{max(m["home_score"], m["away_score"])}-{min(m["home_score"], m["away_score"])}'
    if set(ranks) == {1, 2}:
        return "直接対決", f"リーグ1位と2位の直接対決は、{win}が{score}で勝利。", None
    if ranks[1] == 1 and len(_losses(c, lose)) == 1:
        return "1位の黒星", f"リーグ1位の{lose}に、1つの黒星をつけたのは{win}。", None
    return None


def _score_fact(c, m, win, qs):
    diff = abs(m["home_score"] - m["away_score"])
    if c.sport == "volleyball":
        a, b = max(m["home_score"], m["away_score"]), min(m["home_score"], m["away_score"])
        return ("フルセット", f"フルセットの末、{win}が{a}-{b}で勝利。", None) if a - b == 1 else None
    if len(qs) == 2 or m.get("halves"):
        if len(qs) > 2:
            return "延長", f"延長にもつれた試合を、{win}が{diff}点差で制しました。", None
        half = qs[0][1] - qs[0][0] if qs else 0
        if half >= FIRST_HALF_GAP:
            return "逆転", f"前半を{half}点ビハインドで折り返した{win}が、後半に逆転。", None
    elif len(qs) > 4:
        return "延長", f"延長にもつれた試合を、{win}が{diff}点差で制しました。", None
    elif len(qs) == 4:
        half, three = (sum(b - a for a, b in qs[:k]) for k in (2, 3))
        if three >= LATE_GAP:
            return "逆転", f"第3クォーター終了時の{three}点差を、{win}が最後の10分で逆転。", None
        if half >= HALF_GAP:
            return "逆転", f"前半を{half}点ビハインドで折り返した{win}が、後半に逆転。", None
    if diff > RULES[c.sport]["close"]:
        return None
    if c.sport in ("basketball", "handball"):
        return "接戦", f"{diff}点差の接戦を、{win}が制しました。", None
    return "接戦", f'{max(m["home_score"], m["away_score"])}-{min(m["home_score"], m["away_score"])}の接戦を、{win}が制しました。', None


def fact(ix, c, m):
    """(種類, 見どころの文, 前回の対戦 or None)。言えることがなければ None。"""
    s = _sides(c, m)
    if not s:
        return None
    win, lose, qs = s
    before = _earlier(ix, c, m, win, lose)
    if before and all(_sides(x, y) and _sides(x, y)[0] == lose for x, y in before):
        names = {x.name for x, _ in before}
        if len(names) == 1:
            times = f"{len(before)}度敗れていた" if len(before) > 1 else "前回敗れた"
            where = "" if names == {c.name} else f"{names.pop()}で"
            return "雪辱", f"{win}が、{where}{times}{lose}に勝利。", before[0]
    n, opening = _streak(ix, c, m, lose, True)
    if n >= STOP:
        return "連勝を止めた", f'{"開幕から" if opening else ""}{n}連勝中だった{lose}に、{win}が勝利。', None
    ranks = _ranks(ix, c, m, win, lose)
    if ranks and ranks[0]["rank"] - ranks[1]["rank"] >= RANK_GAP:
        a, b = ranks
        return "順位が上の相手に勝利", f'{a["comp"].name}で{a["rank"]}位の{win}が、{b["rank"]}位の{lose}に勝利。', None
    final = _final_ranks(c, win, lose)
    if final and RULES[c.sport]["table"]:
        found = _table_fact(c, m, win, lose, final)
        if found:
            return found
    small = RULES[c.sport]["table"] and len(c.standings) <= SMALL_LEAGUE
    if final and final[0] - final[1] >= (SMALL_GAP if small else FINAL_GAP):
        return "最終順位が上の相手に勝利", f"リーグ最終順位{final[0]}位の{win}が、{final[1]}位の{lose}に勝利。", None
    found = _score_fact(c, m, win, qs)
    if found:
        return found
    n, _ = _streak(ix, c, m, win, False)
    if n >= SKID:
        return "連敗を止めた", f"{win}が、連敗を{n}で止める勝利。", None
    n, opening = _streak(ix, c, m, win, True)
    if n + 1 >= RUN:
        return "連勝", f'{win}が{"開幕から" if opening else ""}{n + 1}連勝。', None
    return None


def _next_match(ix, c, m, win):
    """勝った大学の、同じ年度で次にある試合。(順番が決まるか, 試合) を返す。
    日付のない試合や同じ日の試合があって順番が決まらないときは (False, None)。"""
    g = c.meta.get("gender") or ""
    mine = [(x, y) for x, y in ix.data.unis[win]["matches"]
            if (x.sport, x.meta.get("gender") or "", x.year) == (c.sport, g, c.year)] if win in ix.data.unis else []
    if not _dated(m) or not all(_dated(y) for _, y in mine):
        return False, None
    ms = sorted(((x, y) for x, y in ix.recent.get((win, c.sport, g), []) + ix.next.get((win, c.sport, g), [])
                 if x.year == c.year and not x.mania_url), key=lambda x: _clock(x[1]))
    if sum(_clock(y) == _clock(m) for _, y in ms) > 1:
        return False, None
    ms = [x for x in ms if _clock(x[1]) > _clock(m)]
    if len(ms) > 1 and _clock(ms[0][1]) == _clock(ms[1][1]):
        return False, None
    return True, (ms[0] if ms else None)


def _other(c, m, win, lose):
    """順番に触れずに勧める、同じリーグの勝った大学の試合。(見出し, 試合) か None。"""
    t = _table(c)
    if win not in t:
        return None
    lost = _losses(c, win)
    if t[win] == 1 and len(lost) == 1:
        return f"1位の{win}が敗れた1試合を見る", lost[0]
    foes = {x["away"] if x["home"] == win else x["home"]: x for x in c.matches if win in (x["home"], x["away"])}
    foes.pop(lose, None)
    foe = min((n for n in foes if n in t), key=t.get, default=None)
    if not foe:
        return None
    return (f"{t[foe]}位の{foe}との直接対決を見る" if {t[win], t[foe]} == {1, 2} else f"{t[foe]}位の{foe}との試合を見る"), foes[foe]


def target(ix, c, m, found):
    """次に見る1ページ。(種類, 小さい見出し, 見出し, URL)。結果の先出しになるため、スコアは書かない。"""
    data, gs = ix.data, ix.data.gs
    s = _sides(c, m)
    if not s:
        return None
    win, lose, _ = s

    def url(x, y):
        link = data.match_url(x, y)
        return link if link.endswith(".html") or link.startswith("http") else link + "index.html"
    if found and found[2]:
        x, y = found[2]
        day = f'{gs.date_jp(y["date"], False)}　' if y.get("date") else ""
        return "前回の対戦", f"{day}{x.name}", "敗れた前回の対戦を見る", url(x, y)
    sure, n = _next_match(ix, c, m, win)
    if n:
        x, y = n
        opp = y["away"] if y["home"] == win else y["home"]
        cup = "" if x is c else f"（{x.name}）"
        return "次の試合", f'{gs.date_jp(y["date"], False)}　勝った{win}の次の試合{cup}', f"{opp}との試合を見る", url(x, y)
    other = None if sure else _other(c, m, win, lose)
    if other:
        return "ほかの試合", f"{c.name}　勝った{win}のほかの試合", other[0], url(c, other[1])
    u = data.unis.get(win)
    page = u and u["pages"].get((c.sport, c.meta.get("gender") or ""))
    if not page:
        return None
    term = "今季" if c.year == max(x.year for x in data.comps if x.sport == c.sport) else f"{c.year}年度"
    if sure:
        return "全試合", f"掲載している{term}の最後の試合に勝利", f"{win}の{term}の試合結果を見る", page
    return "全試合", f"{c.name}　勝った{win}のほかの試合", f"{win}の試合結果を見る", page


def block(ix, c, m, rel, fallback):
    """見どころと行き先。見どころがない試合はもとの説明文を残し、行き先を添える。"""
    found = fact(ix, c, m)
    to = target(ix, c, m, found)
    head = f'<p class="hook-text">{escape(found[1])}</p>' if found else fallback
    link = ""
    if to:
        link = (f'<a class="hook-next" href="{ix.data.href(rel, to[3])}"><span><small>{escape(to[1])}</small>'
                f'<strong>{escape(to[2])}</strong></span>{ix.data.gs.icon("arrow-right")}</a>')
    return f'<section class="hook" data-nav="match_hook">{head}{link}</section>'

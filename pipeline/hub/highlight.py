# -*- coding: utf-8 -*-
"""試合ページの見どころ1文と、次に見る1ページ（試作。対象は is_target の大会）。

見どころは、掲載している試合・順位・各クォーターの得点から言える事実に限る。
言えることがない試合は None を返し、もとの説明文を残す。"""
from html import escape

CLOSE = 3               # この点差までを接戦とする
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
    code = c.meta.get("code") or ""
    return c.sport == "basketball" and (code.startswith("kanto-") or code in ("inca-m", "inca-w"))


def _no_play(m):
    """0点の側がある試合。通常の試合と分けられないため、見どころの根拠に使わない。"""
    return 0 in (m.get("home_score"), m.get("away_score"))


def _sides(m):
    """(勝った大学, 負けた大学, 勝った側から見た各クォーターの得点)。引き分け・未実施は None。"""
    if m["status"] != "played" or m.get("home_score") is None or m["home_score"] == m["away_score"]:
        return None
    if _no_play(m):
        return None
    home = m["home_score"] > m["away_score"]
    qs = [(a, b) if home else (b, a) for a, b in m.get("quarters") or []]
    if (sum(a for a, _ in qs), sum(b for _, b in qs)) != (max(m["home_score"], m["away_score"]),
                                                       min(m["home_score"], m["away_score"])):
        qs = []         # 合計が合わない得点表は根拠に使わない
    return (m["home"], m["away"], qs) if home else (m["away"], m["home"], qs)


def _earlier(ix, c, m, win, lose):
    """同じ年度・同じ男女で、この試合より前にあった2校の対戦（新しい順）。"""
    ms = [(x, y) for pair in ((win, lose), (lose, win)) for x, y in ix.pairs.get(pair, [])
          if (x.sport, x.meta.get("gender"), x.year) == (c.sport, c.meta.get("gender"), c.year)
          and y.get("date") and m.get("date") and y["date"] < m["date"]]
    return sorted(ms, key=lambda x: x[1]["date"], reverse=True)


def _ranks(ix, c, m, win, lose):
    """両校が出ているリーグ戦の順位。大会より前に終わったリーグに限る。"""
    def own(name):
        u = ix.data.unis.get(name)
        return {e["comp"].path: e for e in (u["entries"] if u else [])
                if e["sport"] == c.sport and e["gender"] == c.meta.get("gender") and e["rank"] is not None
                and not e["inferred"] and not e["reference"] and e["comp"].year == c.year
                and e["comp"].path != c.path and len(e["comp"].matches) >= 30
                and all(x["status"] == "played" and x.get("date") and x["date"] < m["date"] for x in e["comp"].matches)}
    a, b = own(win), own(lose)
    return next(((a[p], b[p]) for p in a if p in b), None)


def _final_ranks(c, m, win, lose):
    """全試合が終わった同じリーグの最終順位（勝った大学, 負けた大学）。"""
    if len(c.matches) < 20 or any(x["status"] != "played" for x in c.matches):
        return None
    if c.computed or len({x.get("rank") for x in c.standings}) != len(c.standings):
        return None     # 編集部の集計や、組ごとに順位がつく大会は使わない
    st = {x["team"]: x for x in c.standings}
    a, b = st.get(win), st.get(lose)
    if not a or not b or not a.get("rank") or not b.get("rank") or a.get("rank_inferred") or b.get("rank_inferred"):
        return None
    return a["rank"], b["rank"]


def _streak(ix, c, m, name, won):
    """この試合の直前まで、同じ大会で続いていた連勝（won=False なら連敗）の数と、開幕からかどうか。"""
    ms = [x for x in ix.ordered(c) if name in (x["home"], x["away"]) and x.get("date")]
    if m not in ms:
        return 0, False
    before, n = ms[:ms.index(m)][::-1], 0
    for x in before:
        s = _sides(x)
        if not s or (s[0] == name) != won:
            break
        n += 1
    return n, n == len(before)


def fact(ix, c, m):
    """(種類, 見どころの文, 前回の対戦 or None)。言えることがなければ None。"""
    s = _sides(m)
    if not s:
        return None
    win, lose, qs = s
    diff = abs(m["home_score"] - m["away_score"])
    before = _earlier(ix, c, m, win, lose)
    if before and all(_sides(y) and _sides(y)[0] == lose for _, y in before):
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
    final = _final_ranks(c, m, win, lose)
    if final and final[0] - final[1] >= FINAL_GAP:
        return "最終順位が上の相手に勝利", f"リーグ最終順位{final[0]}位の{win}が、{final[1]}位の{lose}に勝利。", None
    if len(qs) > 4:
        return "延長", f"延長にもつれた試合を、{win}が{diff}点差で制しました。", None
    if len(qs) == 4:
        half, three = (sum(b - a for a, b in qs[:k]) for k in (2, 3))
        if three >= LATE_GAP:
            return "逆転", f"第3クォーター終了時の{three}点差を、{win}が最後の10分で逆転。", None
        if half >= HALF_GAP:
            return "逆転", f"前半を{half}点ビハインドで折り返した{win}が、後半に逆転。", None
    if diff <= CLOSE:
        return "接戦", f"{diff}点差の接戦を、{win}が制しました。", None
    n, _ = _streak(ix, c, m, win, False)
    if n >= SKID:
        return "連敗を止めた", f"{win}が、連敗を{n}で止める勝利。", None
    n, opening = _streak(ix, c, m, win, True)
    if n + 1 >= RUN:
        return "連勝", f'{win}が{"開幕から" if opening else ""}{n + 1}連勝。', None
    return None


def _next_match(ix, c, m, win):
    """勝った大学の、同じ年度で次にある試合。リーグ戦のあとは入れ替え戦やインカレへ続く。"""
    slot = (win, c.sport, c.meta.get("gender") or "")
    now = (m.get("date") or "9", (m.get("time") or "").zfill(5))
    ms = [(x, y) for x, y in ix.recent.get(slot, []) + ix.next.get(slot, [])
          if x.year == c.year and (y["date"], (y.get("time") or "").zfill(5)) > now and not x.mania_url]
    return min(ms, key=lambda x: (x[1]["date"], (x[1].get("time") or "").zfill(5))) if ms else None


def target(ix, c, m, found):
    """次に見る1ページ。(種類, 小さい見出し, 見出し, URL)。結果の先出しになるため、スコアは書かない。"""
    data, gs = ix.data, ix.data.gs
    s = _sides(m)
    if not s:
        return None
    win, lose, _ = s

    def url(x, y):
        link = data.match_url(x, y)
        return link if link.endswith(".html") or link.startswith("http") else link + "index.html"
    if found and found[2]:
        x, y = found[2]
        return "前回の対戦", f'{gs.date_jp(y["date"], False)}　{x.name}', "敗れた前回の対戦を見る", url(x, y)
    n = _next_match(ix, c, m, win)
    if n:
        x, y = n
        opp = y["away"] if y["home"] == win else y["home"]
        cup = "" if x is c else f"（{x.name}）"
        return "次の試合", f'{gs.date_jp(y["date"], False)}　勝った{win}の次の試合{cup}', f"{opp}との試合を見る", url(x, y)
    u = data.unis.get(win)
    page = u and u["pages"].get((c.sport, c.meta.get("gender") or ""))
    return ("全試合", "掲載している今季の最後の試合に勝利", f"{win}の今季の試合結果を見る", page) if page else None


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

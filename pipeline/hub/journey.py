# -*- coding: utf-8 -*-
"""試合ページ・大学の競技別ページから、近い日の試合・両校・ほかの競技へ進む入口。

各ページの目印（MATCH_MARK など）を、全競技のデータがそろったあとに部品へ置き換える。
載せるのは当サイトに掲載済みの試合・順位・大会の範囲。"""
from html import escape

from config import SPORTS, today_jst

from . import highlight, pages, store, universities, versus, week

MATCH_MARK = "<!--journey:match-->"
NEXT_MARK = "<!--journey:next-->"
TEAM_MARK = "<!--journey:team-->"
STRIP_MARK = "<!--journey:strip-->"
REG_MARK = "<!--journey:reg-->"
HOOK_MARK, HOOK_END = "<!--journey:hook-->", "<!--/journey:hook-->"
NEXT_LIMIT, RECENT_LIMIT, PAIR_LIMIT, STANDING_LIMIT, OTHER_LIMIT = 2, 3, 3, 2, 3
STRIP_SIDE = 5      # 表示中の試合の前後に並べる数

STYLE = """
/* 試合・大学ページからの入口 */
.jr-grid { display:grid; grid-template-columns:repeat(auto-fit, minmax(min(300px,100%),1fr)); gap:1rem; align-items:start; }
.jr-card { min-width:0; background:var(--surface); border:1px solid var(--line); border-radius:12px;
  padding:.9rem 1rem; overflow-wrap:anywhere; }
.jr-card h3 { margin:0 0 .3rem; }
.jr-card p { margin:.2rem 0; font-size:.85rem; }
.jr-list { list-style:none; margin:0; padding:0; font-size:.9rem; }
.jr-list li { padding:.4rem 0; border-bottom:1px solid var(--line); overflow-wrap:anywhere; }
.jr-list li:last-child { border-bottom:none; }
.jr-list small { display:block; color:var(--sub); font-size:.75rem; }
.jr-score { font-weight:700; margin-left:.4em; white-space:nowrap; }
.jr-links { display:flex; flex-wrap:wrap; gap:.5rem; margin:.8rem 0 0; }
.jr-links a { display:inline-flex; align-items:center; min-height:44px; padding:.3em .9em; font-size:.85rem;
  border:1px solid var(--line); border-radius:8px; background:var(--accent-soft); color:var(--navy); text-decoration:none; }
.jr-links a:hover { text-decoration:underline; }
.jr-top { margin:1rem 0; }
.jr-top h2 { margin:0 0 .3rem; font-size:1.05rem; }
.jr-top h3 { margin:.8rem 0 .1rem; font-size:.8rem; color:var(--sub); }
.jr-list .sport-tag { min-height:28px; text-decoration:none; }
.jr-card .pill-row { margin-top:.4rem; }
.match-strip { display:flex; gap:.4rem; list-style:none; margin:0 auto; padding:.5rem 1rem; max-width:1120px; overflow-x:auto;
  overscroll-behavior-x:contain; }
.strip-wrap { background:var(--surface); border-bottom:1px solid var(--line); }
.match-strip li { flex:none; }
.match-strip a, .match-strip span.st-box { display:block; width:9.5rem; box-sizing:border-box; padding:.3rem .55rem; border:1px solid var(--line);
  border-radius:8px; color:var(--ink); text-decoration:none; font-size:.75rem; line-height:1.5; }
.match-strip a:hover { background:var(--accent-soft); }
.match-strip [aria-current] { background:var(--accent-soft); border-color:var(--accent-dark); }
.match-strip small { display:block; color:var(--sub); font-weight:400; }
.st-side { display:flex; justify-content:space-between; gap:.4rem; }
.st-side > :first-child { overflow:hidden; text-overflow:ellipsis; white-space:nowrap; }
.st-win { font-weight:700; }
.title-row { display:flex; flex-wrap:wrap; align-items:center; gap:.2rem 1rem; }
.title-row h1 { margin:.5em 0 .3em; }
.reg { margin:0; }
.reg button { display:inline-flex; align-items:center; gap:.35em; min-height:44px; padding:.3em .9em; font:inherit; font-size:.85rem;
  font-weight:700; color:var(--navy); background:var(--surface); border:1px solid var(--line); border-radius:8px; cursor:pointer; }
.reg button[aria-pressed="true"] { background:var(--accent-soft); }
.reg button[aria-pressed="true"] svg { fill:currentColor; }
"""


def _group(c):
    return c.sport, c.meta.get("gender") or ""


def _same(c, m):
    """同じ試合が複数の大会データにあるときに1件にするためのキー。"""
    if m["status"] == "played":
        return versus._score_key(c, m)
    return (*_group(c), m.get("date"), m.get("time"), tuple(sorted((m["home"], m["away"]))))


def _when(x):
    return x[1]["date"], (x[1].get("time") or "").zfill(5)


class Index:
    """大学×競技×男女ごとの試合と、2校の対戦をあらかじめまとめたもの。"""

    def __init__(self, data, today, events):
        self.data, self.today, self.events = data, today, events
        self.pairs = versus.pair_matches(data)
        self.next, self.recent, self._order = {}, {}, {}
        for name, u in data.unis.items():
            seen = set()
            for c, m in u["matches"]:
                key = _same(c, m)
                if not m.get("date") or key in seen:
                    continue
                seen.add(key)
                slot = (name, *_group(c))
                if m["status"] == "played" and m.get("home_score") is not None:
                    self.recent.setdefault(slot, []).append((c, m))
                elif m["status"] == "scheduled" and m["date"] >= today:
                    self.next.setdefault(slot, []).append((c, m))
        for ms in self.recent.values():
            ms.sort(key=_when, reverse=True)
        for ms in self.next.values():
            ms.sort(key=_when)

    def ordered(self, c):
        """大会の試合を古い順に。日付のない試合は、連盟の掲載順のまま最後に並ぶ。"""
        if c.path not in self._order:
            self._order[c.path] = sorted(c.matches, key=self.data.gs.match_sort_key)
        return self._order[c.path]

    def standings(self, name, sport, gender):
        es = [e for e in self.data.unis[name]["entries"]
              if e["sport"] == sport and gender in ("", e["gender"]) and e["rank"] is not None]
        es.sort(key=lambda e: (e["comp"].year, store.season_order(e["comp"].meta)), reverse=True)
        return es[:STANDING_LIMIT]

    def event(self, sport):
        return next((e for e in self.events if e["sport"] == sport), None)


def _row(ix, c, m, name, rel, lead=""):
    """name から見た1試合。スコアは name の得点を先に書く。"""
    data, gs = ix.data, ix.data.gs
    home = m["home"] == name
    opp = data.team(rel, m["away"] if home else m["home"])
    if m["status"] == "played":
        a, b = (m["home_score"], m["away_score"]) if home else (m["away_score"], m["home_score"])
        pk = m.get("pk")
        text = f"{a} - {b}" + (gs.pk_text({"pk": pk if home else pk[::-1]}) if pk else "")
        mark = gs.mark_html(gs.result_for(m, name)) + " "
    else:
        text, mark = f'{m.get("time") or ""} 予定'.strip(), ""
    return (f'<li>{lead}<small>{escape(gs.date_jp(m["date"]))}　{escape(c.name)}</small>{mark}対 {opp}'
            f'{data.score_link(rel, c, m, escape(text), "jr-score")}</li>')


def _rows(ix, items, name, rel):
    return '<ul class="jr-list">' + "".join(_row(ix, c, m, name, rel) for c, m in items) + "</ul>"


def _uni_label(name, u):
    n = len({e["sport"] for e in u["entries"]})
    return f"{name}の全{n}競技の成績" if n > 1 else f"{name}の体育会の成績"


def _event_line(ix, sport, rel):
    e = ix.event(sport)
    if not e:
        return ""
    return (f'<p>{escape(ix.data.sport_name(sport))}のこの先の大きな大会: {escape(e["name"])}'
            f'（{e["start"].year}年{week._when(e)}） '
            f'<a href="{rel}week/index.html">今週の大学スポーツを見る</a></p>')


def _reg_button(ix, u, rel):
    """マイチームの登録ボタン。表示と保存は myteam.js が受け持つ。"""
    return (f'<p class="reg" data-nav="myteam_button"><button type="button" data-myteam="{u["slug"]}" hidden '
            f'aria-label="{escape(u["name"])}をマイチームに登録">{ix.data.gs.icon("star")}'
            '<span data-myteam-label>マイチーム登録</span></button> '
            '<span class="note" data-myteam-status role="status"></span></p>')


def _strip_card(ix, c, m, rel, here):
    gs = ix.data.gs
    played = m["status"] == "played" and m.get("home_score") is not None

    def side(k):
        cls = " st-win" if played and gs.result_for(m, m[k]) == "○" else ""
        return (f'<span class="st-side{cls}"><span>{escape(m[k])}</span>'
                + (f'<span>{m[k + "_score"]}</span>' if played else "") + "</span>")
    day = gs.date_jp(m["date"], False) if m.get("date") else "日付の記載なし"
    state = "" if played else " 予定" if m["status"] == "scheduled" else ""
    inner = f"<small>{escape(day)}{state}</small>{side('home')}{side('away')}"
    if here:
        return f'<li><span class="st-box" aria-current="true">{inner}</span></li>'
    return f'<li><a href="{ix.data.href(rel, ix.data.match_url(c, m))}">{inner}</a></li>'


def strip_block(ix, c, m, rel):
    """ページ最上部の帯。同じ大会の、表示中の試合に近い順番の試合を古い順に並べる。"""
    ms = ix.ordered(c)
    if len(ms) < 2:
        return ""
    i = next(n for n, x in enumerate(ms) if x is m)
    start = max(0, min(i - STRIP_SIDE, len(ms) - 2 * STRIP_SIDE - 1))
    cards = "".join(_strip_card(ix, c, x, rel, x is m) for x in ms[start:start + 2 * STRIP_SIDE + 1])
    return (f'<nav class="strip-wrap" aria-label="{escape(c.name)}のほかの試合" data-nav="match_strip">'
            f'<ul class="match-strip">{cards}</ul></nav>')


def _standing_lines(ix, name, sport, g):
    return "".join(
        f'<p>{escape(e["label"])}（{e["comp"].year}年度） '
        f'<strong>{universities.rank_label(e).replace("※", "（推定）")}</strong>'
        + (f'・{escape(e["record"])}' if e["record"] != "記載なし" else "") + "</p>"
        for e in ix.standings(name, sport, g))


def _card(ix, c, m, name, rel):
    data, (sport, g) = ix.data, _group(c)
    u = data.unis.get(name)
    if not u:
        return ""
    links = ""
    page = u["pages"].get((sport, g))
    if page:
        label = f'{data.gender_label(sport, g)}{SPORTS[sport]["team_suffix"]}の全試合'
        links += f'<a href="{rel}{page}">{escape(label)}</a>'
    if not highlight.is_target(c):      # 試作の大会は、ボタンを1校1つに絞る（大学のページは校名から）
        links += f'<a href="{rel}universities/{u["slug"]}/index.html">{escape(_uni_label(name, u))}</a>'
    return (f'<article class="jr-card"><div class="title-row"><h3>{data.uni_link(rel, name) if highlight.is_target(c) else escape(name)}</h3>'
            f'{_reg_button(ix, u, rel)}</div>'
            f'{_standing_lines(ix, name, sport, g)}<p class="jr-links">{links}</p></article>')


def _pair(ix, c, m, rel):
    data, (sport, g) = ix.data, _group(c)
    a, b = m["home"], m["away"]
    if a not in data.unis or b not in data.unis:
        return ""
    pair = tuple(sorted((a, b), key=lambda n: data.unis[n]["slug"]))
    here = _same(c, m)
    ms = [x for x in ix.pairs.get(pair, []) if _group(x[0]) == (sport, g) and _same(*x) != here]
    ms.sort(key=lambda x: (x[1].get("date") or "", x[0].year, x[1].get("time") or ""), reverse=True)
    body = ""
    if ms:
        rows = "".join(versus._match_row(data, x, y, a, b, rel) for x, y in ms[:PAIR_LIMIT])
        body += f'<ul class="vs-list">{rows}</ul>'
        body += '<p class="note">当サイトに掲載している試合の範囲で、過去のすべての対戦ではありません。</p>'
    if pair in (getattr(data, "versus", None) or {}):
        n = len({x.sport for x, _ in data.versus[pair]})
        body += (f'<p class="jr-links"><a href="{rel}versus/{versus.pair_dir(data, pair)}/index.html">'
                 f'{escape(a)}と{escape(b)}の対戦を{n}競技で見る</a></p>')
    return f'<section data-nav="match_pair"><h2>この2校のほかの対戦</h2>{body}</section>' if body else ""


def match_block(ix, c, m, rel):
    cards = _card(ix, c, m, m["home"], rel) + _card(ix, c, m, m["away"], rel)
    if cards:
        cards = (f'<section data-nav="match_teams"><h2>両校の順位と全試合</h2><div class="jr-grid">{cards}</div></section>'
                 + pages.script(rel, "myteam.js"))
    return cards + _pair(ix, c, m, rel)


def _others(ix, name, sport, g, rel):
    """同じ大学のほかの競技。日付のある最近の結果を新しい順に出し、続けて全競技の入口を並べる。"""
    data, u = ix.data, ix.data.unis[name]
    tags, latest = "", []
    for k in data.sports:
        mine = sorted(((x, p) for (s, x), p in u["pages"].items() if s == k), key=lambda x: x[0] != "男子")
        for x, p in mine:
            if (k, x) == (sport, g):
                continue
            label = data.sport_name(k) + (f" {x}" if len(mine) > 1 and data.gender_label(k, x) else "")
            tags += f'<li><a href="{rel}{p}">{escape(label)}</a></li>'
            if ix.recent.get((name, k, x)):
                tag = (f'<a class="sport-tag" data-c="{k}" href="{rel}{p}">'
                       f'{data.gs.icon(data.gs.SPORT_ICONS.get(k, "trophy"))}{escape(label)}</a>')
                latest.append((ix.recent[(name, k, x)][0], tag))
    if not tags:
        return ""
    latest.sort(key=lambda x: _when(x[0]), reverse=True)
    rows = "".join(_row(ix, c, m, name, rel, tag) for (c, m), tag in latest[:OTHER_LIMIT])
    rows = f'<ul class="jr-list">{rows}</ul>' if rows else ""
    return (f'<section class="jr-card" data-nav="team_other_sports"><h2>{escape(name)}のほかの競技</h2>{rows}'
            f'<nav aria-label="ほかの競技のページへ移動"><ul class="pill-row">{tags}</ul></nav></section>')


def next_block(ix, name, sport, g, rel):
    """大学の競技別ページの上部。順位・次の試合・直近の試合と、ほかの競技。"""
    slot = (name, sport, g)
    body = _standing_lines(ix, name, sport, g)
    coming, recent = ix.next.get(slot, [])[:NEXT_LIMIT], ix.recent.get(slot, [])[:RECENT_LIMIT]
    if coming:
        body += "<h3>次の試合</h3>" + _rows(ix, coming, name, rel)
    if recent:
        body += "<h3>直近の試合</h3>" + _rows(ix, recent, name, rel)
    head = "順位と直近の試合" if recent else "最近の順位" if ix.standings(name, sport, g) else "この先の試合・大会"
    if not coming:
        body += _event_line(ix, sport, rel)
    now = f'<section class="jr-card" data-nav="team_now"><h2>{head}</h2>{body}</section>' if body else ""
    cards = now + _others(ix, name, sport, g, rel)
    return f'<div class="jr-grid jr-top">{cards}</div>' if cards else ""


def team_block(ix, name, sport, g, rel):
    u = ix.data.unis[name]
    return (f'<section data-nav="team_university"><h2>{escape(name)}の体育会</h2><p class="jr-links">'
            f'<a href="{rel}universities/{u["slug"]}/index.html">{escape(_uni_label(name, u))}</a></p></section>'
            + versus.uni_links(ix.data, name, rel))


def _replace(path, blocks, hook=None):
    if not path.exists():
        return
    html = path.read_text(encoding="utf-8")
    new = html
    for mark, make in blocks:
        if mark in new:
            new = new.replace(mark, make())
    if HOOK_MARK in new:
        start, rest = new.split(HOOK_MARK, 1)
        text, end = rest.split(HOOK_END, 1)
        new = start + (hook(text) if hook else text) + end
    if new != html:
        path.write_text(new, encoding="utf-8")


def inject(data, today=None, folder=None):
    today = today or today_jst()
    # 大きな大会は、まだ終わっていないものを日付順に見る
    events = [e for e in week.load_events(folder) if e["end"] >= today]
    ix = Index(data, today.isoformat(), events)
    site = data.gs.SITE
    for c in data.comps:
        if c.kind != "league" or c.mania_url:    # マニアに記録がある大会は試合ページがない
            continue
        for m in c.matches:
            _replace(site / c.path / "matches" / str(m["id"]) / "index.html",
                     [(STRIP_MARK, lambda: strip_block(ix, c, m, "../../../../")),
                      (MATCH_MARK, lambda: match_block(ix, c, m, "../../../../"))],
                     (lambda text: highlight.block(ix, c, m, "../../../../", text)) if highlight.is_target(c) else None)
    for name, u in data.unis.items():
        for (sport, g), page in u["pages"].items():
            rel = "../" * page.count("/")
            _replace(site / page, [(REG_MARK, lambda: _reg_button(ix, u, rel) + pages.script(rel, "myteam.js")),
                                   (NEXT_MARK, lambda: next_block(ix, name, sport, g, rel)),
                                   (TEAM_MARK, lambda: team_block(ix, name, sport, g, rel))])

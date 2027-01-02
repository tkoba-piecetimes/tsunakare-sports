# -*- coding: utf-8 -*-
"""対戦校と大会を明示し、掲載データから逆転の得点推移を紹介する。"""
from datetime import date
from html import escape
from urllib.parse import urlsplit

from config import SPORTS
from . import pages, records, store

# 競技ごとの得点単位を踏まえた編集上の下限。比較は同競技・同時点で行う。
MIN_GAP = {"basketball": 10, "handball": 4, "rugby": 7, "soccer": 2,
           "baseball": 3, "amefoot": 7, "lacrosse": 3}
MIN_SAMPLE = 20


def match_story(m):
    """区間得点が検算できる試合を返す。逆転していない試合も母数に含める。"""
    if m.get("status") != "played":
        return None
    home, away = m.get("home"), m.get("away")
    if not isinstance(home, str) or not isinstance(away, str) or not home.strip() or not away.strip() or home == away:
        return None
    if any(not store.is_university(name) or "選抜" in name for name in (home, away)):
        return None
    if m.get("date"):
        try:
            date.fromisoformat(m["date"])
        except (ValueError, TypeError):
            return None
    hs, aws = m.get("home_score"), m.get("away_score")
    if any(type(v) is not int or v < 0 for v in (hs, aws)):
        return None
    if len(m.get("quarters") or []) == 4:
        kind, periods, cut = "q4", m["quarters"], 3
    elif len(m.get("halves") or []) == 2:
        kind, periods, cut = "half", m["halves"], 1
    else:
        return None
    if any(not isinstance(p, (list, tuple)) or len(p) != 2 or
           any(type(v) is not int or v < 0 for v in p) for p in periods):
        return None
    if sum(p[0] for p in periods) != hs or sum(p[1] for p in periods) != aws:
        return None
    if all(p[0] == 0 and p[1] == 0 for p in periods[1:]):
        return None
    before_h = sum(p[0] for p in periods[:cut])
    before_a = sum(p[1] for p in periods[:cut])
    home_won = hs > aws
    gap = (before_a - before_h if home_won else before_h - before_a) if hs != aws else 0
    oriented = [list(p) if home_won else [p[1], p[0]] for p in periods]
    return {"kind": kind, "gap": max(0, gap), "winner": home if home_won else away,
            "opponent": away if home_won else home, "score": (hs, aws) if home_won else (aws, hs),
            "periods": oriented, "date": m.get("date"), "comp": m.get("comp"), "match": m}


def select_group(items, minimum):
    """同一競技・年度・時点の掲載分から最大点差を選ぶ。"""
    if len(items) < MIN_SAMPLE:
        return None
    gap = max((x["gap"] for x in items), default=0)
    if gap < minimum:
        return None
    tied = [x for x in items if x["gap"] == gap]
    # 同差では日付が分かる試合を優先し、同条件では決定的な順序にする。
    chosen = max(tied, key=lambda x: (bool(x["date"]), x["date"] or "", x["comp"] or "",
                                      x["winner"], x["opponent"]))
    return dict(chosen, sample=len(items), ties=len(tied))


def stories(data):
    picked = []
    for sport in data.sports:
        if sport not in MIN_GAP:
            continue
        year = SPORTS[sport]["season_year"]
        comps = {c.code: c for c in data.comps_of(sport, year) if c.kind == "league" and c.name}
        groups = {"q4": [], "half": []}
        for m in records.year_matches(data, sport, year):
            if m.get("comp") not in comps:
                continue
            row = match_story(m)
            if row:
                groups[row["kind"]].append(row)
        # 同一競技で複数の時点がある場合は第4Q開始時点を優先する。
        for kind in ("q4", "half"):
            story = select_group(groups[kind], MIN_GAP[sport])
            if story:
                picked.append(dict(story, sport=sport, year=year, competition=comps[story["comp"]]))
                break
    # 異なる競技の点数を直接比較しない。日付の有無と各試合内の点差の割合で表示順を決める。
    def order(s):
        cut = 3 if s["kind"] == "q4" else 1
        total = sum(sum(p) for p in s["periods"][:cut])
        return (bool(s["date"]), s["gap"] / total if total else 0, s["date"] or "", s["sport"])
    return sorted(picked, key=order, reverse=True)[:3]


def source_url(comp):
    urls = comp.meta.get("source_urls") or []
    for url in [*reversed(urls), comp.meta.get("federation_url")]:
        if isinstance(url, str):
            parsed = urlsplit(url)
            if parsed.scheme == "https" and parsed.netloc:
                return url
    return None


def cards(data, picks, rel, position):
    out = []
    for s in picks:
        sport, comp = s["sport"], s["competition"]
        winner, opponent = escape(s["winner"]), escape(s["opponent"])
        score = f'{s["score"][0]}–{s["score"][1]}'
        when = "第4Q開始時点" if s["kind"] == "q4" else "前半終了時点"
        checkpoint = 3 if s["kind"] == "q4" else 1
        before = [sum(p[i] for p in s["periods"][:checkpoint]) for i in (0, 1)]
        day = data.gs.date_jp(s["date"]) if s["date"] else "試合日記載なし"
        rows, a, b = [], 0, 0
        for i, (x, y) in enumerate(s["periods"], 1):
            a, b = a + x, b + y
            label = f"{i}Q" if s["kind"] == "q4" else ("前半" if i == 1 else "後半")
            rows.append(f'<tr><th scope="row">{label}</th><td>{x}–{y}</td><td>{a}–{b}</td></tr>')
        url = source_url(comp)
        official = (f'<a href="{escape(url)}">大会の出典を見る</a>' if url else "")
        match_url = data.match_url(comp, s["match"]) if s["match"].get("id") else None
        match_link = (f'<a data-curiosity-link="match" data-sport="{escape(sport)}" '
                      f'data-position="{position}" href="{data.href(rel, match_url)}">試合詳細 →</a>' if match_url else "")
        ties = f'、同差{s["ties"]}試合' if s["ties"] > 1 else ""
        out.append(
            f'<article class="curiosity-card"><p class="curiosity-meta">{escape(data.sport_name(sport))} · {s["year"]}年度</p>'
            f'<h3>{winner}が{s["gap"]}点差を逆転</h3>'
            f'<p class="story-context">{escape(comp.name)}<br>{escape(day)}</p>'
            f'<p class="story-score"><strong>{winner} <span>{score}</span> {opponent}</strong></p>'
            f'<p class="story-checkpoint">{when}は {before[0]}–{before[1]}（{winner} 対 {opponent}）</p>'
            f'<details class="curiosity-answer" data-sport="{escape(sport)}" data-position="{position}">'
            f'<summary>得点の推移を見る</summary><p class="note">{winner} 対 {opponent} の順に表示</p>'
            '<div class="story-table"><table><thead><tr><th scope="col">区間</th><th scope="col">区間得点</th>'
            '<th scope="col">累計</th></tr></thead><tbody>' + "".join(rows) + '</tbody></table></div></details>'
            f'<p class="note">同競技・同時点の掲載対象{s["sample"]}試合で逆転前の点差が最大{ties}。男女・部を横断した集計です。</p>'
            f'<p class="story-links">{match_link}<a data-curiosity-link="competition" data-sport="{escape(sport)}" '
            f'data-position="{position}" href="{rel}{escape(comp.url)}">大会の試合一覧 →</a> {official}</p></article>')
    return '<div class="curiosity-grid">' + "".join(out) + '</div>' if out else ""


def home_section(data):
    picks = data.curiosity_stories
    if not picks:
        return ""
    return ('<section id="home-discover" class="curiosity-section" aria-labelledby="curiosity-title">'
            '<div class="home-section-head"><div><p class="home-kicker">DISCOVER</p>'
            '<h2 id="curiosity-title">記録でたどる逆転劇</h2></div>'
            '<a href="discover/index.html">選定・集計方法を見る →</a></div>'
            '<p class="curiosity-lead">対戦カードと得点推移から、掲載記録の大きな逆転を振り返ります。</p>'
            + cards(data, picks, "", "home")
            + '<p class="note">当サイト掲載分の集計です。公式記録は各連盟でご確認ください。</p></section>')


def build(data):
    body = ('<h1>記録でたどる逆転劇</h1>'
            '<p class="lead">対戦校、大会、得点推移を確認しながら、掲載記録の逆転を振り返ります。</p>'
            '<section><h2>掲載記録から選んだ試合</h2>'
            + (cards(data, data.curiosity_stories, "../", "discover") or
               '<p class="note">条件を満たす試合が現在ありません。競技別の記録をご確認ください。</p>')
            + '</section><section><h2>選定・集計方法</h2>'
            '<p>同競技・同年度・同時点で、区間得点と最終得点が一致する掲載試合を比較しています。'
            '第4Q開始時点または前半終了時点で負けていたチームが勝った試合を対象に、点差が最大の試合を選びます。'
            '男女・部を横断した掲載分の集計で、公式の全国記録ではありません。試合日の記載がない場合はその旨を表示します。</p>'
            '<p><a href="../records/index.html">競技別の記録一覧を見る →</a></p></section>')
    if getattr(data, "versus", None):
        body += ('<section><h2>大学どうしを比べる</h2><p><a href="../versus/index.html">大学対決を見る →</a></p></section>')
    body += ('<section class="curiosity-next"><span class="pr-badge">PR</span><h2>体育会学生の就活情報</h2>'
             '<p>就活の情報や相談先を探している方へ。</p>'
             '<a class="cta" data-cta="shukatsu" data-position="discover" '
             'href="https://shukatsu.tunakare.jp/?utm_source=sports_discover&amp;utm_medium=referral">'
             'ツナカレ就活を見る →</a></section>' + pages.script("../", "hub.js"))
    pages.write(data, "discover/", "記録でたどる逆転劇", body,
                "対戦校、大会、区間得点から掲載記録の逆転を振り返ります。", crumbs=[("index.html", "トップ")])


STYLE = """
.curiosity-section { border-top:2px solid var(--line); padding-top:1.3rem; }
.curiosity-lead { color:var(--sub); margin:.25rem 0 1rem; }
.curiosity-grid { display:grid; grid-template-columns:repeat(auto-fit,minmax(min(300px,100%),1fr)); gap:1rem; }
.curiosity-card { background:var(--surface); border:1px solid var(--line); border-radius:14px; padding:1.1rem; min-width:0; }
.curiosity-meta { color:var(--accent-dark); font-weight:700; font-size:.82rem; margin:0 0 .5rem; }
.curiosity-card h3 { font-size:1.2rem; line-height:1.5; margin:.2rem 0 .5rem; overflow-wrap:anywhere; }
.story-context, .story-checkpoint { color:var(--sub); font-size:.9rem; margin:.4rem 0; }
.story-score { font-size:1rem; line-height:1.6; overflow-wrap:anywhere; }
.story-score span { color:var(--accent-dark); white-space:nowrap; }
.curiosity-answer { border-top:1px solid var(--line); padding:.7rem 0; }
.curiosity-answer summary { cursor:pointer; color:var(--navy); font-weight:700; min-height:36px; }
.story-table { overflow-x:auto; }
.story-table table { width:100%; border-collapse:collapse; font-size:.88rem; }
.story-table th, .story-table td { padding:.35rem; text-align:left; border-bottom:1px solid var(--line); }
.story-links { display:flex; flex-wrap:wrap; gap:.4rem 1rem; font-size:.9rem; font-weight:600; }
.curiosity-next { background:var(--accent-soft); border:1px solid var(--line); border-radius:14px; padding:1.25rem; }
"""

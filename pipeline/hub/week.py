# -*- coding: utf-8 -*-
"""今週の大学スポーツ /week/。月曜から日曜までの予定と結果を、競技をまたいで日付順に見せる。"""
import json
from datetime import date, timedelta
from html import escape
from pathlib import Path

from config import SPORTS, today_jst

from . import pages, store

COMING_LIMIT = 8
EVENTS = Path(__file__).resolve().parents[2] / "content" / "events"
OPEN_LIMIT = 12      # 1日の試合がこれより多い日は、競技ごとにたたむ
SPORT_LIMIT = 30     # たたんだ1競技に並べる件数。残りは競技のページへ

STYLE = """
/* 今週の大学スポーツ */
.wk-days { display:grid; grid-template-columns:repeat(7,minmax(0,1fr)); gap:.35rem; margin:1rem 0 0; padding:0; list-style:none; }
.wk-days li { background:var(--surface); border:1px solid var(--line); border-radius:10px; text-align:center; overflow:hidden; }
.wk-days a, .wk-days span.wk-day { display:block; padding:.45rem .1rem; font-size:.78rem; line-height:1.4; text-decoration:none; color:var(--sub); min-height:44px; }
.wk-days a { color:var(--navy); }
.wk-days a:hover { background:var(--accent-soft); }
.wk-days small { font-size:.7rem; white-space:nowrap; }
.wk-days b { display:block; font-size:1.05rem; }
.wk-days .is-today { background:var(--accent-soft); }
.wk-section h3 { scroll-margin-top:1rem; margin:1.4rem 0 .5rem; }
.wk-venue { margin:.1rem 0 0; font-size:.75rem; color:var(--sub); }
.wk-sport { background:var(--surface); border:1px solid var(--line); border-radius:12px; margin:.5rem 0; }
.wk-sport summary { cursor:pointer; min-height:44px; padding:.6rem .9rem; font-size:.88rem; }
.wk-sport .res-list { border:none; border-top:1px solid var(--line); border-radius:0; }
.wk-sport > p { padding:0 .9rem; }
.wk-event { background:var(--accent-soft); border-radius:12px; padding:.9rem 1rem; margin:.6rem 0; }
.wk-event h3 { margin:.4rem 0 .2rem; }
.wk-name { margin:.2rem 0 0; font-weight:700; font-size:.92rem; }
.wk-event p { margin:.3rem 0; font-size:.88rem; }
"""


def week_of(day):
    """その日を含む月曜から日曜。"""
    monday = day - timedelta(days=day.weekday())
    return monday, monday + timedelta(days=6)


def load_events(folder=None):
    """試合の一覧に載らない大きな大会。出典のないものは載せない。"""
    out = []
    for f in sorted(Path(folder or EVENTS).glob("*.json")):
        try:
            d = json.loads(f.read_text(encoding="utf-8-sig"))
            start, end = date.fromisoformat(d["start"]), date.fromisoformat(d.get("end") or d["start"])
            ok = (d["name"] and d["summary"] and d["sport"] in SPORTS and start <= end and d["sources"]
                  and all(s["label"] and s["url"].startswith("https://") for s in d["sources"]))
        except (OSError, ValueError, KeyError, TypeError, AttributeError) as e:
            print(f"week: {f.name} は掲載しません（{e!r}）")
            continue
        if not ok:
            print(f"week: {f.name} は掲載しません（項目が正しくありません）")
            continue
        out.append(dict(d, start=start, end=end))
    return sorted(out, key=lambda d: (d["start"], d["name"]))


def _span(a, b):
    return f"{a.month}月{a.day}日" if a == b else f"{a.month}月{a.day}日〜{b.month}月{b.day}日"


def _when(d):
    return _span(d["start"], d["end"]) + ("（予定）" if d.get("tentative") else "")


def _coming(data, events):
    """来週より先の大きな大会。日付順の短い一覧。近い COMING_LIMIT 件より先は折りたたむ。"""
    near, far = events[:COMING_LIMIT], events[COMING_LIMIT:]
    more = (f'<details class="wk-sport"><summary>{far[0]["start"].year}年{far[0]["start"].month}月以降の大会（{len(far)}件）</summary>'
            f'{_coming_rows(data, far)}</details>') if far else ""
    return _coming_rows(data, near) + more


def _coming_rows(data, events):
    rows = "".join(f'<li data-c="{d["sport"]}"><p class="res-meta">{data.gs.sport_tag(d["sport"])} '
                   f'<span>{d["start"].year}年{_when(d)}</span></p><p class="wk-name">{escape(d["name"])}</p>'
                   + (f'<p class="wk-venue">会場: {escape(d["venue"])}</p>' if d.get("venue") else "") + "</li>"
                   for d in events)
    return f'<ul class="res-list">{rows}</ul>'


def _event(data, d):
    links = "、".join(f'<a href="{escape(s["url"])}" rel="noopener" target="_blank">{escape(s["label"])}</a>'
                     for s in d["sources"])
    place = f' {escape(d["venue"])}' if d.get("venue") else ""
    return (f'<article class="wk-event" data-c="{d["sport"]}">{data.gs.sport_tag(d["sport"])}'
            f'<h3>{escape(d["name"])}</h3><p>{_when(d)}{place}</p><p>{escape(d["summary"])}</p>'
            f'<p class="note">出典: {links}</p></article>')


def items_between(data, a, b, scheduled_from=None):
    """a から b までの結果と予定。予定は scheduled_from 以降に限る（過ぎた日の予定は結果待ちなので出さない）。"""
    a, b = a.isoformat(), b.isoformat()
    done = [x for k in data.sports for x in store.result_items(data, k) if a <= x["date"] <= b]
    plan = []
    if scheduled_from:
        plan = [x for x in store.scheduled_items(data, max(a, scheduled_from.isoformat())) if x["date"] <= b]
    order = {k: i for i, k in enumerate(data.sports)}
    return sorted(done + plan, key=lambda x: (x["date"], order[x["sport"]], (x["time"] or "99").zfill(5)))


def _rows(data, items, rel, show_date=False):
    return '<ul class="res-list">' + "".join(pages.result_row(data, x, rel, venue=True, show_date=show_date) for x in items) + "</ul>"


def _by_sport(data, items, rel, show_date=False):
    out = ""
    for k in data.sports:
        mine = [x for x in items if x["sport"] == k]
        if not mine:
            continue
        rest = (f'<p class="note"><a href="{rel}{k}/index.html">残り{len(mine) - SPORT_LIMIT}件は'
                f'{escape(data.sport_name(k))}のページへ</a></p>') if len(mine) > SPORT_LIMIT else ""
        unit = "大会" if all(x["m"] is None for x in mine) else "試合"
        out += (f'<details class="wk-sport"><summary>{data.gs.sport_tag(k)} {len(mine)}{unit}</summary>'
                f'{_rows(data, mine[:SPORT_LIMIT], rel, show_date)}{rest}</details>')
    return out


def _block(data, items, rel):
    return _rows(data, items, rel) if len(items) <= OPEN_LIMIT else _by_sport(data, items, rel)


def _days(data, items, rel, newest_first=False):
    out = ""
    for d in sorted({x["date"] for x in items}, reverse=newest_first):
        out += (f'<h3 id="d{d}">{escape(data.gs.date_jp(d, with_year=False))}</h3>'
                + _block(data, [x for x in items if x["date"] == d], rel))
    return out


def _calendar(data, monday, today, items, events):
    """曜日ごとの試合数。試合のある日はその日の欄へ飛べる。"""
    cells = ""
    for i in range(7):
        d = monday + timedelta(days=i)
        n = sum(x["date"] == d.isoformat() for x in items)
        big = any(e["start"] <= d <= e["end"] for e in events)
        head = f'{data.gs.WEEKDAYS_JP[i]}<b>{d.day}</b>'
        if n:
            inner = f'<a href="#d{d.isoformat()}">{head}<small>{n}件</small></a>'
        elif big:
            inner = f'<a href="#events">{head}大会</a>'
        else:
            inner = f'<span class="wk-day">{head}—</span>'
        cells += f'<li{" class=" + chr(34) + "is-today" + chr(34) if d == today else ""}>{inner}</li>'
    return f'<ul class="wk-days" aria-label="曜日ごとの試合数">{cells}</ul>'


def build(data, today=None, folder=None):
    today = today or today_jst()
    rel = "../"
    monday, sunday = week_of(today)
    events = load_events(folder)
    now_events = [e for e in events if e["start"] <= sunday and e["end"] >= monday]
    next_events = [e for e in events if sunday < e["start"] <= sunday + timedelta(days=7)]
    later = [e for e in events if e["start"] > sunday + timedelta(days=7)]
    week = items_between(data, monday, sunday, today)
    ahead = [x for x in week if x["date"] >= today.isoformat()]
    past = [x for x in week if x["date"] < today.isoformat()]
    following = items_between(data, sunday + timedelta(days=1), sunday + timedelta(days=7), sunday)
    last = items_between(data, monday - timedelta(days=7), monday - timedelta(days=1))
    span = f"{data.gs.date_jp(monday.isoformat())}〜{data.gs.date_jp(sunday.isoformat(), with_year=False)}"

    body = (f'<h1>今週の大学スポーツ</h1><p class="lead">{escape(span)}の試合の予定と結果を、競技をまたいで日付順にまとめています。</p>'
            + _calendar(data, monday, today, week, now_events))
    if now_events:
        body += ('<section id="events" class="wk-section"><h2>今週の大きな大会</h2>'
                 + "".join(_event(data, e) for e in now_events) + "</section>")
    body += '<section class="wk-section"><h2>今日からの試合</h2>'
    body += _days(data, ahead, rel) if ahead else '<p class="note">今日から日曜までの試合は、当サイトには掲載がありません。</p>'
    body += "</section>"
    if past:
        body += ('<section class="wk-section"><h2>今週これまでの結果</h2>'
                 + _days(data, past, rel, newest_first=True) + "</section>")
    if following or next_events:
        body += ('<section class="wk-section"><h2>来週の予定</h2>' + "".join(_event(data, e) for e in next_events)
                 + _days(data, following, rel) + "</section>")
    if later:
        body += f'<section class="wk-section"><h2>この先の大きな大会</h2>{_coming(data, later)}</section>'
    if last:
        body += (f'<section class="wk-section"><h2>先週の結果（{len(last)}件）</h2>' + _by_sport(data, last, rel, show_date=True) + "</section>")
    body += ('<p class="note">当サイトに掲載している大会の範囲です。日時や会場は変わることがあるため、'
             '観戦の前に各連盟の公式サイトでご確認ください。</p>'
             f'<p class="more"><a href="{rel}results/index.html">これより前の試合結果を見る</a></p>')
    pages.write(data, "week/", f"今週の大学スポーツ 試合日程と結果（{_span(monday, sunday)}）", body,
                f"{span}の大学スポーツの試合日程と結果を、競技をまたいで日付順に掲載しています。")
    data.week = True

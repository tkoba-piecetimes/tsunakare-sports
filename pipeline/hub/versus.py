# -*- coding: utf-8 -*-
"""大学対決 /versus/。2校の対戦を事実の一覧で示す。総合の勝敗・点数・順位は出さない。"""
import json
from html import escape

from . import pages, store

MIN_SPORTS = 3       # 定期戦がない組は、この競技数以上の対戦があればページを作る
INDEX_LIMIT = 20
UNI_LIMIT = 6

# 定期戦のカードもここで指定する。
STYLE = """
/* 大学対決・定期戦 */
.vs-head { display:grid; grid-template-columns:minmax(0,1fr) minmax(0,1fr); gap:.75rem; margin:1rem 0; }
.vs-head p { margin:0; padding:.8rem .6rem; text-align:center; font-weight:700; background:var(--surface);
  border:1px solid var(--line); border-radius:12px; overflow-wrap:anywhere; }
.vs-count { color:var(--sub); font-size:.85rem; }
.vs-tally { font-size:1rem; font-weight:700; color:var(--navy); margin:.4rem 0 .6rem; overflow-wrap:anywhere; }
.vs-list { list-style:none; margin:0; padding:0; background:var(--surface); border:1px solid var(--line);
  border-radius:12px; }
.vs-list li { padding:.6rem .7rem; border-bottom:1px solid var(--line); }
.vs-list li:last-child { border-bottom:none; }
.vs-meta { margin:0; font-size:.75rem; color:var(--sub); overflow-wrap:anywhere; }
.vs-match { display:grid; grid-template-columns:minmax(0,1fr) auto minmax(0,1fr); gap:.5rem; align-items:center;
  margin:.2rem 0 0; font-size:.9rem; }
.vs-team { min-width:0; overflow-wrap:anywhere; }
.vs-team:first-child { text-align:right; }
.vs-team strong { color:var(--navy); }
.vs-mark { display:inline-block; font-size:.7rem; font-weight:700; line-height:1.5; margin:0 .25em; padding:0 .35em;
  border:1px solid var(--line); border-radius:4px; color:var(--navy); background:var(--accent-soft, var(--surface)); }
.vs-score { font-weight:700; color:var(--navy); text-align:center; white-space:nowrap; }
.vs-score small { display:block; font-size:.7rem; }
.vs-draw { display:block; font-size:.7rem; font-weight:400; color:var(--sub); }
.vs-pairs { list-style:none; margin:0; padding:0; font-size:.9rem; }
.vs-pairs li { margin:.35em 0; overflow-wrap:anywhere; }
.tk-grid { display:grid; grid-template-columns:repeat(auto-fill, minmax(min(280px,100%),1fr)); gap:1rem; }
.tk-card { min-width:0; background:var(--surface); border:1px solid var(--line); border-radius:12px;
  padding:.9rem 1rem; overflow-wrap:anywhere; scroll-margin-top:1rem; }
.tk-card h3 { margin:.1em 0 .5em; }
.tk-card p { margin:.4rem 0; font-size:.88rem; }
.tk-card dl { margin:.5rem 0; font-size:.85rem; }
.tk-card dt { color:var(--sub); font-size:.75rem; margin-top:.4rem; }
.tk-card dd { margin:0; }
.tk-latest { background:var(--bg); border-radius:8px; padding:.5rem .7rem; }
.tk-latest span { display:block; font-size:.75rem; color:var(--sub); }
.tk-unis { font-size:.82rem; }
.tk-card summary { cursor:pointer; min-height:40px; padding:.5rem 0; font-size:.82rem; color:var(--navy-2); }
.tk-tags { display:flex; flex-wrap:wrap; gap:.3rem; }
"""


def _score_key(c, m):
    """同じ試合が複数の大会データにある場合に1件にするためのキー。
    日付がない試合は、大会と試合番号が同じものに限って1件にする。"""
    teams = tuple(sorted([(m["home"], m["home_score"]), (m["away"], m["away_score"])]))
    day = m.get("date") or (c.path, m.get("id"))
    return (c.sport, c.meta.get("gender"), day, teams)


def pair_matches(data):
    """{(大学, 大学): [(comp, match)]}。大学の順は slug 順。"""
    out, seen = {}, set()
    for name, u in sorted(data.unis.items()):
        for c, m in u["matches"]:
            a, b = m["home"], m["away"]
            if a == b or a not in data.unis or b not in data.unis:
                continue
            if not (store.is_university(a) and store.is_university(b)):
                continue
            if m["status"] != "played" or m.get("home_score") is None or m.get("away_score") is None:
                continue
            key = _score_key(c, m)
            if key in seen:
                continue
            seen.add(key)
            pair = tuple(sorted((a, b), key=lambda n: data.unis[n]["slug"]))
            out.setdefault(pair, []).append((c, m))
    return out


def select_pairs(data):
    fixed = {frozenset(t["universities"]) for t in getattr(data, "teikisen", [])
             if len(t["universities"]) == 2}
    return {p: ms for p, ms in pair_matches(data).items()
            if len({c.sport for c, _ in ms}) >= MIN_SPORTS or frozenset(p) in fixed}


def pair_dir(data, pair):
    return f'{data.unis[pair[0]]["slug"]}-vs-{data.unis[pair[1]]["slug"]}'


def _ordered(data):
    """対戦した競技が多い順。同じ数なら slug 順（大学の優劣は使わない）。"""
    return sorted(data.versus, key=lambda p: (-len({c.sport for c, _ in data.versus[p]}), pair_dir(data, p)))


def _match_row(data, c, m, a, b, rel):
    gs = data.gs
    flip = m["home"] != a
    sa, sb = (m["away_score"], m["home_score"]) if flip else (m["home_score"], m["away_score"])
    mark = gs.result_for(m, a)

    def side(name, won, first):
        link = data.uni_link(rel, name)
        if not won:
            return f'<span class="vs-team">{link}</span>'
        badge = '<span class="vs-mark">勝</span>'
        inner = f"{badge}<strong>{link}</strong>" if first else f"<strong>{link}</strong>{badge}"
        return f'<span class="vs-team">{inner}</span>'

    pk = m.get("pk")
    pk_html = f'<small>{gs.pk_text({"pk": pk[::-1] if flip else pk})}</small>' if pk else ""
    score = data.score_link(rel, c, m, f"{sa} - {sb}{pk_html}")
    draw = '<span class="vs-draw">引き分け</span>' if mark == "△" else ""
    day = gs.date_jp(m["date"]) if m.get("date") else "日付未掲載"
    return (f'<li><p class="vs-meta">{escape(day)}　<a href="{rel}{c.url}">{escape(c.name)}</a>（{c.year}年度）</p>'
            f'<p class="vs-match">{side(a, mark == "○", True)}<span class="vs-score">{score}{draw}</span>'
            f'{side(b, mark == "●", False)}</p></li>')


def _sport_section(data, sport, items, a, b, rel):
    genders = sorted({c.meta.get("gender") or "" for c, _ in items}, key=lambda g: (g != "男子", g != "女子", g))
    body = (f'<section data-c="{sport}"><h2 class="sport-head"><span class="icon-tile">'
            f'{data.gs.icon(data.gs.SPORT_ICONS.get(sport, "trophy"))}</span>{escape(data.sport_name(sport))}</h2>')
    for g in genders:
        ms = [(c, m) for c, m in items if (c.meta.get("gender") or "") == g]
        ms.sort(key=lambda x: (bool(x[1].get("date")), x[1].get("date") or "", x[0].year,
                               (x[1].get("time") or "").zfill(5)), reverse=True)
        marks = [data.gs.result_for(m, a) for _, m in ms]
        label = data.gender_label(sport, g) if g else ""
        if label:
            body += f"<h3>{escape(label)}</h3>"
        body += (f'<p class="vs-tally">{escape(a)} {marks.count("○")}勝・{escape(b)} {marks.count("●")}勝・'
                 f'引き分け{marks.count("△")}</p>'
                 '<ul class="vs-list">' + "".join(_match_row(data, c, m, a, b, rel) for c, m in ms) + "</ul>")
    return body + "</section>"


def _teikisen_section(data, pair, rel):
    items = [t for t in getattr(data, "teikisen", []) if set(t["universities"]) == set(pair)]
    if not items:
        return ""
    links = "".join(f'<li><a href="{rel}teikisen/index.html#{t["slug"]}">{escape(t["name"])}</a></li>'
                    for t in items)
    return f'<section><h2>この2校の定期戦</h2><ul class="vs-pairs">{links}</ul></section>'


def build_pair(data, pair):
    rel = "../../"
    a, b = pair
    ms = data.versus[pair]
    sports = [k for k in data.sports if any(c.sport == k for c, _ in ms)]
    years = "・".join(f"{y}年度" for y in sorted({c.year for c, _ in ms}))
    title = f"{a}と{b}の対戦"
    body = (f"<h1>{escape(title)}</h1>"
            f'<div class="vs-head"><p>{data.uni_link(rel, a)}</p><p>{data.uni_link(rel, b)}</p></div>'
            f'<p class="vs-count">掲載{len(sports)}競技・{len(ms)}試合（{years}）</p>'
            '<p class="note">当サイトに掲載している試合の集計です。過去のすべての対戦を含む通算成績ではありません。'
            f"掲載している年度は{years}です。公式記録は各連盟でご確認ください。</p>"
            + _teikisen_section(data, pair, rel)
            + "".join(_sport_section(data, k, [x for x in ms if x[0].sport == k], a, b, rel) for k in sports)
            + f'<p><a href="{rel}versus/index.html">ほかの大学の組み合わせを選ぶ</a></p>')
    pages.write(data, f"versus/{pair_dir(data, pair)}/", title, body,
                f"{a}と{b}の試合結果を、当サイトに掲載している{len(sports)}競技・{len(ms)}試合について競技ごとにまとめています。",
                crumbs=[("index.html", "トップ"), ("versus/index.html", "大学対決")])


def _pair_item(data, pair, rel):
    ms = data.versus[pair]
    return (f'<li><a href="{rel}versus/{pair_dir(data, pair)}/index.html">{escape(pair[0])}と{escape(pair[1])}</a>'
            f' <span class="note">（{len({c.sport for c, _ in ms})}競技・{len(ms)}試合）</span></li>')


def build_index(data):
    rel = "../"
    ordered = _ordered(data)
    unis = {data.unis[n]["slug"]: n for p in ordered for n in p}
    out = data.gs.SITE / "data"
    out.mkdir(parents=True, exist_ok=True)
    (out / "versus.json").write_text(
        json.dumps({"u": dict(sorted(unis.items())),
                    "p": sorted([data.unis[a]["slug"], data.unis[b]["slug"]] for a, b in ordered)},
                   ensure_ascii=False, separators=(",", ":")), encoding="utf-8")
    teikisen = ""
    if getattr(data, "teikisen", []):
        teikisen = (f'<section><h2>定期戦</h2><p><a href="{rel}teikisen/index.html">'
                    "大学どうしの定期戦の一覧を見る</a></p></section>")
    body = ("<h1>大学対決</h1>"
            '<p class="lead">2つの大学の対戦結果を、競技ごとにまとめて確認できます。</p>'
            '<div class="filters" id="vs-picker" data-src="../data/versus.json" hidden>'
            '<label>1校目 <select data-vs="a"><option value="">選んでください</option></select></label>'
            '<label>2校目 <select data-vs="b" disabled><option value="">選んでください</option></select></label>'
            '<button type="button" class="cta" data-vs="go" disabled>対戦を見る</button></div>'
            f"<section><h2>対戦した競技が多い組</h2>"
            '<p class="note">掲載している対戦の競技が多い順に並べています（大学の強さや優劣の順ではありません）。</p>'
            '<ul class="vs-pairs">' + "".join(_pair_item(data, p, rel) for p in ordered[:INDEX_LIMIT]) + "</ul>"
            f'<details class="events"><summary>すべての組を見る（{len(ordered)}組）</summary><ul class="vs-pairs">'
            + "".join(_pair_item(data, p, rel) for p in sorted(ordered, key=lambda p: pair_dir(data, p)))
            + "</ul></details></section>"
            + teikisen
            + f'<p class="note">当サイトで{MIN_SPORTS}競技以上の対戦を掲載している組と、定期戦のある組を載せています。</p>'
            + pages.script(rel, "versus.js"))
    pages.write(data, "versus/", "大学対決 2校の対戦結果を競技ごとに見る", body,
                "大学を2つ選んで、掲載している試合の対戦結果を競技ごとに確認できます。")


def build(data):
    data.versus = select_pairs(data)
    if not data.versus:
        return
    for pair in sorted(data.versus, key=lambda p: pair_dir(data, p)):
        build_pair(data, pair)
    build_index(data)


def uni_links(data, name, rel):
    """大学ページ用。その大学の対決ページへのリンク（最大6件）。無ければ空文字。"""
    if not getattr(data, "versus", None):
        return ""
    mine = [p for p in _ordered(data) if name in p][:UNI_LIMIT]
    if not mine:
        return ""
    links = ""
    for p in mine:
        other = p[1] if p[0] == name else p[0]
        links += (f'<li><a href="{rel}versus/{pair_dir(data, p)}/index.html">{escape(other)}との対戦</a>'
                  f' <span class="note">（{len({c.sport for c, _ in data.versus[p]})}競技）</span></li>')
    return f'<section><h2>大学対決</h2><ul class="vs-pairs">{links}</ul></section>'


def inject(data):
    """大学ページの目印 <!--versus:slug--> を部品に置き換える。"""
    for name, u in data.unis.items():
        path = data.gs.SITE / "universities" / u["slug"] / "index.html"
        marker = f'<!--versus:{u["slug"]}-->'
        if not path.exists():
            continue
        html = path.read_text(encoding="utf-8")
        if marker in html:
            path.write_text(html.replace(marker, uni_links(data, name, "../../")), encoding="utf-8")

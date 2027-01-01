# -*- coding: utf-8 -*-
"""チーム成績（得点・失点など）。掲載している試合の結果から、大会ごとに計算する。

- 大会をまたいだ順位や独自の点数は作らない。比べるのは同じ大会の中に限る。
- 公式の順位表の試合数・得失点と合わない大会は載せない。
- 不戦勝・不戦敗とみられる試合は、得点が実力を表さないので計算から外す。
手元での確認: python -m hub.teamstats （pipeline/ で実行。site/stats/ を書き出す）
"""
import math
from collections import defaultdict
from html import escape

from config import SPORTS, today_jst
from . import records

BASE = "stats/"
# 競技ごとの得点の呼び方と、無失点の試合を数えるか
SCORE_SPORTS = {"soccer": ("得点", "失点", True), "baseball": ("得点", "失点", True), "basketball": ("得点", "失点", False),
                "rugby": ("得点", "失点", False), "amefoot": ("得点", "失点", False), "handball": ("得点", "失点", False),
                "lacrosse": ("得点", "失点", False)}
MIN_TEAMS, MIN_GAMES = 4, 3
TOP = 3
NOTE = "掲載している試合の結果から計算した数字で、連盟の公式記録ではありません。"

STYLE = """
/* チーム成績 */
.ts-top { display:grid; grid-template-columns:repeat(auto-fit, minmax(min(215px,100%),1fr)); gap:.8rem; margin:.6rem 0 1rem; }
.ts-top > div { background:var(--surface); border:1px solid var(--line); border-radius:12px; padding:.8rem 1rem; min-width:0; }
.ts-top h3 { margin:0 0 .4rem; font-size:.85rem; color:var(--sub); }
.ts-top ol { list-style:none; margin:0; padding:0; }
.ts-top li { display:grid; grid-template-columns:1.8em minmax(0,1fr) auto; gap:.3rem; align-items:baseline; padding:.25rem 0; font-size:.9rem; }
.ts-top li > :first-child { color:var(--sub); font-size:.8rem; }
.ts-top li strong { color:var(--navy); font-variant-numeric:tabular-nums; }
.ts-table td, .ts-table th { font-variant-numeric:tabular-nums; }
.ts-table td:not(:nth-child(2)), .ts-table th:not(:nth-child(2)) { text-align:right; white-space:nowrap; }
.ts-table td:nth-child(2) { min-width:8.5em; }
.ts-comp { background:var(--surface); border:1px solid var(--line); border-radius:12px; margin:.6rem 0; }
.ts-comp summary { cursor:pointer; min-height:48px; padding:.7rem 1rem; font-weight:700; color:var(--navy); }
.ts-comp summary span { display:block; font-weight:400; font-size:.8rem; color:var(--sub); }
.ts-comp > div { padding:0 1rem 1rem; }
.ts-comp .ts-top > div { background:none; }
"""


def r1(x):
    """小数1桁に四捨五入する（round や :.1f は 15.25 を 15.2 にする）。"""
    return math.floor(x * 10 + 0.5 + 1e-9) / 10


def is_forfeit(m):
    note = m.get("note") or ""
    return "不戦" in note or "棄権" in note or records.is_unplayed_like(m)


def tally(matches):
    """大学ごとの集計。{大学: {games, gf, ga, best, clean}}"""
    out = defaultdict(lambda: {"games": 0, "gf": 0, "ga": 0, "best": 0, "clean": 0})
    for m in matches:
        if m.get("status", "played") != "played" or m.get("home_score") is None or m.get("away_score") is None:
            continue        # 高校のデータは終わった試合に限るので status を持たない
        for me, foe in (("home", "away"), ("away", "home")):
            t, f, a = out[m[me]], m[me + "_score"], m[foe + "_score"]
            t["games"] += 1
            t["gf"] += f
            t["ga"] += a
            t["best"] = max(t["best"], f)
            t["clean"] += a == 0
    return dict(out)


def agrees(matches, standings):
    """公式の順位表と合うか。得失点の記載があれば得失点で、なければ試合数で確かめる。"""
    got = tally(matches)
    seen = 0
    for r in standings:
        t = got.get(r["team"])
        if t is None:
            return False
        if r.get("goals_for") is not None:
            if (t["gf"], t["ga"]) != (r["goals_for"], r["goals_against"]):
                return False
        elif r.get("games") != t["games"]:
            return False
        seen += 1
    return seen > 0


def comp_rows(matches, standings):
    """(1試合平均の得点が多い順の行, 除いた不戦の試合数)。載せられない大会は None。"""
    if not agrees(matches, standings):
        return None
    ms = records.scored(matches)
    played = [m for m in ms if not is_forfeit(m)]
    names = {r["team"] for r in standings}
    rows = [dict(t, team=n, avg_gf=t["gf"] / t["games"], avg_ga=t["ga"] / t["games"])
            for n, t in tally(played).items() if n in names]
    if len(rows) < MIN_TEAMS or min(r["games"] for r in rows) < MIN_GAMES:
        return None
    rows.sort(key=lambda r: (-r["avg_gf"], r["avg_ga"], r["team"]))
    return rows, len(ms) - len(played)


def ranked(rows, key, reverse=True):
    """[(順位, 行)]。表示する小数1桁（合計は整数）が同じなら同順位。"""
    val = lambda r: r1(key(r))
    rows = sorted(rows, key=lambda r: (-val(r) if reverse else val(r), r["team"]))
    out = []
    for i, r in enumerate(rows):
        out.append((out[-1][0] if i and val(out[-1][1]) == val(r) else i + 1, r))
    return out


def top_list(title, rows, key, link, fmt="{:.1f}", reverse=True):
    items = [x for x in ranked(rows, key, reverse) if x[0] <= TOP]
    if len(items) > TOP + 2:
        last = items[-1][0]         # 同順位が多すぎる最後の順位は、表に任せる
        items = [x for x in items if x[0] < last]
    if not items:
        return ""
    return (f"<div><h3>{title}</h3><ol>" + "".join(
        f"<li><span>{n}位</span><span>{link(r['team'])}</span><strong>{fmt.format(r1(key(r)))}</strong></li>" for n, r in items) + "</ol></div>")


def tops(rows, clean, link, more=""):
    return ('<div class="ts-top">' + top_list("得点が多い（1試合平均）", rows, lambda r: r["avg_gf"], link)
            + top_list("失点が少ない（1試合平均）", rows, lambda r: r["avg_ga"], link, reverse=False)
            + (top_list("無失点の試合", rows, lambda r: r["clean"], link, "{:.0f}試合") if clean and any(r["clean"] for r in rows)
               else top_list("1試合の最多得点", rows, lambda r: r["best"], link, "{:.0f}")) + more + "</div>")


def table(rows, clean, link, head="大学", extra=None):
    """extra: (見出し, 行から文字を作る関数)"""
    ths = ["順位", head, "試合", "平均得点", "平均失点", "総得点", "総失点", "得失点差", "最多得点"] + (["無失点"] if clean else [])
    body = ""
    for n, r in ranked(rows, lambda r: r["avg_gf"]):
        cells = [n, link(r["team"]), r["games"], f'{r1(r["avg_gf"]):.1f}', f'{r1(r["avg_ga"]):.1f}', r["gf"], r["ga"],
                 f'{r["gf"] - r["ga"]:+d}'.replace("+0", "0"), r["best"]] + ([r["clean"]] if clean else [])
        if extra:
            cells.append(extra[1](r))
        body += "<tr>" + "".join(f"<td>{c}</td>" for c in cells) + "</tr>"
    ths += [extra[0]] if extra else []
    return ('<div class="tbl"><table class="ts-table"><thead><tr>' + "".join(f"<th>{t}</th>" for t in ths)
            + f"</tr></thead><tbody>{body}</tbody></table></div>")


def collect(data, sport):
    """[(大会, 行, 不戦の数)] 今年度のリーグ戦。"""
    out = []
    for c in data.comps_of(sport, SPORTS[sport]["season_year"]):
        if c.kind == "league" and not c.meta.get("no_standings"):
            got = comp_rows(c.matches, c.standings)
            if got:
                out.append((c, *got))
    return out


def sport_page(data, sport, comps):
    from . import pages
    rel, name, clean = "../../", data.sport_name(sport), SCORE_SPORTS[sport][2]
    link = lambda n: data.uni_link(rel, n)
    groups = defaultdict(list)
    for x in comps:
        groups[x[0].meta.get("group") or "リーグ戦"].append(x)
    body = (f'<h1>大学{escape(name)} チーム別の得点・失点ランキング</h1>'
            f'<p class="lead">{SPORTS[sport]["season_year"]}年度のリーグ戦{len(comps)}大会の、チーム別の成績です。</p>'
            f'<p class="note">順位は同じ大会の中で、1試合平均の得点が多い順に付けています。{NOTE}'
            '不戦の試合は計算から除いています。公式の順位表と数字が合わない大会は載せていません。</p>')
    first, today = True, today_jst().isoformat()
    for g, xs in groups.items():
        inner = ""
        for c, rows, skipped in xs:
            left = sum(m["status"] == "scheduled" and (m.get("date") or "") >= today for m in c.matches)
            info = f"{len(rows)}チーム・{sum(r['games'] for r in rows) // 2}試合" + ("（開催中）" if left else "") + (f"・不戦{skipped}試合を除く" if skipped else "")
            inner += (f'<details class="ts-comp" id="{escape(c.code)}"{" open" if first else ""}><summary>{escape(c.name)}<span>{info}</span></summary><div>'
                      + tops(rows, clean, link) + table(rows, clean, link)
                      + f'<p class="jr-links"><a href="{rel}{c.url}">{escape(c.name)}の順位表と試合結果</a></p></div></details>')
            first = False
        body += f'<section data-nav="stats_comp"><h2>{escape(g)}</h2>{inner}</section>'
    # ページ内リンクで来たときに、該当の大会を開く
    body += ('<script>(function(){function f(){var d=location.hash&&document.getElementById(decodeURIComponent(location.hash.slice(1)));'
             'if(d&&d.tagName==="DETAILS"){d.open=true;d.scrollIntoView();}}addEventListener("hashchange",f);f();})();</script>')
    pages.write(data, f"{BASE}{sport}/", f"大学{name} チーム別の得点・失点ランキング {SPORTS[sport]['season_year']}年度", body,
                f"大学{name}のリーグ戦{len(comps)}大会の、チーム別の平均得点・平均失点・得失点差・1試合最多得点を大会ごとに掲載。",
                crumbs=[("index.html", "トップ"), (BASE + "index.html", "チーム成績")])


def hub_page(data, built, highschool):
    from . import pages
    rel, cards = "../", ""
    for sport, comps in built:
        c = comps[0][0]
        cards += (f'<div class="digest-card" data-c="{sport}"><p class="cat-line">{data.gs.sport_tag(sport)}</p>'
                  f'<h3><a href="{sport}/index.html">大学{escape(data.sport_name(sport))}</a></h3>'
                  f'<p class="note">{escape(c.name)}など{len(comps)}大会</p></div>')
    hs = "".join(f'<div class="digest-card" data-c="{s}"><p class="cat-line">{data.gs.sport_tag(s)}</p>'
                 f'<h3><a href="{rel}{p}index.html">{escape(n)}</a></h3></div>' for s, n, p in highschool)
    body = ('<h1>チーム別の得点・失点ランキング</h1><p class="lead">得点の多いチーム、失点の少ないチームを、大会ごとに見られます。</p>'
            f'<p class="note">{NOTE}</p><section data-nav="stats_sports"><h2>大学のリーグ戦</h2><div class="digest">{cards}</div></section>'
            + (f'<section data-nav="stats_highschool"><h2>高校の全国大会</h2><div class="digest">{hs}</div></section>' if hs else ""))
    pages.write(data, BASE, "チーム別の得点・失点ランキング 大学・高校", body,
                "大学のリーグ戦と高校の全国大会の、チーム別の得点・失点・得失点差を大会ごとに掲載。")


def add_link(path, html, mark="stats_entry"):
    """見出しのまとまりのあと、最初の節の前に入口を足す。"""
    if not path.exists():
        return False
    text = path.read_text(encoding="utf-8")
    if f'data-nav="{mark}"' in text or "</h1>" not in text:
        return False
    i = text.index("</h1>") + 5
    nxt = text.find("<section", i)
    if nxt < 0:
        return False
    i = nxt
    path.write_text(text[:i] + html + text[i:], encoding="utf-8")
    return True


def build(data, highschool=()):
    """highschool: [(競技, 大会名, 成績ページのパス)]"""
    built = []
    for sport in SCORE_SPORTS:
        comps = collect(data, sport) if sport in data.sports else []
        if not comps:
            continue
        sport_page(data, sport, comps)
        built.append((sport, comps))
        entry = '<p class="jr-links" data-nav="stats_entry"><a href="{}">{}</a></p>'
        add_link(data.gs.SITE / sport / "index.html", entry.format(f"../{BASE}{sport}/index.html", "チーム別の得点・失点ランキング"))
        for c, *_ in comps:
            add_link(data.gs.SITE / c.path / "index.html",
                     entry.format(f"../../{BASE}{sport}/index.html#{c.code}", "この大会の得点・失点ランキング"))
    if built or highschool:
        hub_page(data, built, highschool)
    return built


if __name__ == "__main__":
    import generate_site as site
    from highschool import build as hs
    from hub import highlight, journey, store
    site.GA_MEASUREMENT_ID = ""      # 手元の確認を計測に混ぜない
    b = hs.build_all(site)
    d = store.load(site, {k: {} for k in SPORTS if (site.SITE / k).exists()})
    out = build(d, b.stats_links())
    css = site.SITE / "style.css"
    text = css.read_text(encoding="utf-8").split("\n/* 高校スポーツ */")[0].split("\n/* チーム成績 */")[0]
    for x in (journey.STYLE, highlight.STYLE, hs.STYLE, STYLE):
        text += "" if x in text else x
    css.write_text(text, encoding="utf-8")
    for s, cs in out:
        total = [c for c in d.comps_of(s, SPORTS[s]["season_year"]) if c.kind == "league"]
        print(s, f"{len(cs)}/{len(total)}大会", "載せない:", [c.code for c in total if c.code not in {x[0].code for x in cs}])

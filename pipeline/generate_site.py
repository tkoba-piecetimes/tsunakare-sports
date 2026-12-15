# -*- coding: utf-8 -*-
"""data/<sport>/leagues/<code>/ の正規化JSONから静的サイト（site/）を生成する。

URL構造:
  site/index.html                              競技の一覧
  site/<sport>/index.html                      競技トップ
  site/<sport>/<league>/index.html             リーグトップ
  site/<sport>/<league>/schedule/              日程・結果
  site/<sport>/<league>/standings/             順位表
  site/<sport>/<league>/teams/                 大学一覧
  site/<sport>/<league>/teams/<slug>/          大学ページ（末尾に就活相談の帯）
  site/<sport>/<league>/matches/<id>/          試合ページ（JSON-LD）
"""
import json
import shutil
import sys
from datetime import date
from html import escape
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from config import (GA_MEASUREMENT_ID, SHUKATSU_EVENT, SHUKATSU_URL_TMPL, SITE_BASE,  # noqa: E402
                    SITE_NAME, SPORTS)
from team_slugs import slug_for  # noqa: E402

ROOT = Path(__file__).resolve().parent.parent
DATA = ROOT / "data"
SITE = ROOT / "site"
ASSETS = ROOT / "assets"

WEEKDAYS_JP = ["月", "火", "水", "木", "金", "土", "日"]
_sitemap: list[str] = []
_link_checked_pages: list[str] = []


# ---------------------------------------------------------------- data

def is_sub_event(meta):
    """入れ替え戦・順位決定戦など、通常のリーグ戦ではない大会。"""
    lab = meta["label"]
    return any(k in lab for k in ("入替", "入れ替え", "決定戦"))


def load_sport(sport):
    leagues = []
    root = DATA / sport / "leagues"
    if not root.exists():
        return leagues
    for d in root.iterdir():
        if not (d / "meta.json").exists():
            continue
        lg = {n: json.loads((d / f"{n}.json").read_text(encoding="utf-8"))
              for n in ("meta", "matches", "standings", "teams")}
        lg["code"] = d.name
        lg["sport"] = sport
        leagues.append(lg)
    leagues.sort(key=lambda lg: lg["meta"]["order"])
    return leagues


def build_registry(leagues):
    """大学（性別＋名称）ごとに、ページを置くホームリーグと所属リーグ一覧を決める。"""
    reg = {}
    for lg in leagues:
        for t in lg["teams"]:
            e = reg.setdefault((lg["meta"]["gender"], t),
                               {"name": t, "gender": lg["meta"]["gender"], "leagues": []})
            e["leagues"].append(lg)

    def pref(lg):
        m = lg["meta"]
        return (m["kind"] == "intercollege", is_sub_event(m), m["order"])

    used = {}
    for key in sorted(reg):
        e = reg[key]
        home = min(e["leagues"], key=pref)
        e["home"] = home["code"]
        slug = slug_for(e["name"])
        base, n = slug, 2
        while (home["code"], slug) in used:
            slug = f"{base}-{n}"
            n += 1
        used[(home["code"], slug)] = key
        e["slug"] = slug
    return reg


# ---------------------------------------------------------------- text helpers

def date_jp(iso, with_year=True):
    if not iso:
        return "日付未掲載"
    d = date.fromisoformat(iso)
    return (f"{d.year}年" if with_year else "") + f"{d.month}月{d.day}日（{WEEKDAYS_JP[d.weekday()]}）"


def team_label(sp, gender, name):
    return f"{name} {gender}{sp['team_suffix']}"


def result_for(m, team):
    if m["status"] != "played":
        return None
    gf = m["home_score"] if m["home"] == team else m["away_score"]
    ga = m["away_score"] if m["home"] == team else m["home_score"]
    return "○" if gf > ga else "●"


def mark_html(mk):
    return f'<span class="mk mk-{"w" if mk == "○" else "l"}">{mk}</span>'


def match_sort_key(m):
    return (m["date"] or "", m["time"] or "")


# ---------------------------------------------------------------- page shell

def style_override(sp):
    if not sp:
        return ""
    return (f"<style>:root{{--accent:{sp['accent']};--accent-dark:{sp['accent_dark']};"
            f"--accent-soft:{sp['accent_soft']};}}</style>\n")


CTA_VIEW_SCRIPT = """<script>
(function () {
  if (!('IntersectionObserver' in window)) { return; }
  var seen = new WeakSet();
  var io = new IntersectionObserver(function (entries) {
    entries.forEach(function (en) {
      if (en.isIntersecting && !seen.has(en.target)) {
        seen.add(en.target);
        window.gtag && gtag('event', 'cta_view', {cta: en.target.dataset.cta, position: en.target.dataset.position});
      }
    });
  }, {threshold: 0.5});
  document.querySelectorAll('[data-cta][data-position]').forEach(function (el) { io.observe(el); });
})();
</script>"""


def page(path, title, body, *, sport=None, desc="", extra_head="", subnav="",
         og_type="website", crumbs=None, sources=None, footer_text=None):
    """path は 'basketball/kanto-m-1/schedule/' のようにスラッシュ終わり。ルートは ''。"""
    depth = len([p for p in path.split("/") if p])
    rel = "../" * depth
    sp = SPORTS.get(sport) if sport else None
    _sitemap.append(path)
    url = SITE_BASE + path
    desc = desc or f"{SITE_NAME}。大学スポーツの試合結果・日程・順位表を毎日更新。"
    ga = ""
    if GA_MEASUREMENT_ID:
        ga = (f'<script async src="https://www.googletagmanager.com/gtag/js?id={GA_MEASUREMENT_ID}"></script>'
              "<script>window.dataLayer=window.dataLayer||[];function gtag(){dataLayer.push(arguments);}"
              f"gtag('js',new Date());gtag('config','{GA_MEASUREMENT_ID}');</script>")
    og_image = ""
    if (ASSETS / "ogp.png").exists():
        og_image = (f'<meta property="og:image" content="{SITE_BASE}assets/ogp.png">\n'
                    '<meta name="twitter:card" content="summary_large_image">\n')
    nav_items = [("index.html", "トップ")] + [
        (f"{k}/index.html", v["name"]) for k, v in SPORTS.items()]
    nav = "".join(f'<a href="{rel}{h}">{escape(l)}</a>' for h, l in nav_items)
    crumb_html = ""
    if crumbs:
        crumb_html = ('<nav class="breadcrumb">' + " › ".join(
            f'<a href="{rel}{h}">{escape(l)}</a>' for h, l in crumbs) + "</nav>")
    src_html = ""
    if sources:
        src_html = ("<p>データの出所: " + " / ".join(
            f'<a href="{escape(u)}" rel="noopener" target="_blank">{escape(l)}</a>'
            for l, u in sources) + "</p>")
    return f"""<!DOCTYPE html>
<html lang="ja">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>{escape(title)}</title>
<meta name="description" content="{escape(desc)}">
<meta property="og:title" content="{escape(title)}">
<meta property="og:description" content="{escape(desc)}">
<meta property="og:type" content="{og_type}">
<meta property="og:url" content="{escape(url)}">
<meta property="og:site_name" content="{escape(SITE_NAME)}">
{og_image}<link rel="icon" href="{rel}assets/favicon.svg" type="image/svg+xml">
<link rel="canonical" href="{escape(url)}">
{extra_head}{ga}
<link rel="stylesheet" href="{rel}style.css">
{style_override(sp)}</head>
<body>
<header class="site-header">
  <div class="header-inner">
    <a class="brand" href="{rel}index.html"><span class="brand-tick"></span>{escape(SITE_NAME)}</a>
    <nav class="global-nav">{nav}</nav>
  </div>
</header>
{subnav}
<main>
{crumb_html}
{body}
</main>
<footer class="site-footer">
  <div class="footer-inner">
    <p class="footer-brand">{escape(SITE_NAME)}</p>
    <nav class="footer-nav">{nav}</nav>
    {src_html}
    <p>{escape(footer_text) if footer_text else "試合結果・順位表は各連盟の公式サイトの公開情報をもとに毎日更新しています。掲載内容の確定情報は、各連盟の公式サイトでご確認ください。"}</p>
  </div>
</footer>
{CTA_VIEW_SCRIPT}
</body>
</html>"""


def write_page(path, html):
    out = SITE / path / "index.html" if path else SITE / "index.html"
    out.parent.mkdir(parents=True, exist_ok=True)
    out.write_text(html, encoding="utf-8")


def league_subnav(lg, rel_to_league):
    L = rel_to_league
    items = [("index.html", "リーグトップ"), ("schedule/index.html", "日程・結果"),
             ("standings/index.html", "順位表"), ("teams/index.html", "大学一覧")]
    links = "".join(f'<a href="{L}{h}">{l}</a>' for h, l in items)
    return ('<div class="league-nav"><div class="league-nav-inner">'
            f'<span class="league-name">{escape(lg["meta"]["name"])}</span>{links}</div></div>')


def source_list(lg):
    m = lg["meta"]
    out = [(m["federation"] + " 公式サイト", m["federation_url"])]
    for u in m["source_urls"]:
        out.append((("順位表ページ" if "ranking" in u else "日程・結果ページ"), u))
    return out


def source_block(lg):
    m = lg["meta"]
    links = "".join(
        f'<li><a href="{escape(u)}" rel="noopener" target="_blank">{escape(l)}</a></li>'
        for l, u in source_list(lg))
    return ('<section><h2>データの出所</h2>'
            f'<p>試合の日付・会場・対戦校・スコアと順位表は、{escape(m["federation"])}の公式サイトに'
            f'掲載されている{m["season_year"]}年度の情報をもとにしています（情報更新日: {escape(m["fetched_at"][:10])}）。</p>'
            f'<ul>{links}</ul></section>')


# ---------------------------------------------------------------- components

def team_href(reg, rel, gender, name):
    e = reg.get((gender, name))
    if not e:
        return None
    return f'{rel}{e["home"]}/teams/{e["slug"]}/index.html'


def team_link(reg, rel_to_sport, gender, name):
    h = team_href(reg, rel_to_sport, gender, name)
    return f'<a href="{h}">{escape(name)}</a>' if h else escape(name)


def match_row(lg, reg, m, rel_sport, rel_league):
    g = lg["meta"]["gender"]
    score = (f'{m["home_score"]} - {m["away_score"]}' if m["status"] == "played"
             else escape(m.get("note") or "未実施"))
    time_s = f' {m["time"]}' if m["time"] else ""
    return ("<tr>"
            f'<td>{escape(date_jp(m["date"], False))}{time_s}</td>'
            f'<td>{team_link(reg, rel_sport, g, m["home"])}</td>'
            f'<td class="score"><a href="{rel_league}matches/{m["id"]}/index.html">{score}</a></td>'
            f'<td>{team_link(reg, rel_sport, g, m["away"])}</td>'
            f'<td class="venue">{escape(m["venue"] or "会場の記載なし")}</td></tr>')


def match_table(rows):
    return ('<div class="tbl"><table><thead><tr><th>日時</th><th>対戦校</th><th>スコア</th>'
            '<th>対戦校</th><th>会場</th></tr></thead><tbody>' + rows + '</tbody></table></div>')


def standings_table(lg, reg, rel_sport):
    s = lg["standings"]
    g = lg["meta"]["gender"]
    has_pts = any(x.get("points") is not None for x in s)
    head = "<th>順位</th><th>大学</th><th>試合</th><th>勝</th><th>負</th><th>勝率</th>"
    if has_pts:
        head += "<th>勝ち点</th>"
    rows = ""
    for x in s:
        rows += (f'<tr><td class="rank">{x["rank"]}</td>'
                 f'<td>{team_link(reg, rel_sport, g, x["team"])}</td>'
                 f'<td>{x["games"]}</td><td>{x["wins"]}</td><td>{x["losses"]}</td>'
                 f'<td>{x["win_rate"] if x["win_rate"] else "—"}</td>'
                 + (f'<td>{x["points"] if x["points"] is not None else "—"}</td>' if has_pts else "")
                 + "</tr>")
    return f'<div class="tbl"><table><thead><tr>{head}</tr></thead><tbody>{rows}</tbody></table></div>'


def standings_notes(lg):
    s, m = lg["standings"], lg["meta"]
    notes = []
    if any(x["win_rate_is_computed"] for x in s):
        notes.append("公式の順位表では勝率の欄が空欄（または欄がない）のため、勝率は公式の勝敗から編集部が計算した参考値です（勝÷（勝＋負））。順位は公式の表のとおりです。")
    if m.get("rank_from_order"):
        notes.append("公式の順位表には順位の数字が表示されていないため、公式の表の並び順を順位として表示しています。同じ成績の大学の並びも公式の表に従っています。")
    # 公式の表と試合一覧の集計が一致しない場合の注記
    w, l = {}, {}
    for mt in lg["matches"]:
        if mt["status"] == "played":
            win, lose = ((mt["home"], mt["away"]) if mt["home_score"] > mt["away_score"]
                         else (mt["away"], mt["home"]))
            w[win] = w.get(win, 0) + 1
            l[lose] = l.get(lose, 0) + 1
    if any((x["wins"], x["losses"]) != (w.get(x["team"], 0), l.get(x["team"], 0)) for x in s):
        notes.append("公式の順位表の勝敗には、このページの日程・結果に含まれない試合（前段階の成績の引き継ぎなど）が含まれている場合があります。順位表は公式の表をそのまま掲載しています。")
    return "".join(f'<p class="note">{escape(n)}</p>' for n in notes)


def shukatsu_band(sport):
    url = SHUKATSU_URL_TMPL.format(sport=sport)
    ev = SHUKATSU_EVENT
    return ('<section class="cta-band" data-cta="%s" data-position="shukatsu_band">'
            '<p class="cta-band-head"><span class="pr-badge">PR</span>部活と就活の両立、一人で悩んでいませんか？</p>'
            '<p class="note">ツナカレ就活では、部活と両立できる就活の相談を無料で受け付けています。</p>'
            '<p><a class="cta" href="%s" target="_blank" rel="noopener sponsored" '
            "onclick=\"window.gtag&&gtag('event','%s')\">就活相談に登録する →</a></p></section>"
            % (ev, escape(url), ev))


def jsonld_event(sp, lg, m):
    g = lg["meta"]["gender"]
    data = {
        "@context": "https://schema.org", "@type": "SportsEvent",
        "name": f'{lg["meta"]["name"]} {m["home"]} vs {m["away"]}',
        "sport": sp["schema_sport"],
        "eventStatus": ("https://schema.org/EventScheduled"),
        "homeTeam": {"@type": "SportsTeam", "name": team_label(sp, g, m["home"])},
        "awayTeam": {"@type": "SportsTeam", "name": team_label(sp, g, m["away"])},
    }
    if m["date"]:
        data["startDate"] = m["date"] + (f'T{int(m["time"][:m["time"].index(":")]):02d}:{m["time"][-2:]}:00+09:00'
                                         if m["time"] else "")
    if m["venue"]:
        data["location"] = {"@type": "Place", "name": m["venue"]}
    return ('<script type="application/ld+json">'
            + json.dumps(data, ensure_ascii=False) + "</script>")


# ---------------------------------------------------------------- builders

def build_root(sport_stats):
    cards = ""
    for key, sp in SPORTS.items():
        st = sport_stats.get(key)
        if not st:
            continue
        chips = (f'<span class="cat">{st["leagues"]}大会</span> <span class="cat">{st["teams"]}校</span>'
                 if st.get("form") == "meet" else
                 f'<span class="cat">{st["leagues"]}大会</span> '
                 f'<span class="cat">{st["teams"]}チーム</span> '
                 f'<span class="cat">{st["matches"]}試合</span>')
        cards += (f'<div class="digest-card sport-card" style="border-top:4px solid {sp["accent"]}">'
                  f'<h3><a href="{key}/index.html">{escape(sp["name"])}</a></h3>'
                  f'<p class="cat-line">{chips}</p></div>')
    body = ('<div class="hero"><p class="hero-kicker">College Sports</p>'
            '<h1>大学スポーツの試合結果・日程・順位を、競技をまたいで毎日更新</h1>'
            '<p class="hero-sub">各競技の連盟公式サイトの公開情報をもとにまとめています。</p></div>'
            '<section><h2>掲載している競技</h2><div class="digest">' + cards + '</div></section>')
    write_page("", page("", f"{SITE_NAME} | 大学スポーツの試合結果・日程・順位表", body,
                        desc="大学スポーツの試合結果・日程・順位表を毎日更新。競技ごとに連盟公式サイトの公開情報をまとめています。"))


def build_sport(sport, leagues, reg):
    sp = SPORTS[sport]
    rel = "../"
    total_matches = sum(len(lg["matches"]) for lg in leagues)
    body = (f'<div class="hero"><p class="hero-kicker">{escape(sp["kicker"])}</p>'
            f'<h1>大学{escape(sp["name"])}の試合結果・日程・順位を毎日更新</h1>'
            f'<p class="hero-sub">関東の男子・女子リーグ戦と全国大会（インカレ）。'
            f'全{len(leagues)}大会・{len(reg)}チーム・{total_matches}試合を掲載。</p></div>')
    for grp in sp["groups"]:
        gl = [lg for lg in leagues if lg["meta"]["group"] == grp]
        if not gl:
            continue
        body += f'<section><h2>{escape(grp)}</h2><div class="digest">'
        for lg in gl:
            played = sum(1 for m in lg["matches"] if m["status"] == "played")
            body += (f'<div class="digest-card"><h3><a href="{lg["code"]}/index.html">'
                     f'{escape(lg["meta"]["label"])}</a></h3>'
                     f'<p class="cat-line"><span class="cat">{len(lg["teams"])}校</span> '
                     f'<span class="cat">{played}/{len(lg["matches"])}試合消化</span></p></div>')
        body += '</div></section>'
    recent = sorted(((m, lg) for lg in leagues for m in lg["matches"]
                     if m["status"] == "played" and m["date"]),
                    key=lambda x: match_sort_key(x[0]), reverse=True)[:10]
    if recent:
        rows = "".join(
            "<tr>" + f'<td>{escape(date_jp(m["date"], False))}</td>'
            f'<td><a href="{lg["code"]}/index.html">{escape(lg["meta"]["name"])}</a></td>'
            f'<td>{team_link(reg, "", lg["meta"]["gender"], m["home"])}</td>'
            f'<td class="score"><a href="{lg["code"]}/matches/{m["id"]}/index.html">{m["home_score"]} - {m["away_score"]}</a></td>'
            f'<td>{team_link(reg, "", lg["meta"]["gender"], m["away"])}</td></tr>'
            for m, lg in recent)
        body += ('<section><h2>最新の結果</h2><div class="tbl"><table><thead><tr><th>日付</th><th>大会</th>'
                 '<th>対戦校</th><th>スコア</th><th>対戦校</th></tr></thead><tbody>' + rows
                 + '</tbody></table></div></section>')
    fed = {}
    for lg in leagues:
        fed[lg["meta"]["federation"]] = lg["meta"]["federation_url"]
    body += ('<section><h2>データの出所</h2><ul>' + "".join(
        f'<li><a href="{escape(u)}" rel="noopener" target="_blank">{escape(n)}</a></li>'
        for n, u in fed.items()) + '</ul></section>')
    write_page(sport + "/", page(
        sport + "/", f"大学{sp['name']}の試合結果・順位表 | {SITE_NAME}", body, sport=sport,
        desc=f"関東の男子・女子リーグ戦と全国大会（インカレ）の大学{sp['name']}の試合結果・日程・順位表を毎日更新。",
        crumbs=[("index.html", "トップ")],
        sources=[(n, u) for n, u in fed.items()]))


def build_league(sport, lg, leagues, reg):
    sp = SPORTS[sport]
    code, meta = lg["code"], lg["meta"]
    g = meta["gender"]
    base = f"{sport}/{code}/"
    name = meta["name"]
    Rs = "../"  # リーグトップから競技トップへ
    sub = league_subnav(lg, "")
    played = sorted((m for m in lg["matches"] if m["status"] == "played"),
                    key=match_sort_key, reverse=True)
    scheduled = sorted((m for m in lg["matches"] if m["status"] != "played"), key=match_sort_key)
    crumbs = [("index.html", "トップ"), (f"{sport}/index.html", f"大学{sp['name']}")]

    # --- リーグトップ
    body = f'<h1>{escape(name)} 2026年度の試合結果・順位</h1>'
    body += (f'<p class="lead">{escape(meta["federation"])}が公表している{meta["season_year"]}年度の'
             f'{escape(meta["label"])}の結果です。{len(lg["teams"])}校・全{len(lg["matches"])}試合、毎日更新しています。</p>')
    if lg["standings"]:
        body += ('<section><h2>順位表</h2>' + standings_table(lg, reg, Rs) + standings_notes(lg)
                 + '<p class="more"><a class="cta" href="standings/index.html">順位表のページへ →</a></p></section>')
    else:
        body += ('<section><h2>順位表</h2><p>この大会は、公式サイトで順位表の形では公開されていません'
                 '（組み合わせ表がPDFで公開されています）。日程・結果をご覧ください。</p></section>')
    if played:
        body += ('<section><h2>最新の試合結果</h2>'
                 + match_table("".join(match_row(lg, reg, m, Rs, "") for m in played[:8]))
                 + '<p class="more"><a class="cta" href="schedule/index.html">全試合の日程・結果 →</a></p></section>')
    if scheduled:
        body += ('<section><h2>これからの試合</h2>'
                 + match_table("".join(match_row(lg, reg, m, Rs, "") for m in scheduled[:8])) + '</section>')
    else:
        body += '<section><h2>これからの試合</h2><p>この大会は全試合が終了しており、今後の予定はありません。</p></section>'
    body += source_block(lg)
    write_page(base, page(base, f"{name} 2026 結果・順位表 | {SITE_NAME}", body, sport=sport,
                          desc=f"{name}（{meta['season_year']}年度）の試合結果・日程・順位表を毎日更新。出典: {meta['federation']}。",
                          subnav=sub, crumbs=crumbs, sources=source_list(lg)[:1]))

    # --- 日程・結果
    by_date = {}
    for m in sorted(lg["matches"], key=match_sort_key):
        by_date.setdefault(m["date"], []).append(m)
    body = f'<h1>{escape(name)} 日程・結果</h1><p class="lead">全{len(lg["matches"])}試合。スコアから各試合のページに進めます。</p>'
    for d, ms in by_date.items():
        body += f'<h3>{escape(date_jp(d))}</h3>' + match_table(
            "".join(match_row(lg, reg, m, "../../", "../") for m in ms))
    body += source_block(lg)
    write_page(base + "schedule/", page(base + "schedule/", f"{name} 日程・結果 | {SITE_NAME}", body,
                                        sport=sport, desc=f"{name}（{meta['season_year']}年度）の全試合の日程と結果。",
                                        subnav=league_subnav(lg, "../"),
                                        crumbs=crumbs + [(f"{base}index.html", name)],
                                        sources=source_list(lg)[:1]))

    # --- 順位表
    body = f'<h1>{escape(name)} 順位表</h1>'
    if lg["standings"]:
        body += standings_table(lg, reg, Rs.replace("../", "../../")) + standings_notes(lg)
    else:
        body += ('<p>この大会は、公式サイトで順位表の形では公開されていないため、順位表は掲載していません。'
                 '日程・結果のページをご覧ください。</p>')
    body += source_block(lg)
    write_page(base + "standings/", page(base + "standings/", f"{name} 順位表 | {SITE_NAME}", body, sport=sport,
                                         desc=f"{name}（{meta['season_year']}年度）の順位表。公式の表をそのまま掲載。",
                                         subnav=league_subnav(lg, "../"),
                                         crumbs=crumbs + [(f"{base}index.html", name)],
                                         sources=source_list(lg)[:1]))

    # --- 大学一覧
    items = "".join(f'<li>{team_link(reg, "../../", g, t)}</li>' for t in lg["teams"])
    body = (f'<h1>{escape(name)} 出場校</h1><p class="lead">{len(lg["teams"])}校。大学名から戦績のページに進めます。</p>'
            f'<ul class="team-list">{items}</ul>' + source_block(lg))
    write_page(base + "teams/", page(base + "teams/", f"{name} 出場校一覧 | {SITE_NAME}", body, sport=sport,
                                     desc=f"{name}（{meta['season_year']}年度）に出場している{len(lg['teams'])}校の一覧。",
                                     subnav=league_subnav(lg, "../"),
                                     crumbs=crumbs + [(f"{base}index.html", name)],
                                     sources=source_list(lg)[:1]))

    # --- 試合ページ
    for m in lg["matches"]:
        mp = f"{base}matches/{m['id']}/"
        head = f'{m["home"]} vs {m["away"]}'
        if m["status"] == "played":
            hs, as_ = m["home_score"], m["away_score"]
            winner = m["home"] if hs > as_ else m["away"]
            title = f'{name} {head} 結果 {hs}-{as_}'
            summary = (f'{date_jp(m["date"])}、{m["venue"] or "会場の記載なし"}で行われた{name}の'
                       f'{m["home"]}対{m["away"]}は、{winner}が{max(hs, as_)}-{min(hs, as_)}で勝ちました。')
        else:
            title = f'{name} {head} 試合情報'
            summary = f'{date_jp(m["date"])}の{name} {m["home"]}対{m["away"]}の試合情報です。'
        body = f'<h1>{escape(head)}</h1><p class="lead">{escape(name)} ／ {escape(date_jp(m["date"]))}</p>'
        body += f'<section class="report"><p>{escape(summary)}</p></section>'
        score_row = (f'<tr><td>{escape(m["home"])}</td>'
                     + "".join(f'<td>{q[0]}</td>' for q in m["quarters"])
                     + f'<td class="score">{m["home_score"] if m["status"] == "played" else "—"}</td></tr>'
                     f'<tr><td>{escape(m["away"])}</td>'
                     + "".join(f'<td>{q[1]}</td>' for q in m["quarters"])
                     + f'<td class="score">{m["away_score"] if m["status"] == "played" else "—"}</td></tr>')
        if m["quarters"]:
            labels = ["1Q", "2Q", "3Q", "4Q", "OT", "OT2"][:len(m["quarters"])]
            body += ('<section><h2>スコア</h2><div class="tbl"><table><thead><tr><th>大学</th>'
                     + "".join(f"<th>{l}</th>" for l in labels) + '<th>合計</th></tr></thead><tbody>'
                     + score_row + '</tbody></table></div></section>')
        body += ('<section><h2>試合情報</h2><div class="tbl"><table class="detail"><tbody>'
                 f'<tr><th>日付</th><td>{escape(date_jp(m["date"]))}</td></tr>'
                 f'<tr><th>開始時間</th><td>{escape(m["time"] or "公式に記載なし")}</td></tr>'
                 f'<tr><th>会場</th><td>{escape(m["venue"] or "公式に記載なし")}</td></tr>'
                 f'<tr><th>大会</th><td><a href="../../index.html">{escape(name)}</a></td></tr>'
                 f'<tr><th>対戦校</th><td>{team_link(reg, "../../../", g, m["home"])} / '
                 f'{team_link(reg, "../../../", g, m["away"])}</td></tr>'
                 '</tbody></table></div></section>')
        body += source_block(lg)
        write_page(mp, page(mp, f"{title} | {SITE_NAME}", body, sport=sport, desc=summary,
                            subnav=league_subnav(lg, "../../"), og_type="article",
                            extra_head=jsonld_event(sp, lg, m) + "\n",
                            crumbs=crumbs + [(f"{base}index.html", name),
                                             (f"{base}schedule/index.html", "日程・結果")],
                            sources=source_list(lg)[:1]))


def build_teams(sport, leagues, reg):
    sp = SPORTS[sport]
    by_code = {lg["code"]: lg for lg in leagues}
    crumbs_base = [("index.html", "トップ"), (f"{sport}/index.html", f"大学{sp['name']}")]
    count = 0
    for key, e in reg.items():
        g, name = key
        home = by_code[e["home"]]
        path = f"{sport}/{e['home']}/teams/{e['slug']}/"
        # 各大会での成績と全試合
        ent_rows, all_matches = "", []
        for lg in sorted(e["leagues"], key=lambda l: l["meta"]["order"]):
            st = next((x for x in lg["standings"] if x["team"] == name), None)
            lk = f'<a href="../../../{lg["code"]}/index.html">{escape(lg["meta"]["name"])}</a>'
            if st:
                ent_rows += (f'<tr><td>{lk}</td><td>{st["rank"]}位</td><td>{st["wins"]}勝{st["losses"]}敗</td>'
                             f'<td>{st["win_rate"] or "—"}</td></tr>')
            else:
                ent_rows += f'<tr><td>{lk}</td><td>—</td><td colspan="2">順位表の掲載なし</td></tr>'
            for m in lg["matches"]:
                if name in (m["home"], m["away"]):
                    all_matches.append((lg, m))
        all_matches.sort(key=lambda x: match_sort_key(x[1]))
        w = sum(1 for _, m in all_matches if result_for(m, name) == "○")
        l = sum(1 for _, m in all_matches if result_for(m, name) == "●")
        label = team_label(sp, g, name)
        body = f'<h1>{escape(label)} 2026年度の戦績</h1>'
        body += (f'<p class="lead">{escape(name)}の{g}{escape(sp["team_suffix"])}が出場している大会の成績と全試合の結果です。'
                 f'2026年度は{len(all_matches)}試合を掲載（{w}勝{l}敗）。</p>')
        body += ('<section><h2>出場大会と順位</h2><div class="tbl"><table><thead><tr><th>大会</th><th>順位</th>'
                 '<th>勝敗</th><th>勝率</th></tr></thead><tbody>' + ent_rows + '</tbody></table></div></section>')
        rows = ""
        for lg, m in all_matches:
            opp = m["away"] if m["home"] == name else m["home"]
            mk = result_for(m, name)
            own, other = ((m["home_score"], m["away_score"]) if m["home"] == name
                          else (m["away_score"], m["home_score"]))
            sc = (f'{own} - {other}' if m["status"] == "played" else "—")
            rows += ("<tr>" f'<td>{escape(date_jp(m["date"], False))}</td>'
                     f'<td><a href="../../../{lg["code"]}/index.html">{escape(lg["meta"]["label"])}</a></td>'
                     f'<td>{mark_html(mk) if mk else "—"}</td>'
                     f'<td>{team_link(reg, "../../../", g, opp)}</td>'
                     f'<td class="score"><a href="../../../{lg["code"]}/matches/{m["id"]}/index.html">{sc}</a></td></tr>')
        body += (f'<section><h2>全試合の結果</h2><p class="note">スコアは{escape(name)}の得点を先に表記しています。'
                 '試合の詳細はスコアのリンク先で確認できます。</p><div class="tbl"><table><thead><tr><th>日付</th><th>大会</th>'
                 '<th>勝敗</th><th>対戦校</th><th>スコア</th></tr></thead><tbody>'
                 + rows + '</tbody></table></div></section>')
        body += source_block(home)
        body += shukatsu_band(sport)  # 大学ページの末尾にだけ置く
        write_page(path, page(path, f"{label} 2026年度の戦績・試合結果 | {SITE_NAME}", body, sport=sport,
                              desc=f"{label}の2026年度の戦績。出場大会の順位と全{len(all_matches)}試合の結果を毎日更新。",
                              subnav=league_subnav(home, "../../"),
                              crumbs=crumbs_base + [(f"{sport}/{e['home']}/index.html", home["meta"]["name"])],
                              sources=source_list(home)[:1]))
        count += 1
    return count


# ---------------------------------------------------------------- assets / sitemap

FAVICON = """<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 64 64">
<rect width="64" height="64" rx="14" fill="#071a33"/>
<rect x="10" y="40" width="44" height="8" rx="4" fill="#f28c28"/>
<text x="32" y="36" font-family="Arial, sans-serif" font-size="24" font-weight="bold"
 fill="#ffffff" text-anchor="middle">TS</text>
</svg>
"""

STYLE = """
:root {
  --navy:#071a33; --navy-2:#1d3a63; --accent:#2aa5cf; --accent-dark:#1f7d9e;
  --accent-soft:#e4f4fa; --ink:#0f1f33; --sub:#5b6b7b; --line:#dfe5ec;
  --bg:#f8f8f6; --surface:#fff; --win:#15803d; --loss:#b91c1c;
}
* { box-sizing:border-box; }
body { margin:0; font-family:"Hiragino Kaku Gothic ProN","Yu Gothic",Meiryo,sans-serif;
  color:var(--ink); background:var(--bg); line-height:1.7; }
a { color:var(--navy-2); }
a:hover { color:var(--accent-dark); }
.site-header { background:var(--surface); border-bottom:1px solid var(--line); }
.header-inner { max-width:960px; margin:0 auto; padding:.7rem 1rem .5rem;
  display:flex; flex-wrap:wrap; align-items:center; gap:.3rem 1.5rem; }
.brand { display:flex; align-items:baseline; gap:.5rem; font-weight:800; color:var(--navy);
  text-decoration:none; font-size:1.25rem; letter-spacing:.02em; }
.brand-tick { width:.55em; height:.55em; background:var(--accent); border-radius:2px; align-self:center; }
.global-nav { display:flex; gap:.2rem; overflow-x:auto; margin-left:auto; }
.global-nav a { color:var(--navy); text-decoration:none; font-size:.85rem; font-weight:600;
  padding:.35em .7em; border-radius:6px; white-space:nowrap; border-bottom:2px solid transparent; }
.global-nav a:hover { border-bottom-color:var(--accent); }
.league-nav { background:var(--navy); }
.league-nav-inner { max-width:960px; margin:0 auto; padding:.3rem 1rem; display:flex;
  gap:.15rem; align-items:center; overflow-x:auto; }
.league-nav .league-name { color:#fff; font-weight:700; font-size:.85rem; margin-right:.6rem; white-space:nowrap; }
.league-nav a { color:#d7e0ea; text-decoration:none; font-size:.8rem; padding:.3em .6em;
  border-radius:6px; white-space:nowrap; }
.league-nav a:hover { background:var(--accent); color:var(--navy); }
.hero { max-width:960px; margin:0 auto; padding:1.8rem 0 1rem; }
.hero-kicker { color:var(--accent-dark); font-weight:700; font-size:.85rem; letter-spacing:.2em;
  text-transform:uppercase; margin:0 0 .4rem; }
.hero h1 { font-size:1.5rem; line-height:1.45; margin:0 0 .6rem; color:var(--navy); font-weight:900; }
.hero-sub { color:var(--sub); font-size:.85rem; margin:0; }
main { max-width:960px; margin:0 auto; padding:0 1rem 3rem; }
h1 { font-size:1.35rem; line-height:1.45; }
h2 { font-size:1.08rem; border-left:4px solid var(--accent); padding-left:.55em; margin-top:2.4em; color:var(--navy); }
h3 { font-size:.95rem; margin-top:1.6em; }
.tbl { overflow-x:auto; background:var(--surface); border:1px solid var(--line); border-radius:12px;
  box-shadow:0 1px 3px rgba(7,26,51,.06); }
table { width:100%; border-collapse:collapse; font-size:.85rem; }
th, td { border-bottom:1px solid var(--line); padding:.5em .7em; text-align:left; white-space:nowrap; }
tbody tr:last-child td { border-bottom:none; }
thead th { background:var(--navy); color:#fff; font-weight:600; font-size:.78rem; }
tbody tr:nth-child(even) { background:var(--bg); }
tbody tr:hover { background:var(--accent-soft); }
td.score { font-weight:700; color:var(--navy); }
td.venue { color:var(--sub); font-size:.78rem; max-width:16em; overflow:hidden; text-overflow:ellipsis; }
td.rank { font-weight:700; text-align:center; }
table.detail th { background:#eef2f6; color:var(--ink); width:9em; white-space:normal; }
table.detail td { white-space:normal; }
.cat { background:var(--accent-soft); color:var(--navy-2); font-size:.72rem; font-weight:700;
  padding:.15em .5em; border-radius:999px; }
.mk { font-weight:700; }
.mk-w { color:var(--win); }
.mk-l { color:var(--loss); }
.breadcrumb { font-size:.8rem; color:var(--sub); margin-top:1rem; }
.breadcrumb a { color:var(--sub); }
.lead { color:var(--sub); }
.note { color:var(--sub); font-size:.8rem; }
.more { margin:.9rem 0 0; }
.cta { display:inline-block; background:var(--accent); color:var(--navy); font-weight:700;
  font-size:.85rem; text-decoration:none; padding:.5em 1.1em; border-radius:8px; }
.cta:hover { background:var(--accent-dark); color:#fff; }
.report { background:var(--surface); border:1px solid var(--line); border-left:4px solid var(--accent);
  border-radius:12px; padding:1rem 1.2rem; box-shadow:0 1px 3px rgba(7,26,51,.06); }
.digest { display:grid; grid-template-columns:repeat(auto-fill, minmax(220px, 1fr)); gap:1rem; }
.digest-card { background:var(--surface); border:1px solid var(--line); border-radius:12px;
  padding:.9rem 1rem 1rem; box-shadow:0 1px 3px rgba(7,26,51,.06); }
.digest-card h3 { margin:.1em 0 .6em; }
.digest-card h3 a { text-decoration:none; color:var(--navy); }
.digest-card h3 a:hover { color:var(--accent-dark); }
.cat-line { font-size:.8rem; margin:.4rem 0; }
.team-list { list-style:none; margin:0; padding:0; columns:2; font-size:.9rem; }
.team-list li { margin:.25em 0; break-inside:avoid; }
.pr-badge { display:inline-block; background:#fef3c7; color:#92400e; font-size:.65rem; font-weight:700;
  padding:.15em .45em; border-radius:4px; margin-right:.5em; vertical-align:middle; letter-spacing:.02em; }
.cta-band { background:var(--accent-soft); border:1px solid var(--line); border-left:4px solid var(--accent);
  border-radius:12px; padding:1rem 1.2rem; margin-top:2.4rem; }
.cta-band .cta-band-head { font-weight:700; margin:0 0 .5em; color:var(--ink); }
details.events { margin-top:.8rem; }
details.events summary { cursor:pointer; color:var(--navy-2); font-size:.85rem; font-weight:600; margin-bottom:.5rem; }
td.wrap { white-space:normal; }
.site-footer { background:var(--navy); color:#9fb2c8; font-size:.75rem; margin-top:3rem; }
.footer-inner { max-width:960px; margin:0 auto; padding:1.4rem 1rem 2rem; }
.footer-brand { color:#fff; font-weight:800; font-size:.95rem; margin:0 0 .3rem; }
.footer-nav { display:flex; gap:1rem; margin:.2rem 0 .8rem; flex-wrap:wrap; }
.footer-nav a, .site-footer a { color:#c3d1e0; text-decoration:none; }
.site-footer p a { text-decoration:underline; }
"""


def write_assets_and_sitemap():
    (SITE / "assets").mkdir(parents=True, exist_ok=True)
    (SITE / "assets" / "favicon.svg").write_text(FAVICON, encoding="utf-8")
    if (ASSETS / "ogp.png").exists():
        shutil.copy(ASSETS / "ogp.png", SITE / "assets" / "ogp.png")
    (SITE / "style.css").write_text(STYLE, encoding="utf-8")
    today = date.today().isoformat()
    urls = "".join(f"<url><loc>{SITE_BASE}{p}</loc><lastmod>{today}</lastmod></url>" for p in _sitemap)
    (SITE / "sitemap.xml").write_text(
        '<?xml version="1.0" encoding="UTF-8"?>'
        '<urlset xmlns="http://www.sitemaps.org/schemas/sitemap/0.9">' + urls + "</urlset>",
        encoding="utf-8")
    (SITE / "robots.txt").write_text(
        f"User-agent: *\nAllow: /\n\nSitemap: {SITE_BASE}sitemap.xml\n", encoding="utf-8")


def main():
    if SITE.exists():
        shutil.rmtree(SITE)
    SITE.mkdir()
    _sitemap.clear()
    stats = {}
    import generate_meet
    generate_meet.bind(sys.modules[__name__])
    for sport in SPORTS:
        if SPORTS[sport].get("form") == "meet":
            st = generate_meet.build_all(sport)
            if st:
                stats[sport] = st
                print(f"{sport}: {st['leagues']}大会 / {st['teams']}校 / 大学ページ{st['team_pages']}")
            continue
        leagues = load_sport(sport)
        if not leagues:
            continue
        reg = build_registry(leagues)
        for lg in leagues:
            build_league(sport, lg, leagues, reg)
        n_teams = build_teams(sport, leagues, reg)
        build_sport(sport, leagues, reg)
        stats[sport] = {"leagues": len(leagues), "teams": len(reg),
                        "matches": sum(len(lg["matches"]) for lg in leagues)}
        print(f"{sport}: {len(leagues)}大会 / {len(reg)}チーム(性別別) / "
              f"{stats[sport]['matches']}試合 / 大学ページ{n_teams}")
    build_root(stats)
    write_assets_and_sitemap()
    print(f"OK: {len(_sitemap)} pages in {SITE}")


if __name__ == "__main__":
    main()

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
import re
import shutil
import sys
from datetime import date
from html import escape
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from config import (GA_MEASUREMENT_ID, SHOW_CLUBS, SHOW_HIGHSCHOOL, SHOW_INDIVIDUAL, SHUKATSU_BANNER_ALT, SHUKATSU_BANNER_POSITION, SHUKATSU_BANNER_URL_TMPL,  # noqa: E402
                    SHUKATSU_EVENT, SITE_BASE, SITE_NAME, SPORTS, today_jst)
from icons import icon  # noqa: E402
from mania_names import is_joint  # noqa: E402
from search_names import league_name  # noqa: E402
from team_slugs import slug_for  # noqa: E402

# 競技のアイコン(Lucide)
SPORT_ICONS = {"basketball": "basketball", "track": "timer", "volleyball": "volleyball", "handball": "hand",
               "badminton": "shuttlecock", "tennis": "tennis-ball", "tabletennis": "table-tennis",
               "swimming": "waves", "golf": "land-plot", "lacrosse": "target", "baseball": "circle-dot-dashed",
               "soccer": "goal", "rugby": "shield", "rowing": "ship", "yacht": "sailboat", "amefoot": "flag"}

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
            if lg["meta"].get("mania_url") and is_joint(t):
                continue  # 合同チームは大学ごとのページを作らない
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


def gender_word(sp, gender):
    """部の名称に付ける男子・女子。野球のように付けると不自然な競技は空にする。"""
    return gender if sp.get("gender_in_label", True) else ""


def team_label(sp, gender, name):
    return f"{name} {gender_word(sp, gender)}{sp['team_suffix']}"


def result_for(m, team):
    if m["status"] != "played":
        return None
    gf = m["home_score"] if m["home"] == team else m["away_score"]
    ga = m["away_score"] if m["home"] == team else m["home_score"]
    if gf == ga and m.get("pk"):  # PK戦の結果で勝敗を付ける
        gf, ga = m["pk"] if m["home"] == team else m["pk"][::-1]
    return "○" if gf > ga else ("△" if gf == ga else "●")


def mark_html(mk):
    cls = {"○": "w", "●": "l", "△": "d"}[mk]
    title = ' title="引き分け"' if mk == "△" else ""
    return f'<span class="mk mk-{cls}"{title}>{mk}</span>'


def is_draw(m):
    return m["status"] == "played" and m["home_score"] == m["away_score"] and not m.get("pk")


STATUS_LABELS = {"cancelled": "中止", "unscored": "結果の記載なし"}


def pk_text(m):
    return f'（PK {m["pk"][0]}-{m["pk"][1]}）' if m.get("pk") else ""


def match_href(lg, m, rel_league):
    """スコアのリンク先。マニアに記録がある大会はマニアの試合ページ（なければ None）、ほかはサイト内の試合ページ。"""
    if lg["meta"].get("mania_url"):
        return m.get("mania_url")
    return f'{rel_league}matches/{m["id"]}/index.html'


def score_html(lg, m, rel_league, text):
    h = match_href(lg, m, rel_league)
    return f'<a href="{escape(h)}">{text}</a>' if h else text


def match_sort_key(m):
    """古い順。日付のない試合は最後に並べる。"""
    return (m["date"] is None, m["date"] or "", m["time"] or "")


def match_recent_key(m):
    """新しい順（reverse=True で使う）。日付のない試合は最後に並ぶ。"""
    return (m["date"] is not None, m["date"] or "", m["time"] or "")


def year_in_name(meta):
    """大会名に年度がすでに入っているか（例: 関西男子リーグ 2026年度秋季 1部）。"""
    return f'{meta["season_year"]}年度' in meta["name"]


def period_text(meta):
    """例: 2026年度 / 2026年度秋季"""
    return f'{meta["season_year"]}年度' + (meta.get("season") or "")


def name_with_year(meta):
    """説明文用。名前に年度があればそのまま、なければ「名前（2026年度）」。"""
    return meta["name"] if year_in_name(meta) else f'{meta["name"]}（{meta["season_year"]}年度）'


def years_text(years):
    return "・".join(f"{y}年度" for y in sorted(years))


UNDATED_NOTE = "連盟の資料に日付の記載がない試合は、日付を載せていません。"
DRAW_NOTE = "△は引き分けです。"


def draw_note(matches):
    return f'<p class="note">{DRAW_NOTE}</p>' if any(is_draw(m) for m in matches) else ""


def undated_note(matches):
    return f'<p class="note">{UNDATED_NOTE}</p>' if any(m["date"] is None for m in matches) else ""


def rank_text(x, suffix=""):
    if x.get("rank") is None:
        return "—"
    return f'{x["rank"]}{suffix}' + ("※" if x.get("rank_inferred") else "")


# ---------------------------------------------------------------- page shell

# 全ページ共通のメニュー: (URLの先頭, 表示名)
MENU = [("results", "試合結果"), ("sports", "競技"), ("universities", "大学"),
        ("articles", "読みもの"), ("records", "記録"), ("my-team", "マイチーム")]


def menu_html(path, rel):
    """現在地には aria-current を付ける。競技のページは「競技」、大学選びは「大学」に含める。"""
    top = path.split("/")[0]
    section = "results" if top == "week" else "sports" if top in SPORTS else ("universities" if top in ("find", "versus", "teikisen") else top)
    out = ""
    for key, label in MENU:
        cur = ""
        if key == section:
            cur = f' aria-current="{"page" if path == key + "/" else "true"}"'
        out += f'<a href="{rel}{key}/index.html"{cur}>{label}</a>'
    return out


def footer_links_html(rel):
    """フッターの競技一覧と入口。競技はデータのあるものを載せる。"""
    sports = "".join(f'<a href="{rel}{k}/index.html">{escape(v["name"])}</a>' for k, v in SPORTS.items()
                     if any((DATA / k).glob("*/*/meta.json")))
    entries = (f'<a href="{rel}index.html">トップ</a><a href="{rel}find/index.html">大学を探す</a>'
               + (f'<a href="{rel}highschool/index.html">高校スポーツ</a>' if SHOW_HIGHSCHOOL else "")
               + (f'<a href="{rel}clubs/index.html">部の紹介</a>' if SHOW_CLUBS else "")
               + f'<a href="{rel}contact/index.html">お問い合わせ</a>')
    return (f'<nav class="footer-nav" aria-label="競技">{sports}</nav>'
            f'<nav class="footer-nav" aria-label="入口">{entries}</nav>')

def style_override(sp):
    if not sp:
        return ""
    return (f"<style>:root{{--accent:{sp['accent']};--accent-dark:{sp['accent_dark']};"
            f"--accent-soft:{sp['accent_soft']};}}</style>\n")


def sport_color_css():
    """競技が混ざるページ用。data-c を付けた要素の中は、その競技の色になる。"""
    return "".join(f'[data-c="{k}"]{{--accent:{v["accent"]};--accent-dark:{v["accent_dark"]};'
                   f'--accent-soft:{v["accent_soft"]};}}\n' for k, v in SPORTS.items())


def sport_tag(key):
    """競技名の札。色に頼らず見分けられるよう、アイコンと名前を必ず添える。"""
    return (f'<span class="sport-tag" data-c="{key}">{icon(SPORT_ICONS.get(key, "trophy"))}'
            f'{escape(SPORTS[key]["name"])}</span>')


CTA_VIEW_SCRIPT = """<script>
(function () {
  document.addEventListener('click', function (event) {
    var link = event.target.closest && event.target.closest('a[data-cta][data-position]');
    if (link && window.gtag) { window.gtag('event', 'cta_click', {cta: link.dataset.cta, position: link.dataset.position}); }
  });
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
         og_type="website", crumbs=None, sources=None, footer_text=None, canonical=None, footer_contact=""):
    """path は 'basketball/kanto-m-1/schedule/' のようにスラッシュ終わり。ルートは ''。"""
    depth = len([p for p in path.split("/") if p])
    rel = "../" * depth
    sp = SPORTS.get(sport) if sport else None
    if not canonical:  # 正規URLがほかにあるページはサイトマップに載せない
        _sitemap.append(path)
    url = canonical or SITE_BASE + path
    desc = desc or f"{SITE_NAME}。大学・高校スポーツの試合結果・日程・順位表を掲載。"
    ga = ""
    if GA_MEASUREMENT_ID:
        ga = (f'<script async src="https://www.googletagmanager.com/gtag/js?id={GA_MEASUREMENT_ID}"></script>'
              "<script>window.dataLayer=window.dataLayer||[];function gtag(){dataLayer.push(arguments);}"
              f"gtag('js',new Date());gtag('config','{GA_MEASUREMENT_ID}');</script>")
    og_image = ""
    if (ASSETS / "ogp.png").exists():
        og_image = (f'<meta property="og:image" content="{SITE_BASE}assets/ogp.png">\n'
                    '<meta name="twitter:card" content="summary_large_image">\n')
    nav = menu_html(path, rel)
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
<a class="skip-link" href="#main-content">本文へ移動</a>
<header class="site-header">
  <div class="header-inner">
    <a class="brand" href="{rel}index.html">{icon("trophy")}{escape(SITE_NAME)}</a>
    <nav class="global-nav" aria-label="メニュー">{nav}</nav>
  </div>
</header>
{subnav}
<main id="main-content" tabindex="-1">
{crumb_html}
{body}
</main>
<footer class="site-footer">
  <div class="footer-inner">
    <p class="footer-brand">{escape(SITE_NAME)}</p>
    <nav class="footer-nav" aria-label="メニュー">{nav}</nav>
    {footer_links_html(rel)}
    {src_html}
    <p>{escape(footer_text) if footer_text else "試合結果・順位表は各連盟の公式サイトの公開情報をもとに毎日更新しています。掲載内容の確定情報は、各連盟の公式サイトでご確認ください。"}</p>{footer_contact}
  </div>
</footer>
{CTA_VIEW_SCRIPT}
<script src="{rel}assets/nav.js" defer></script>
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
    if lg["meta"].get("no_standings"):
        items.pop(2)
    links = "".join(f'<a href="{L}{h}">{l}</a>' for h, l in items)
    return ('<div class="league-nav"><div class="league-nav-inner">'
            f'<span class="league-name">{escape(lg["meta"]["name"])}</span>{links}</div></div>')


def source_list(lg):
    from urllib.parse import unquote
    m = lg["meta"]
    out = [(m["federation"] + " 公式サイト", m["federation_url"])]
    for u in m["source_urls"]:
        path = unquote(u.split("?")[0])
        if "ranking" in u:
            lab = "順位表ページ"
        elif path.lower().endswith(".pdf"):
            lab = "順位表（PDF）" if "順位" in path else "公式の資料（PDF）"
        else:
            lab = "日程・結果ページ"
        out.append((lab, u))
    return out


def numbered(srcs):
    """同じ名前のリンクが並ぶときは番号を付けて区別する。"""
    names = [l for l, _ in srcs]
    seen, res = {}, []
    for l, u in srcs:
        if names.count(l) > 1:
            seen[l] = seen.get(l, 0) + 1
            l = f"{l}（{seen[l]}）"
        res.append((l, u))
    return res


def source_block(lg, period=None, heading="データの出所", also=()):
    m = lg["meta"]
    period = period or period_text(m)
    srcs, seen = [], set()
    for x in (lg, *also):
        for l, u in source_list(x):
            if u not in seen:
                seen.add(u)
                srcs.append((l, u))
    links = "".join(
        f'<li><a href="{escape(u)}" rel="noopener" target="_blank">{escape(l)}</a></li>'
        for l, u in numbered(srcs))
    what = "試合の日付・会場・対戦校・スコアと順位表"
    if m.get("standings_computed") or m.get("no_standings"):
        what = "試合の日付・会場・対戦校・スコア"
    return (f'<section><h2>{escape(heading)}</h2>'
            f'<p>{what}は、{escape(m["federation"])}の公式サイトに'
            f'掲載されている{escape(period)}の情報をもとにしています（情報更新日: {escape(m["fetched_at"][:10])}）。</p>'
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


def match_table(lg, reg, ms, rel_sport, rel_league):
    """試合の表。日付・会場の列は、表に出す試合のどれかに値があるときだけ出す。"""
    g = lg["meta"]["gender"]
    has_date = any(m["date"] for m in ms)
    has_venue = any(m["venue"] for m in ms)
    has_round = any(m.get("round") for m in ms)
    rows = ""
    for m in ms:
        score = (f'{m["home_score"]} - {m["away_score"]}' if m["status"] == "played"
                 else escape(m.get("note") or STATUS_LABELS.get(m["status"], "未実施")))
        if lg["meta"].get("mania_url") and m["status"] != "played":
            # 備考は中止・延期の知らせのときだけ出す。予定日を過ぎた試合は「未実施」と断定しない
            note = m.get("note") or ""
            past = m["date"] and m["date"] < today_jst().isoformat()
            score = (escape(note) if ("中止" in note or "延期" in note)
                     else STATUS_LABELS.get(m["status"], "記載なし" if past else "未実施"))
        score += pk_text(m)
        if is_draw(m):
            score += " " + mark_html("△")
        time_s = f' {m["time"]}' if m["time"] else ""
        date_s = escape(date_jp(m["date"], False)) if m["date"] else "—"
        rows += ("<tr>"
                 + (f'<td>{date_s}{time_s}</td>' if has_date else "")
                 + (f'<td>{escape(m.get("round") or "")}</td>' if has_round else "")
                 + f'<td>{team_link(reg, rel_sport, g, m["home"])}</td>'
                 f'<td class="score">{score_html(lg, m, rel_league, score)}</td>'
                 f'<td>{team_link(reg, rel_sport, g, m["away"])}</td>'
                 + (f'<td class="venue">{escape(m["venue"] or "会場の記載なし")}</td>' if has_venue else "")
                 + '</tr>')
    return ('<div class="tbl"><table><thead><tr>' + ("<th>日時</th>" if has_date else "")
            + ("<th>区分</th>" if has_round else "")
            + '<th>対戦校</th><th>スコア</th><th>対戦校</th>' + ("<th>会場</th>" if has_venue else "")
            + '</tr></thead><tbody>' + rows + '</tbody></table></div>')


def standings_table(lg, reg, rel_sport):
    """列は standings.json の項目の有無で決める。全行が空の列は出さない。"""
    s = lg["standings"]
    g = lg["meta"]["gender"]

    def has(key):
        return any(x.get(key) is not None for x in s)

    def val(key):
        return lambda x: ("—" if x.get(key) is None else x[key])

    cols = [("順位", lambda x: rank_text(x), ' class="rank"'),
            ("大学", lambda x: team_link(reg, rel_sport, g, x["team"]), ""),
            ("試合", val("games"), ""), ("勝", val("wins"), "")]
    if has("draws"):
        cols.append(("分", val("draws"), ""))
    cols.append(("負", val("losses"), ""))
    if any(x.get("win_rate") for x in s):
        cols.append(("勝率", lambda x: x["win_rate"] if x.get("win_rate") else "—", ""))
    if has("set_ratio"):
        cols.append(("セット率", lambda x: "—" if x.get("set_ratio") is None else f'{x["set_ratio"]:.3f}', ""))
    if has("points"):
        cols.append(("勝ち点", val("points"), ""))
    if has("goals_for"):
        cols.append(("得点", val("goals_for"), ""))
    if has("goals_against"):
        cols.append(("失点", val("goals_against"), ""))
    if has("goal_diff"):
        cols.append(("得失点差", val("goal_diff"), ""))
    head = "".join(f"<th>{h}</th>" for h, _, _ in cols)
    rows = ""
    for x in s:
        rows += "<tr>" + "".join(f"<td{attr}>{fn(x)}</td>" for _, fn, attr in cols) + "</tr>"
    return f'<div class="tbl"><table><thead><tr>{head}</tr></thead><tbody>{rows}</tbody></table></div>'


def standings_notes(lg):
    s, m = lg["standings"], lg["meta"]
    notes = []
    inferred = any(x.get("rank_inferred") for x in s)
    if any(x["win_rate_is_computed"] for x in s):
        t = "公式の順位表では勝率の欄が空欄（または欄がない）のため、勝率は公式の勝敗から編集部が計算した参考値です（勝÷（勝＋負））。"
        if not inferred:
            t += "順位は公式の表のとおりです。"
        notes.append(t)
    if inferred:
        notes.append("※を付けた順位は、公式の最終順位表に載っていないため、勝敗などから編集部が推定した順位です。")
    if m.get("rank_from_order"):
        notes.append("公式の順位表には順位の数字が表示されていないため、公式の表の並び順を順位として表示しています。同じ成績の大学の並びも公式の表に従っています。")
    notes.extend(m.get("page_notes") or [])
    computed = m.get("standings_computed")
    if computed:
        notes.append("順位表は、公式サイトの試合結果から編集部が集計した参考値です。確定した順位は連盟の公式サイトでご確認ください。")
    # 公式の表と試合一覧の集計が一致しない場合の注記
    w, d, l = {}, {}, {}
    for mt in lg["matches"]:
        if mt["status"] != "played":
            continue
        if mt["home_score"] == mt["away_score"]:
            d[mt["home"]] = d.get(mt["home"], 0) + 1
            d[mt["away"]] = d.get(mt["away"], 0) + 1
            continue
        win, lose = ((mt["home"], mt["away"]) if mt["home_score"] > mt["away_score"]
                     else (mt["away"], mt["home"]))
        w[win] = w.get(win, 0) + 1
        l[lose] = l.get(lose, 0) + 1
    if not computed and any((x["wins"], x.get("draws") or 0, x["losses"])
           != (w.get(x["team"], 0), d.get(x["team"], 0), l.get(x["team"], 0)) for x in s):
        t = "公式の順位表の勝敗には、このページの日程・結果に含まれない試合（前段階の成績の引き継ぎなど）が含まれている場合があります。順位表は公式の表をそのまま掲載しています。"
        if m.get("mania_url"):
            t = "順位表の勝敗は、このページの日程・結果の集計と一致しない場合があります（前段階の成績の引き継ぎや、引き分けの扱いなど）。順位表は公式の表をそのまま掲載しています。"
        if m.get("parse_warnings"):
            t += "公式の資料の記載から読み取れなかった試合も、日程・結果には載せていません。"
        notes.append(t)
    return "".join(f'<p class="note">{escape(n)}</p>' for n in notes)


def shukatsu_band(sport, rel):
    """就活相談の画像バナー。rel はそのページから site/ 直下への相対パス(例 "../../")。画像は競技ごと。"""
    url = SHUKATSU_BANNER_URL_TMPL.format(sport=sport)
    ev, pos = SHUKATSU_EVENT, SHUKATSU_BANNER_POSITION
    if not (ASSETS / f"shukatsu-banner-{sport}-pc.webp").exists():
        return ('<aside class="cta-band" data-cta="%s" data-position="%s" aria-label="PR 就活相談のご案内">'
                '<p class="cta-band-head"><span class="pr-badge">PR</span>就活の進め方を相談できます</p>'
                '<p>45分・オンライン・無料。部活に入っていない方も相談できます。</p>'
                '<p class="more"><a class="cta" href="%s" rel="noopener sponsored" '
                "onclick=\"window.gtag&&gtag('event','%s',{position:'%s'})\">無料で就活相談する</a></p></aside>"
                % (ev, pos, escape(url), ev, pos))
    img = f"{rel}assets/shukatsu-banner-{sport}"
    return ('<aside class="shukatsu-banner" data-cta="%s" data-position="%s" aria-label="PR 就活相談のご案内">'
            '<a href="%s" rel="noopener sponsored" '
            "onclick=\"window.gtag&&gtag('event','%s',{position:'%s'})\">"
            '<picture><source media="(max-width: 600px)" srcset="%s-sp.webp" width="1080" height="720">'
            '<img src="%s-pc.webp" width="1440" height="360" alt="%s" loading="lazy" decoding="async">'
            '</picture></a></aside>'
            % (ev, pos, escape(url), ev, pos, img, img, escape(SHUKATSU_BANNER_ALT[sport])))


def club_contact(path, rel):
    """部の人への案内。大学の部のページの末尾(出所の下)に置く。押すと、このページを対象にした窓口が開く。"""
    return (f'<p class="club-contact" data-nav="club_contact"><a href="{rel}contact/index.html?page=/{path}">'
            'この部の部員・スタッフの方へ（掲載内容の訂正・活動のご相談）</a></p>')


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

def switch_html(sport, cur, comps, sub, rel):
    """ほかの部・男女・地区への切替。順位表からは順位表へ、日程からは日程へ進む。rel は競技トップへの相対パス。"""
    meta = cur["meta"]

    def link(c, text, on):
        page_sub = "" if (sub == "standings/" and c["meta"].get("no_standings")) else sub
        now = ' aria-current="true"' if on else ""
        return f'<li><a href="{rel}{c["code"]}/{page_sub}index.html"{now}>{escape(text)}</a></li>'

    def plain(c):
        return re.sub(r"（.*?）", "", c["meta"].get("label") or "")

    groups = {}
    for c in comps:
        groups.setdefault(c["meta"]["group"], []).append(c)
    rows = []
    if len(groups) > 1:
        items = ""
        for name, cs in groups.items():
            same = next((c for c in cs if plain(c) == plain(cur)), cs[0])    # 同じ部があればそこへ
            items += link(cur if name == meta["group"] else same, name, name == meta["group"])
        rows.append(("大会の区分", "switch_group", items))
    mine = groups.get(meta["group"], [])
    if len(mine) > 1:
        rows.append((f'{meta["group"]}の大会', "switch_division",
                     "".join(link(c, c["meta"].get("label") or c["meta"]["name"], c["code"] == cur["code"]) for c in mine)))
    if not rows:
        return ""
    return '<div class="switch">' + "".join(
        f'<nav aria-label="{escape(l)}" data-nav="{p}"><ul class="pill-row">{h}</ul></nav>' for l, p, h in rows) + "</div>"


def build_root(data):
    """トップ。data は hub.build_all() の返り値。"""
    from hub import pages
    pages.build_root(data)


def group_bases(sp, leagues):
    """その競技に実際にあるグループ名（年度・季節を除いたもの）を、競技の定義の順に返す。"""
    present = []
    for lg in leagues:
        if lg["meta"]["group"] not in present:
            present.append(lg["meta"]["group"])
    ordered = [g for g in sp["groups"] if g in present] + [g for g in present if g not in sp["groups"]]
    bases = []
    for g in ordered:
        b = re.sub(r"\s*\d{4}年度.*$", "", g)
        if b not in bases:
            bases.append(b)
    return bases


def sport_scope(sp, leagues):
    """競技トップの説明文に使う、掲載範囲の言い方。競技の定義の scope_text があればそれを使う。"""
    return sp.get("scope_text") or "・".join(group_bases(sp, leagues))


def build_sport(sport, leagues, reg):
    sp = SPORTS[sport]
    rel = "../"
    total_matches = sum(len(lg["matches"]) for lg in leagues)
    scope = sport_scope(sp, leagues)
    body = (f'<div class="hero sport-hero"><p class="hero-kicker">{escape(sp["kicker"])}</p>'
            f'<h1>大学{escape(sp["name"])}の試合結果・日程・順位を毎日更新</h1>'
            f'<p class="hero-sub">{escape(sp.get("sport_lead") or scope + "の試合結果と順位表。")}'
            f'全{len(leagues)}大会・{len(reg)}チーム・{total_matches}試合を掲載。</p></div>')
    groups = list(sp["groups"]) + sorted(
        {lg["meta"]["group"] for lg in leagues} - set(sp["groups"]),
        key=lambda g: min(lg["meta"]["order"] for lg in leagues if lg["meta"]["group"] == g))
    for grp in groups:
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
    # 最新の結果は、競技の年度（season_year）の試合から選ぶ。過去年度の試合は並べない。
    cur = [lg for lg in leagues if lg["meta"]["season_year"] == sp["season_year"]]
    recent = sorted(((m, lg) for lg in cur for m in lg["matches"]
                     if m["status"] == "played" and m["date"]),
                    key=lambda x: match_recent_key(x[0]), reverse=True)[:10]
    if recent:
        rows = "".join(
            "<tr>" + f'<td>{escape(date_jp(m["date"], False))}</td>'
            f'<td><a href="{lg["code"]}/index.html">{escape(lg["meta"]["name"])}</a></td>'
            f'<td>{team_link(reg, "", lg["meta"]["gender"], m["home"])}</td>'
            '<td class="score">' + score_html(lg, m, lg["code"] + "/", f'{m["home_score"]} - {m["away_score"]}'
            + pk_text(m) + (" " + mark_html("△") if is_draw(m) else "")) + '</td>'
            f'<td>{team_link(reg, "", lg["meta"]["gender"], m["away"])}</td></tr>'
            for m, lg in recent)
        body += ('<section><h2>最新の結果</h2><div class="tbl"><table><thead><tr><th>日付</th><th>大会</th>'
                 '<th>対戦校</th><th>スコア</th><th>対戦校</th></tr></thead><tbody>' + rows
                 + '</tbody></table></div>' + draw_note([m for m, _ in recent]) + '</section>')
    elif any(m["status"] == "played" for lg in cur for m in lg["matches"]):
        body += (f'<section><h2>最新の結果</h2><p>{sp["season_year"]}年度の試合は、連盟の資料に試合日の記載がないため、'
                 '日付順の一覧は載せていません。結果は、各大会の日程・結果のページに掲載しています。</p></section>')
    fed = {}
    for lg in leagues:
        fed[lg["meta"]["federation"]] = lg["meta"]["federation_url"]
    body += ('<section><h2>データの出所</h2><ul>' + "".join(
        f'<li><a href="{escape(u)}" rel="noopener" target="_blank">{escape(n)}</a></li>'
        for n, u in fed.items()) + '</ul></section>')
    write_page(sport + "/", page(
        sport + "/", f"大学{sp['name']}の試合結果・順位表 | {SITE_NAME}", body, sport=sport,
        desc=f"{scope}の大学{sp['name']}の試合結果・日程・順位表を毎日更新。",
        crumbs=[("index.html", "トップ")],
        sources=[(n, u) for n, u in fed.items()]))


def day_jump(matches):
    """日程ページの上部。いちばん新しい結果の日と、次の予定の日へ進む。"""
    today = today_jst().isoformat()
    days = sorted({m["date"] for m in matches if m["date"]})
    if len(days) < 2:
        return ""
    done = [m["date"] for m in matches if m["date"] and m["status"] == "played"]
    plan = [m["date"] for m in matches if m["date"] and m["status"] == "scheduled" and m["date"] >= today]
    links = ""
    if done:
        links += f'<a href="#d{max(done)}">最新の結果 {escape(date_jp(max(done), False))}</a>'
    if plan:
        links += f'<a href="#d{min(plan)}">次の試合 {escape(date_jp(min(plan), False))}</a>'
    return f'<nav class="day-nav" aria-label="試合日へ移動" data-nav="schedule_jump">{links}</nav>' if links else ""


def day_head(d, prev, nxt):
    """日付の見出し。右の矢印で、試合のある前後の日へ順に移れる。"""
    links = ""
    if prev:
        links += (f'<a href="#d{prev}" aria-label="前の試合日 {escape(date_jp(prev, False))}">'
                  f'{icon("arrow-left")}{int(prev[5:7])}/{int(prev[8:])}</a>')
    if nxt:
        links += (f'<a href="#d{nxt}" aria-label="次の試合日 {escape(date_jp(nxt, False))}">'
                  f'{int(nxt[5:7])}/{int(nxt[8:])}{icon("arrow-right")}</a>')
    nav = f'<nav class="day-nav" aria-label="前後の試合日" data-nav="schedule_day">{links}</nav>' if links else ""
    return f'<div class="day-head" id="d{d}"><h3>{escape(date_jp(d))}</h3>{nav}</div>'


def build_league(sport, lg, leagues, reg):
    sp = SPORTS[sport]
    code, meta = lg["code"], lg["meta"]
    g = meta["gender"]
    base = f"{sport}/{code}/"
    name = meta["name"]
    sname = league_name(sport, name)   # 題名・見出し・説明文用。競技名を入れる
    sname_y = sname if year_in_name(meta) else f'{sname}（{meta["season_year"]}年度）'
    yname = "" if year_in_name(meta) else f' {meta["season_year"]}年度'   # 見出し用（名前に年度があれば足さない）
    ytitle = "" if year_in_name(meta) else f' {meta["season_year"]}'      # title用
    renamed = sname != name
    teams_word = "チーム一覧" if renamed else "出場校"
    title_of = (lambda what: f"{sname} {what}{ytitle}") if renamed else (lambda what: f"{name} {what}")
    teams_title = f'{title_of("チーム一覧")}（{len(lg["teams"])}校）' if renamed else f"{name} 出場校一覧"
    Rs = "../"  # リーグトップから競技トップへ
    sub = league_subnav(lg, "")
    played = sorted((m for m in lg["matches"] if m["status"] == "played"),
                    key=match_recent_key, reverse=True)
    scheduled = sorted((m for m in lg["matches"] if m["status"] != "played"), key=match_sort_key)
    crumbs = [("index.html", "トップ"), (f"{sport}/index.html", f"大学{sp['name']}")]
    mania = meta.get("mania_url")

    def canon(sub_path=""):
        """マニアに同じ表があるページの正規URL。大会単独のページはマニアの大会ページにそろえる。"""
        if not mania:
            return None
        return mania if meta.get("no_subpages") else mania + sub_path

    overdue = []
    if mania:  # 予定日を過ぎて結果の記載がない試合は、これからの試合と分けて表示する
        today = today_jst().isoformat()
        overdue = [m for m in scheduled if m["date"] and m["date"] < today]
        scheduled = [m for m in scheduled if m not in overdue]

    # --- リーグトップ
    past = meta.get("season_year", sp["season_year"]) < sp["season_year"]
    upd = "を掲載しています。" if past else "、毎日更新しています。"
    body = switch_html(sport, lg, leagues, "", "../") + f'<h1>{escape(sname)}{yname}の試合結果・順位</h1>'
    if year_in_name(meta):
        body += (f'<p class="lead">{escape(meta["federation"])}が公表している{escape(name)}の結果です。'
                 f'{len(lg["teams"])}校・全{len(lg["matches"])}試合{upd}</p>')
    else:
        body += (f'<p class="lead">{escape(meta["federation"])}が公表している{meta["season_year"]}年度の'
                 f'{escape(meta["label"])}の結果です。{len(lg["teams"])}校・全{len(lg["matches"])}試合{upd}</p>')
    if lg["standings"]:
        body += ('<section><h2>順位表</h2>' + standings_table(lg, reg, Rs) + standings_notes(lg)
                 + '<p class="more"><a class="cta" href="standings/index.html">順位表のページへ ' + icon('arrow-right') + '</a></p></section>')
    elif meta.get("no_standings"):
        pass
    elif mania:
        body += '<section><h2>順位表</h2><p>この大会の順位表は掲載していません。日程・結果をご覧ください。</p></section>'
    else:
        body += ('<section><h2>順位表</h2><p>この大会は、公式サイトで順位表の形では公開されていません'
                 '（組み合わせ表がPDFで公開されています）。日程・結果をご覧ください。</p></section>')
    if played:
        shown = played[:8]
        head_t = "最新の試合結果" if any(m["date"] for m in shown) else "試合結果"
        body += (f'<section><h2>{head_t}</h2>'
                 + match_table(lg, reg, shown, Rs, "")
                 + draw_note(shown) + undated_note(shown)
                 + '<p class="more"><a class="cta" href="schedule/index.html">全試合の日程・結果 ' + icon('arrow-right') + '</a></p></section>')
    if overdue:
        body += ('<section><h2>結果の掲載がない試合</h2><p class="note">予定日を過ぎていて、結果の記載がない試合です。</p>'
                 + match_table(lg, reg, overdue, Rs, "") + '</section>')
    if scheduled:
        body += ('<section><h2>これからの試合</h2>'
                 + match_table(lg, reg, scheduled[:8], Rs, "") + '</section>')
    elif not overdue:
        body += '<section><h2>これからの試合</h2><p>この大会は全試合が終了しており、今後の予定はありません。</p></section>'
    if mania:
        body += (f'<p class="more">試合ごとの詳しい記録は<a href="{escape(mania)}" rel="noopener" target="_blank">'
                 f'{escape(meta["mania_name"])}</a>へ。</p>')
    body += source_block(lg)
    write_page(base, page(base, f"{sname}{ytitle} 結果・順位表 | {SITE_NAME}", body, sport=sport,
                          desc=f"{sname_y}の試合結果・日程・順位表を毎日更新。出典: {meta['federation']}。",
                          subnav=sub, crumbs=crumbs, sources=source_list(lg)[:1], canonical=canon()))

    # --- 日程・結果
    dated = {}
    for m in sorted(lg["matches"], key=match_sort_key):
        if m["date"]:
            dated.setdefault(m["date"], []).append(m)
    undated = [m for m in sorted(lg["matches"], key=match_sort_key) if not m["date"]]
    guide = "" if mania else "スコアから各試合のページに進めます。"
    body = switch_html(sport, lg, leagues, "schedule/", "../../")
    body += f'<h1>{escape(sname)} 日程・結果</h1><p class="lead">全{len(lg["matches"])}試合。{guide}</p>'
    body += day_jump(lg["matches"])
    body += draw_note(lg["matches"]) + undated_note(lg["matches"])
    days = list(dated)
    for i, (d, ms) in enumerate(dated.items()):
        body += (day_head(d, days[i - 1] if i else None, days[i + 1] if i + 1 < len(days) else None)
                 + match_table(lg, reg, ms, "../../", "../"))
    if undated:
        if dated:
            body += '<h3>日付の記載がない試合</h3>'
        body += match_table(lg, reg, undated, "../../", "../")
    body += source_block(lg)
    write_page(base + "schedule/", page(base + "schedule/", f"{title_of('日程・結果')} | {SITE_NAME}", body,
                                        sport=sport, desc=f"{sname_y}の全試合の日程と結果。",
                                        subnav=league_subnav(lg, "../"),
                                        crumbs=crumbs + [(f"{base}index.html", name)],
                                        sources=source_list(lg)[:1], canonical=canon("schedule/")))

    # --- 順位表
    how = "試合結果から集計した参考値。" if meta.get("standings_computed") else "公式の表をそのまま掲載。"
    body = switch_html(sport, lg, leagues, "standings/", "../../") + f'<h1>{escape(sname)} 順位表</h1>'
    if lg["standings"]:
        body += standings_table(lg, reg, Rs.replace("../", "../../")) + standings_notes(lg)
    else:
        body += ('<p>この大会は、公式サイトで順位表の形では公開されていないため、順位表は掲載していません。'
                 '日程・結果のページをご覧ください。</p>')
    body += source_block(lg)
    if not meta.get("no_standings"):
        write_page(base + "standings/", page(base + "standings/", f"{title_of('順位表')} | {SITE_NAME}", body, sport=sport,
                                         desc=f"{sname_y}の順位表。{how}",
                                         subnav=league_subnav(lg, "../"),
                                         crumbs=crumbs + [(f"{base}index.html", name)],
                                         sources=source_list(lg)[:1], canonical=canon("standings/")))

    # --- 大学一覧
    items = "".join(f'<li>{team_link(reg, "../../", g, t)}</li>' for t in lg["teams"])
    body = (f'<h1>{escape(sname)} {teams_word}</h1><p class="lead">{len(lg["teams"])}校。大学名から戦績のページに進めます。</p>'
            f'<ul class="team-list">{items}</ul>' + source_block(lg))
    write_page(base + "teams/", page(base + "teams/", f"{teams_title} | {SITE_NAME}", body, sport=sport,
                                     desc=f"{sname_y}に出場している{len(lg['teams'])}校の一覧。",
                                     subnav=league_subnav(lg, "../"),
                                     crumbs=crumbs + [(f"{base}index.html", name)],
                                     sources=source_list(lg)[:1], canonical=canon()))

    # --- 試合ページ（マニアに記録がある大会は作らない）
    for m in [] if mania else lg["matches"]:
        mp = f"{base}matches/{m['id']}/"
        head = f'{m["home"]} vs {m["away"]}'
        if m["status"] == "played":
            hs, as_ = m["home_score"], m["away_score"]
            if hs == as_:
                title = f'{sname} {head} 結果 {hs}-{as_}（引き分け）'
                outcome = f'{hs}-{as_}の引き分けでした。'
            else:
                winner = m["home"] if hs > as_ else m["away"]
                title = f'{sname} {head} 結果 {hs}-{as_}'
                outcome = f'{winner}が{max(hs, as_)}-{min(hs, as_)}で勝ちました。'
            if m["date"]:
                where = f'{date_jp(m["date"])}、{m["venue"] or "会場の記載なし"}で行われた'
            elif m["venue"]:
                where = f'{m["venue"]}で行われた'
            else:
                where = ""
            summary = f'{where}{sname}の{m["home"]}対{m["away"]}は、{outcome}'
        else:
            title = f'{sname} {head} 試合情報'
            summary = (f'{date_jp(m["date"])}の{sname} {m["home"]}対{m["away"]}の試合情報です。' if m["date"]
                       else f'{sname} {m["home"]}対{m["away"]}の試合情報です。')
        lead_date = f' ／ {escape(date_jp(m["date"]))}' if m["date"] else ""
        body = f'<h1>{escape(head)}</h1>'
        if m["status"] == "played":
            body += f'<p class="match-score">{m["home_score"]} - {m["away_score"]}{pk_text(m)}</p>'
        body += f'<p class="lead">{escape(sname)}{lead_date}</p>'
        # 目印の間は hub/journey.py が見どころに置き換える（対象外の大会は説明文のまま）
        body += f'<!--journey:hook--><section class="report"><p>{escape(summary)}</p></section><!--/journey:hook-->'
        periods = m["quarters"] or m.get("halves") or []
        if periods:
            score_row = (f'<tr><td>{escape(m["home"])}</td>'
                         + "".join(f'<td>{q[0]}</td>' for q in periods)
                         + f'<td class="score">{m["home_score"] if m["status"] == "played" else "—"}</td></tr>'
                         f'<tr><td>{escape(m["away"])}</td>'
                         + "".join(f'<td>{q[1]}</td>' for q in periods)
                         + f'<td class="score">{m["away_score"] if m["status"] == "played" else "—"}</td></tr>')
            if m["quarters"]:
                labels = ["1Q", "2Q", "3Q", "4Q", "OT", "OT2"][:len(periods)]
            else:
                labels = ["前半", "後半", "延長前半", "延長後半"][:len(periods)]
            body += ('<section><h2>スコア</h2><div class="tbl"><table><thead><tr><th>大学</th>'
                     + "".join(f"<th>{l}</th>" for l in labels) + '<th>合計</th></tr></thead><tbody>'
                     + score_row + '</tbody></table></div></section>')
        body += "<!--journey:match-->"   # 目印は hub/journey.py が置き換える
        body += ('<section><h2>試合情報</h2><div class="tbl"><table class="detail"><tbody>'
                 f'<tr><th>日付</th><td>{escape(date_jp(m["date"]) if m["date"] else "公式に記載なし")}</td></tr>'
                 f'<tr><th>開始時間</th><td>{escape(m["time"] or "公式に記載なし")}</td></tr>'
                 f'<tr><th>会場</th><td>{escape(m["venue"] or "公式に記載なし")}</td></tr>'
                 f'<tr><th>大会</th><td><a href="../../index.html">{escape(name)}</a></td></tr>'
                 f'<tr><th>対戦校</th><td>{team_link(reg, "../../../", g, m["home"])} / '
                 f'{team_link(reg, "../../../", g, m["away"])}</td></tr>'
                 '</tbody></table></div></section>')
        body += source_block(lg)
        write_page(mp, page(mp, f"{title} | {SITE_NAME}", body, sport=sport, desc=summary,
                            subnav=league_subnav(lg, "../../") + "<!--journey:strip-->", og_type="article",
                            extra_head=jsonld_event(sp, lg, m) + "\n",
                            crumbs=crumbs + [(f"{base}index.html", name),
                                             (f"{base}schedule/index.html", "日程・結果")],
                            sources=source_list(lg)[:1]))


def record_text(w, d, l, show_draw):
    return f"{w}勝{d}分{l}敗" if show_draw else f"{w}勝{l}敗"


def build_teams(sport, leagues, reg):
    sp = SPORTS[sport]
    by_code = {lg["code"]: lg for lg in leagues}
    crumbs_base = [("index.html", "トップ"), (f"{sport}/index.html", f"大学{sp['name']}")]
    # 勝率の列は、その競技のどこかの順位表に勝率の値があるときだけ出す
    show_wr = any(x.get("win_rate") for lg in leagues for x in lg["standings"])
    count = 0
    for key, e in reg.items():
        g, name = key
        home = by_code[e["home"]]
        path = f"{sport}/{e['home']}/teams/{e['slug']}/"
        label = team_label(sp, g, name)
        # 年度ごとに分けて集計する（違う年度の試合を合算しない）
        years = sorted({lg["meta"]["season_year"] for lg in e["leagues"]})
        multi = len(years) > 1
        year_blocks, summaries, total_n = "", [], 0
        for yr in years:
            ent_rows, ym, has_inferred = "", [], False
            ls = [lg for lg in sorted(e["leagues"], key=lambda l: l["meta"]["order"])
                  if lg["meta"]["season_year"] == yr]
            st_draw = False
            for lg in ls:
                st = next((x for x in lg["standings"] if x["team"] == name), None)
                lk = f'<a href="../../../{lg["code"]}/index.html">{escape(lg["meta"]["name"])}</a>'
                if st:
                    has_inferred = has_inferred or bool(st.get("rank_inferred"))
                    sd = st.get("draws") is not None
                    st_draw = st_draw or sd
                    ent_rows += (f'<tr><td>{lk}</td><td>{rank_text(st, "位")}</td>'
                                 f'<td>{record_text(st["wins"], st.get("draws") or 0, st["losses"], sd)}</td>'
                                 + (f'<td>{st["win_rate"] or "—"}</td>' if show_wr else "") + '</tr>')
                else:
                    ent_rows += (f'<tr><td>{lk}</td><td>—</td><td colspan="{2 if show_wr else 1}">順位表の掲載なし</td></tr>')
                for m in lg["matches"]:
                    if name in (m["home"], m["away"]):
                        ym.append((lg, m))
            ym.sort(key=lambda x: match_sort_key(x[1]))
            w = sum(1 for _, m in ym if result_for(m, name) == "○")
            d = sum(1 for _, m in ym if result_for(m, name) == "△")
            l = sum(1 for _, m in ym if result_for(m, name) == "●")
            show_draw = d > 0 or st_draw
            total_n += len(ym)
            summaries.append((yr, len(ym), record_text(w, d, l, show_draw)))
            pre = f"{yr}年度の" if multi else ""
            year_blocks += (f'<section><h2>{pre}出場大会と順位</h2><div class="tbl"><table><thead><tr><th>大会</th><th>順位</th>'
                            '<th>勝敗</th>' + ('<th>勝率</th>' if show_wr else '')
                            + '</tr></thead><tbody>' + ent_rows + '</tbody></table></div>'
                            + ('<p class="note">※を付けた順位は、公式の最終順位表に載っていないため、勝敗などから編集部が推定した順位です。</p>'
                               if has_inferred else '') + '</section>')
            rows = ""
            for lg, m in ym:
                opp = m["away"] if m["home"] == name else m["home"]
                mk = result_for(m, name)
                own, other = ((m["home_score"], m["away_score"]) if m["home"] == name
                              else (m["away_score"], m["home_score"]))
                sc = (f'{own} - {other}' if m["status"] == "played" else "—")
                date_s = escape(date_jp(m["date"], False)) if m["date"] else "—"
                rows += ("<tr>" f'<td>{date_s}</td>'
                         f'<td><a href="../../../{lg["code"]}/index.html">{escape(lg["meta"]["label"])}</a></td>'
                         f'<td>{mark_html(mk) if mk else "—"}</td>'
                         f'<td>{team_link(reg, "../../../", g, opp)}</td>'
                         f'<td class="score">{score_html(lg, m, "../../../" + lg["code"] + "/", sc + pk_text(m))}</td></tr>')
            year_blocks += (f'<section><h2>{pre}全試合の結果</h2><p class="note">スコアは{escape(name)}の得点を先に表記しています。'
                            + ('' if home["meta"].get("mania_url") else '試合の詳細はスコアのリンク先で確認できます。') + '</p>'
                            + draw_note([m for _, m in ym]) + undated_note([m for _, m in ym])
                            + '<div class="tbl"><table><thead><tr><th>日付</th><th>大会</th>'
                            '<th>勝敗</th><th>対戦校</th><th>スコア</th></tr></thead><tbody>'
                            + rows + '</tbody></table></div></section>')
        ytxt = years_text(years)
        body = f'<div class="title-row"><h1>{escape(label)} {ytxt}の戦績</h1><!--journey:reg--></div>'
        if multi:
            per = "、".join(f"{yr}年度は{n}試合（{rec}）" for yr, n, rec in summaries)
            body += (f'<p class="lead">{escape(name)}の{gender_word(sp, g)}{escape(sp["team_suffix"])}が出場している大会の成績と全試合の結果を、'
                     f'年度ごとに分けて掲載しています。{per}。</p>')
        else:
            yr, n, rec = summaries[0]
            body += (f'<p class="lead">{escape(name)}の{gender_word(sp, g)}{escape(sp["team_suffix"])}が出場している大会の成績と全試合の結果です。'
                     f'{yr}年度は{n}試合を掲載（{rec}）。</p>')
        body += "<!--journey:next-->" + year_blocks + "<!--journey:team-->"   # hub/journey.py が置き換える
        if multi:
            for yr in years:
                first = min((lg for lg in e["leagues"] if lg["meta"]["season_year"] == yr),
                            key=lambda l: l["meta"]["order"])
                body += source_block(first, period=f"{yr}年度", heading=f"{yr}年度のデータの出所",
                                     also=[l for l in e["leagues"] if l["meta"]["season_year"] == yr and l is not first])
        else:
            periods = {period_text(lg["meta"]) for lg in e["leagues"]}
            body += source_block(home, period=None if len(periods) == 1 else f"{years[0]}年度",
                                 also=() if len(periods) == 1 else [l for l in e["leagues"] if l is not home])
        body += club_contact(path, "../../../../")
        body += shukatsu_band(sport, "../../../../")  # 大学ページの末尾にだけ置く
        if multi:
            desc = f"{label}の{ytxt}の戦績。年度ごとの出場大会の順位と全{total_n}試合の結果。"
        else:
            desc = f"{label}の{years[0]}年度の戦績。出場大会の順位と全{total_n}試合の結果を毎日更新。"
        write_page(path, page(path, f"{label} {ytxt}の戦績・試合結果 | {SITE_NAME}", body, sport=sport,
                              desc=desc, subnav=league_subnav(home, "../../"),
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
.brand .icon { color:var(--accent); align-self:center; }
.icon { width:1.15em; height:1.15em; flex:none; vertical-align:-.2em; }
.icon-tile { display:inline-flex; align-items:center; justify-content:center; width:2.4rem; height:2.4rem; border-radius:10px; background:var(--accent-soft); color:var(--accent-dark); margin-bottom:.5rem; }
.icon-tile .icon { width:1.3rem; height:1.3rem; }
.global-nav { display:flex; gap:.2rem; margin-left:auto; }
.global-nav a { color:var(--navy); text-decoration:none; font-size:.85rem; font-weight:600;
  padding:.35em .7em; border-radius:6px; white-space:nowrap; border-bottom:2px solid transparent; }
.global-nav a:hover { border-bottom-color:var(--accent); }
.global-nav a[aria-current] { background:var(--accent-soft); }
@media (max-width:600px){
  .global-nav { display:grid; grid-template-columns:repeat(3, 1fr); width:100%; margin-left:0; }
  .global-nav a { display:flex; align-items:center; justify-content:center; min-height:44px; padding:.2em; }
}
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
h2 { font-size:1.08rem; margin-top:2.4em; color:var(--navy); }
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
.mk-d { color:var(--sub); }
.breadcrumb { font-size:.8rem; color:var(--sub); margin-top:1rem; }
.breadcrumb a { color:var(--sub); }
.lead { color:var(--sub); }
.note { color:var(--sub); font-size:.8rem; }
.more { margin:.9rem 0 0; }
.club-contact { margin:1.2rem 0 0; font-size:.85rem; }
.club-contact a { display:inline-block; padding:.6rem 0; }
.cta { display:inline-block; background:var(--accent); color:var(--navy); font-weight:700;
  font-size:.85rem; text-decoration:none; padding:.5em 1.1em; border-radius:8px; }
.cta:hover { background:var(--accent-dark); color:#fff; }
.report { background:var(--surface); border:1px solid var(--line);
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
.cta-band { background:var(--accent-soft); border:1px solid var(--line);
  border-radius:12px; padding:1rem 1.2rem; margin-top:2.4rem; }
.cta-band .cta-band-head { font-weight:700; margin:0 0 .5em; color:var(--ink); }
.shukatsu-banner{max-width:720px;margin:1.6rem auto 0}
.shukatsu-banner a{display:block;border-radius:8px}
.shukatsu-banner a:focus-visible{outline:3px solid #0a7f4f;outline-offset:3px}
.shukatsu-banner img{display:block;width:100%;height:auto;border-radius:8px}
.shukatsu-banner a:hover img{opacity:.92}
@media (max-width:600px){.shukatsu-banner{max-width:none}}
details.events { margin-top:.8rem; }
details.events summary { cursor:pointer; color:var(--navy-2); font-size:.85rem; font-weight:600; margin-bottom:.5rem; }
td.wrap { white-space:normal; }
.site-footer { background:var(--navy); color:#9fb2c8; font-size:.75rem; margin-top:3rem; }
.footer-inner { max-width:960px; margin:0 auto; padding:1.4rem 1rem 2rem; }
.footer-brand { color:#fff; font-weight:800; font-size:.95rem; margin:0 0 .3rem; }
.footer-nav { display:flex; gap:1rem; margin:.2rem 0 .8rem; flex-wrap:wrap; }
.footer-nav a, .site-footer a { color:#c3d1e0; text-decoration:none; }
.site-footer p a { text-decoration:underline; }
[hidden] { display:none !important; }
.digest { grid-template-columns:repeat(auto-fill, minmax(min(220px, 100%), 1fr)); }
.res-list { list-style:none; margin:0; padding:0; background:var(--surface); border:1px solid var(--line);
  border-radius:12px; }
.res-list li { padding:.6rem .9rem; border-bottom:1px solid var(--line); overflow-wrap:anywhere; }
.res-list li:last-child { border-bottom:none; }
.res-meta { margin:0; font-size:.75rem; color:var(--sub); }
.res-main { margin:.15rem 0 0; font-size:.9rem; }
.res-score { display:inline-block; font-weight:700; color:var(--navy); margin:0 .5em; white-space:nowrap; }
.filters { display:flex; flex-wrap:wrap; gap:.5rem 1rem; align-items:center; margin:1rem 0; font-size:.85rem; }
.filters label { display:flex; flex-wrap:wrap; align-items:center; gap:.4rem; max-width:100%; }
.filters .note { margin:0; width:100%; }
select, input[type=search] { font:inherit; font-size:1rem; padding:.35em .5em; border:1px solid var(--line);
  border-radius:8px; background:var(--surface); color:var(--ink); max-width:100%; min-height:40px; }
.search { margin:1rem 0 .4rem; }
.search label { display:block; font-weight:700; font-size:.85rem; }
.search-row { display:flex; gap:.5rem; max-width:30rem; }
.search-row input { flex:1; min-width:0; }
button.cta { font-family:inherit; border:none; cursor:pointer; min-height:40px; }
.sub-button { font:inherit; font-size:.85rem; padding:.4em .9em; min-height:40px; border:1px solid var(--line);
  border-radius:8px; background:var(--surface); color:var(--navy); cursor:pointer; }
.sub-button:disabled { color:var(--sub); cursor:default; }
.pick-list { list-style:none; margin:0; padding:0; display:flex; flex-wrap:wrap; gap:.5rem; }
.link-row { display:flex; flex-wrap:wrap; gap:.3rem 1rem; font-size:.85rem; }
@media (max-width:600px){ .team-list { columns:1; } }
"""


STYLE += """

/* 写真とアクセシビリティ */
.skip-link { position:fixed; top:.5rem; left:.5rem; transform:translateY(-180%); z-index:100; background:#fff; color:var(--navy); padding:.7rem 1rem; border:2px solid var(--navy); border-radius:6px; }
.skip-link:focus { transform:translateY(0); }
.home-intro { display:grid; grid-template-columns:minmax(0,1fr) minmax(0,.9fr); grid-template-areas:"copy photo" "search photo" "shortcuts photo"; gap:.5rem 2rem; align-items:start; }
.home-intro-copy { grid-area:copy; }
.home-search { grid-area:search; width:100%; }
.home-shortcuts { grid-area:shortcuts; }
.home-photo { grid-area:photo; margin:0; align-self:center; min-width:0; }
.home-photo img, .photo-story-link img { display:block; width:100%; height:auto; object-fit:cover; }
.home-photo img { aspect-ratio: 4 / 3; border-radius:12px; }
.home-photo figcaption, .photo-story-grid figcaption { font-size:.75rem; line-height:1.5; margin-top:.4rem; overflow-wrap:anywhere; }
.home-photo figcaption { color:#d9e8f6; }
.home-photo figcaption a { color:#d9e8f6; }
.photo-story-grid { display:grid; grid-template-columns:repeat(2,minmax(0,1fr)); gap:1rem; }
.photo-story-grid figure { margin:0; min-width:0; padding:.75rem; border:1px solid var(--line); background:var(--surface); border-radius:14px; }
.photo-story-link { display:block; font-weight:700; text-decoration:none; }
.photo-story-link img { aspect-ratio:16 / 9; border-radius:9px; }
.photo-story-link span { display:block; padding:.6rem .15rem .2rem; }
.photo-story-link:hover span { text-decoration:underline; }
.photo-story-grid figcaption { color:var(--sub); }
@media(max-width:760px) {
  .home-intro { grid-template-columns:1fr; grid-template-areas:"copy" "search" "shortcuts" "photo"; gap:.5rem; }
  .home-photo { margin-top:.4rem; }
  .home-photo img { aspect-ratio:16 / 9; }
  .photo-story-grid { grid-template-columns:1fr; }
}
@media(max-width:600px) {
  .global-nav { width:100%; margin-left:0; overflow-x:auto; padding-bottom:.2rem; }
  .global-nav a { flex:none; }
}
@media(max-width:400px) { .home-dashboard .home-intro h1 { font-size:1.45rem; } }
/* 共通の読みやすさとトップの情報設計 */
:root { --ink:#14253b; --sub:#495c70; --line:#d5dfe9; --bg:#f3f6f9; }
body { font-size:16px; }
a:focus-visible, button:focus-visible, input:focus-visible, select:focus-visible { outline:3px solid #087ca8; outline-offset:3px; }
.header-inner, main, .footer-inner, .league-nav-inner { max-width:1120px; }
.site-header { border-bottom:3px solid var(--accent); }
.header-inner { padding:.8rem 1.25rem; gap:.5rem 1.25rem; }
.global-nav a { min-height:40px; display:inline-flex; align-items:center; font-size:.94rem; }
main { padding:0 1.25rem 3rem; }
h1 { font-size:clamp(1.7rem, 3vw, 2.4rem); }
h2 { font-size:clamp(1.25rem, 2.1vw, 1.65rem); }
.home-dashboard { padding-top:1.5rem; }
.home-intro { background:var(--navy); color:#fff; padding:clamp(1.25rem, 3vw, 2.5rem); border-radius:18px; }
.home-kicker { font-size:.74rem; font-weight:800; letter-spacing:.14em; color:var(--accent-dark); margin:0 0 .3rem; }
.home-intro .home-kicker { color:#a8e8ff; }
.home-intro h1 span { display:block; }
.home-intro h1 { color:#fff; margin:.2rem 0 .65rem; font-weight:800; }
.home-intro-copy > p:last-child { color:#d9e8f6; max-width:48rem; margin:.3rem 0 1.1rem; }
.home-search { max-width:38rem; }
.home-search label { display:block; font-weight:700; margin-bottom:.3rem; }
.home-search input { min-height:48px; background:white; border:1px solid #b6c8d8; }
.home-search button { min-height:48px; padding:.5rem 1.1rem; }
.home-search > a { color:#d9e8f6; font-size:.88rem; }
.home-shortcuts { display:flex; flex-wrap:wrap; gap:.5rem; margin-top:1.2rem; }
.home-shortcuts a { color:#fff; border:1px solid #6b8199; border-radius:999px; padding:.4rem .85rem; text-decoration:none; font-size:.9rem; }
.home-shortcuts a:hover { background:#1d3a63; }
.home-scoreboard { display:grid; grid-template-columns:1fr 1fr; gap:1.25rem; }
.home-dashboard section:not(.home-intro) { margin-top:2rem; scroll-margin-top:1rem; }
.home-section-head { display:flex; justify-content:space-between; align-items:end; gap:.75rem; margin-bottom:.75rem; }
.home-section-head h2 { margin:0; line-height:1.35; }
.home-section-head > a { font-size:.88rem; white-space:nowrap; font-weight:700; }
.home-panel .res-list li { padding:.75rem 1rem; }
.home-panel .res-meta { font-size:.8rem; }
.home-panel .res-main { font-size:1rem; font-weight:650; }
.home-dashboard .digest { grid-template-columns:repeat(auto-fit,minmax(min(190px,100%),1fr)); gap:.75rem; }
.home-dashboard .sport-card { padding:1rem; }
.home-dashboard .sport-card { position:relative; }
.home-dashboard .sport-card h3 { margin:.1rem 0 .4rem; }
.home-dashboard .sport-card h3 a::after { content:""; position:absolute; inset:0; border-radius:inherit; }
.home-dashboard .sport-card:focus-within { outline:3px solid #087ca8; outline-offset:2px; }
.home-dashboard .home-next { background:#e5f4fa; border:1px solid #b8deed; border-radius:16px; padding:clamp(1rem, 2.5vw, 2rem); }
.home-cta-grid { display:grid; grid-template-columns:1fr 1fr; gap:1rem; }
.home-cta-grid > div { background:#fff; border:1px solid var(--line); border-radius:12px; padding:1rem 1.2rem; }
.home-cta-grid h3 { margin:.4rem 0; font-size:1.1rem; }
.home-cta-grid p { color:var(--sub); margin:.3rem 0 .8rem; }
.home-cta-grid .cta { min-height:44px; background:var(--navy); color:#fff; }
.tuna-link { display:inline-flex; align-items:center; border:1px solid var(--line); border-radius:8px; padding:.4rem .7rem; text-decoration:none; font-size:.88rem; font-weight:700; }
@media(max-width:760px) {
  .home-scoreboard, .home-cta-grid { grid-template-columns:1fr; gap:0; }
  .home-cta-grid { gap:.75rem; }
  .home-intro { border-radius:12px; }
  .header-inner, main, .footer-inner { padding-left:1rem; padding-right:1rem; }
  .home-section-head { align-items:start; }
  .home-search .search-row { flex-wrap:wrap; }
  .home-search input { flex:1 1 10rem; }
}
@media (prefers-reduced-motion:reduce) { *, *::before, *::after { scroll-behavior:auto !important; } }

"""


STYLE += """
/* 競技ごとの色 */
.sport-tag { display:inline-flex; align-items:center; gap:.3em; background:var(--accent-dark); color:#fff; font-size:.75rem; font-weight:700; line-height:1.4; padding:.15em .6em; border-radius:4px; white-space:nowrap; }
.sport-card[data-c] { background:var(--accent-soft); border-color:transparent; }
.sport-card[data-c] .icon-tile, .sport-head .icon-tile { background:var(--accent-dark); color:#fff; }
.sport-card[data-c] .cat { background:#fff; }
.sport-head { display:flex; align-items:center; gap:.6rem; }
.sport-head .icon-tile { margin:0; flex:none; }
section[data-c] thead th { background:var(--accent-soft); color:var(--navy); }
.sport-hero { max-width:none; background:var(--accent-dark); color:#fff; border-radius:14px; padding:1.5rem; margin-top:1rem; }
.sport-hero h1, .sport-hero .hero-kicker, .sport-hero .hero-sub { color:#fff; }
""" + sport_color_css()


STYLE += """
/* 大会の切替と試合日の移動 */
.match-score { margin:0; font-size:2rem; font-weight:800; line-height:1.3; color:var(--navy); }
.pill-row, .match-strip { scrollbar-width:thin; }
#days { margin-bottom:.6rem; }
.switch { margin:.9rem 0 0; }
.pill-row { display:flex; gap:.4rem; list-style:none; margin:0; padding:.2rem 0 .4rem; overflow-x:auto; overscroll-behavior-x:contain; }
.pill-row li { flex:none; }
.pill-row a { display:inline-flex; align-items:center; min-height:40px; padding:0 .85em; border:1px solid var(--line); border-radius:999px;
  background:var(--surface); color:var(--navy); font-size:.82rem; text-decoration:none; white-space:nowrap; }
.pill-row a:hover { background:var(--accent-soft); }
.pill-row a[aria-current] { background:var(--navy); border-color:var(--navy); color:#fff; font-weight:700; }
.day-nav { display:flex; flex-wrap:wrap; gap:.4rem; }
.day-nav a { display:inline-flex; align-items:center; gap:.3em; min-height:40px; padding:0 .7em; border:1px solid var(--line); border-radius:8px;
  background:var(--surface); color:var(--navy); font-size:.82rem; text-decoration:none; white-space:nowrap; }
.day-nav a:hover { background:var(--accent-soft); }
.day-head { display:flex; justify-content:space-between; align-items:center; gap:.5rem; margin:1.4rem 0 .5rem; scroll-margin-top:.5rem; }
.day-head h3 { margin:0; }
.res-list .res-day { display:flex; justify-content:space-between; align-items:center; background:var(--bg); scroll-margin-top:.5rem; }
.res-day h2 { margin:0; font-size:.95rem; }
.res-day a { font-size:.8rem; }
.photo-story-grid.is-single { grid-template-columns:minmax(0,560px); }
/* 勝敗の見分け */
.res-win { font-weight:900; }
.res-win a { color:var(--navy); }
.res-lose, .res-lose a { font-weight:400; color:var(--sub); }
.win-mark { display:inline-block; font-size:.7rem; font-weight:700; line-height:1.4; padding:0 .3em; margin-right:.3em; border:1px solid var(--navy); border-radius:4px; color:var(--navy); vertical-align:.1em; }
/* 大学ページ */
.uni-now { display:grid; grid-template-columns:repeat(auto-fit, minmax(min(360px,100%), 1fr)); gap:0 1.25rem; align-items:start; }
.uni-now > section { min-width:0; }
.sport-jump { display:flex; flex-wrap:wrap; gap:.5rem; }
.sport-jump .sport-tag { min-height:44px; padding:.3em .9em; font-size:.88rem; border-radius:8px; text-decoration:none; }
.sport-jump .sport-tag:hover { color:#fff; text-decoration:underline; }
.uni-sport { scroll-margin-top:1rem; }
.past-years { margin-top:.6rem; }
.past-years summary { cursor:pointer; min-height:40px; padding:.5rem 0; color:var(--navy-2); font-size:.88rem; font-weight:700; }
@media (max-width:600px){
  .uni-table, .uni-table tbody { display:block; }
  .uni-table thead { position:absolute; width:1px; height:1px; overflow:hidden; clip-path:inset(50%); white-space:nowrap; }
  .uni-table tbody tr { display:grid; grid-template-columns:auto auto minmax(0,1fr) auto; align-items:center; gap:.1rem .7rem; padding:.55rem .8rem; border-bottom:1px solid var(--line); }
  .uni-table tbody tr:last-child { border-bottom:none; }
  .uni-table tbody td { display:block; border:none; padding:0; white-space:normal; min-width:0; overflow-wrap:anywhere; text-align:left; font-size:.82rem; color:var(--sub); }
  .uni-table tbody td.c-name { grid-area:1/1/2/4; font-size:.92rem; line-height:1.45; font-weight:700; color:var(--ink); }
  .uni-table tbody td.c-rank { grid-area:1/4/3/5; font-size:1.2rem; text-align:right; color:var(--navy); max-width:7rem; }
  .uni-table tbody td.c-rank.is-none { font-size:.8rem; font-weight:400; color:var(--sub); }
  .uni-table tbody td.c-gender { grid-row:2; }
  .uni-table tbody td.c-year { grid-row:2; }
  .uni-table tbody td.c-record { grid-row:2; }
  .uni-table tbody td.is-blank { display:none; }
  .uni-sport { margin-top:1.6rem; }
}
"""


def write_assets_and_sitemap():
    (SITE / "assets").mkdir(parents=True, exist_ok=True)
    (SITE / "assets" / "favicon.svg").write_text(FAVICON, encoding="utf-8")
    for name in ["ogp.png", "sports-rugby-hero.jpg", "sports-soccer.jpg"] + sorted(p.name for p in ASSETS.glob("shukatsu-banner-*.webp")):
        if (ASSETS / name).exists():
            shutil.copy(ASSETS / name, SITE / "assets" / name)
    for f in sorted(ASSETS.glob("*.js")):
        shutil.copy(f, SITE / "assets" / f.name)
    (SITE / "style.css").write_text(STYLE, encoding="utf-8")
    today = today_jst().isoformat()
    urls = "".join(f"<url><loc>{SITE_BASE}{p}</loc><lastmod>{today}</lastmod></url>" for p in _sitemap)
    (SITE / "sitemap.xml").write_text(
        '<?xml version="1.0" encoding="UTF-8"?>'
        '<urlset xmlns="http://www.sitemaps.org/schemas/sitemap/0.9">' + urls + "</urlset>",
        encoding="utf-8")
    (SITE / "robots.txt").write_text(
        f"User-agent: *\nAllow: /\n\nSitemap: {SITE_BASE}sitemap.xml\n", encoding="utf-8")


def build_extra(stats):
    """読みもの・部の紹介。モジュールがあるときに呼ぶ。"""
    from importlib import import_module
    from importlib.util import find_spec
    for name in ("generate_articles",) + (("generate_clubs",) if SHOW_CLUBS else ()):
        if find_spec(name):
            import_module(name).build_all(sys.modules[__name__], stats)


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
    import hub
    data = hub.build_all(sys.modules[__name__], stats)
    build_extra(stats)   # 大学・試合結果のページがある状態で呼ぶ（本文からリンクする）
    if SHOW_HIGHSCHOOL:   # 大学の集計のあとに呼ぶ（高校の試合は大学側に混ぜない）
        from highschool import build as highschool
        hs = highschool.build_all(sys.modules[__name__]).stats_links()
    else:
        hs = []
    from hub import teamstats
    global STYLE
    STYLE += teamstats.STYLE
    teamstats.build(data, hs)
    if SHOW_INDIVIDUAL:   # チーム成績のページに入口を足すので、そのあとに呼ぶ
        from hub import individual
        STYLE += individual.STYLE
        individual.build(data)
    from hub import contact
    STYLE += contact.STYLE
    contact.build(data)
    build_root(data)
    write_assets_and_sitemap()
    print(f"OK: {len(_sitemap)} pages in {SITE}")


if __name__ == "__main__":
    main()

# -*- coding: utf-8 -*-
"""トップ・試合結果・競技一覧・大学選び・マイチーム。"""
import json
from datetime import date
from html import escape

from config import SHOW_CLUBS, SITE_NAME, SPORTS
from icons import icon

from . import records, store, universities

FIND_LIMIT = 900_000     # 大学選びの表をHTMLに入れる上限（バイト）。超えたら JSON を読み込む形にする。
RESULT_LIMIT = 200


def script(rel, name):
    return f'<script src="{rel}assets/{name}" defer></script>'


def write(data, path, title, body, desc, *, crumbs=(("index.html", "トップ"),), extra_head=""):
    gs = data.gs
    gs.write_page(path, gs.page(path, f"{title} | {SITE_NAME}", body, desc=desc, crumbs=list(crumbs),
                                extra_head=extra_head,
                                footer_text="試合結果・順位は各連盟の公式サイトの公開情報をもとにしています。"
                                            "掲載内容の確定情報は、各連盟の公式サイトでご確認ください。"))


# ---------------------------------------------------------------- 結果の行

def side_html(data, m, rel, side):
    """対戦の片側の大学名。勝敗がついた試合は、勝った側に「勝」の印を付けて太くする。引き分けは飾らない。"""
    name = data.team(rel, m[side])
    if m["status"] != "played" or m["home_score"] is None or m["away_score"] is None:
        return name
    mark = data.gs.result_for(m, m[side])
    if mark == "○":
        return f'<span class="res-win"><span class="win-mark">勝</span>{name}</span>'
    if mark == "●":
        return f'<span class="res-lose">{name}</span>'
    return name


def result_row(data, x, rel, venue=False, show_date=True):
    gs, c, m = data.gs, x["comp"], x["m"]
    day = f'<span>{escape(gs.date_jp(x["date"]))}</span> ' if show_date else ""
    head = (f'<p class="res-meta">{day}'
            f'{gs.sport_tag(x["sport"])} '
            f'<a href="{rel}{c.url}">{escape(c.name)}</a></p>')
    if c.kind == "meet":
        winners = []
        for t in c.tables:
            for r in t["rows"]:
                if r.get("rank") == 1:
                    winners.append(f'{escape(t.get("label") or "")} 1位 {data.uni_link(rel, r["team"])}')
        more = f'、ほか{len(winners) - 4}件' if len(winners) > 4 else ""
        href = data.href(rel, c.mania_url or c.url)
        main = (f'<p class="res-main">{"、".join(winners[:4])}{more} '
                f'<a href="{href}">大会の成績</a></p>')
    else:
        if m["status"] == "played":
            score = (f'{m["home_score"]} - {m["away_score"]}' + gs.pk_text(m)
                     + (" " + gs.mark_html("△") if gs.is_draw(m) else ""))
        else:
            score = escape(f'{m.get("time") or ""} 予定'.strip())
        main = (f'<p class="res-main">{side_html(data, m, rel, "home")} '
                f'{data.score_link(rel, c, m, score, "res-score")} {side_html(data, m, rel, "away")}</p>')
    place = (f'<p class="wk-venue">会場: {escape(m["venue"])}</p>'
             if venue and m and m["status"] == "scheduled" and m.get("venue") else "")
    return f'<li data-sport="{x["sport"]}">{head}{main}{place}</li>'


def result_list(data, items, rel, list_id=""):
    ident = f' id="{list_id}"' if list_id else ""
    return f'<ul class="res-list"{ident}>' + "".join(result_row(data, x, rel) for x in items) + "</ul>"


def dated_result_list(data, items, rel, list_id):
    """日付の見出しで区切った一覧と、上部に置く日付の入口。hub.js の絞り込みで空になった日は隠れる。"""
    days = list(dict.fromkeys(x["date"] for x in items))
    links = "".join(f'<li><a href="#d{d}">{int(d[5:7])}/{int(d[8:])}</a></li>' for d in days)
    nav = ('<nav aria-label="試合日へ移動" data-nav="results_day" id="days">'
           f'<ul class="pill-row">{links}</ul></nav>') if len(days) > 1 else ""
    rows, day = "", None
    for x in items:
        if x["date"] != day:
            day = x["date"]
            rows += (f'<li class="res-day" id="d{day}" data-day><h2>{escape(data.gs.date_jp(day))}</h2>'
                     '<a href="#days">日付を選ぶ</a></li>')
        rows += result_row(data, x, rel, show_date=False)
    return nav, f'<ul class="res-list" id="{list_id}">{rows}</ul>'


def sport_cards(data, rel):
    out = ""
    for key in data.sports:
        sp, st = SPORTS[key], data.stats[key]
        unit = "校" if st.get("form") == "meet" else "チーム"
        chips = f'<span class="cat">{st["leagues"]}大会</span> <span class="cat">{st["teams"]}{unit}</span>'
        if st.get("matches"):
            chips += f' <span class="cat">{st["matches"]}試合</span>'
        out += (f'<div class="digest-card sport-card" data-c="{key}"><span class="icon-tile">'
                f'{icon(data.gs.SPORT_ICONS.get(key, "trophy"))}</span>'
                f'<h3><a href="{rel}{key}/index.html">{escape(sp["name"])}</a></h3>'
                f'<p class="cat-line">{chips}</p></div>')
    return f'<div class="digest">{out}</div>'


# ---------------------------------------------------------------- /results/ /sports/

def dated_notes(data, rel):
    """今年度の日付のある結果が無い競技・古い競技の案内。"""
    out = []
    for key in data.sports:
        sp = SPORTS[key]
        if store.result_items(data, key):
            continue
        latest = store.latest_dated_year(data, key)
        years = [c.year for c in data.comps_of(key)]
        link = f'<a href="{rel}{key}/index.html">{escape(sp["name"])}のページ</a>'
        if sp["season_year"] in years:
            t = f'{sp["season_year"]}年度は試合日の記載がありません。'
            if latest:
                t += f'日付のある最新は{latest}年度です。'
        else:
            t = f'この競技の最新は{latest or max(years)}年度です。'
        out.append(f'<li>{escape(sp["name"])}: {t}{link}</li>')
    return f'<section><h2>この一覧に含まれない競技</h2><ul>{"".join(out)}</ul></section>' if out else ""


def older_note(data, shown, rel):
    """今年度の結果があるが、新しい順の件数に入らなかった競技。"""
    rest = [k for k in data.sports if k not in shown and store.result_items(data, k)]
    if not rest:
        return ""
    links = "".join(f'<li><a href="{rel}{k}/index.html">{escape(data.sport_name(k))}</a></li>' for k in rest)
    return ('<section><h2>各競技のページで結果を見る</h2>'
            f'<p>次の競技の結果は、上の一覧の期間より前のものです。</p><ul class="link-row">{links}</ul></section>')


def build_results(data):
    rel = "../"
    items = sorted((x for k in data.sports for x in store.result_items(data, k)),
                   key=lambda x: (x["date"], x["time"].zfill(5)), reverse=True)[:RESULT_LIMIT]
    shown = [k for k in data.sports if any(x["sport"] == k for x in items)]
    options = "".join(f'<option value="{k}">{escape(data.sport_name(k))}</option>' for k in shown)
    days, listing = dated_result_list(data, items, rel, "results-list")
    body = ('<h1>大学スポーツの試合結果（新しい順）</h1>'
            f'<p class="lead">各競技の今年度の、試合日の記載がある結果から新しい順に{len(items)}件を掲載しています。'
            '年度は各競技のページで確認できます。</p>'
            f'<p><a href="{rel}week/index.html">今週の試合の予定と結果を見る</a></p>'
            '<div class="filters" data-filter="results-list" hidden>'
            f'<label>競技 <select data-key="sport"><option value="">すべて</option>{options}</select></label>'
            '<p class="note" data-count aria-live="polite"></p></div>'
            + days + listing
            + older_note(data, shown, rel) + dated_notes(data, rel) + script(rel, "hub.js"))
    write(data, "results/", "大学スポーツの試合結果", body,
          "大学スポーツの試合結果を競技をまたいで新しい順に掲載。競技で絞り込めます。")


def build_sports(data):
    body = (f'<h1>掲載している競技</h1><p class="lead">{len(data.sports)}競技。競技ごとの結果・順位を確認できます。</p>'
            + sport_cards(data, "../"))
    write(data, "sports/", "掲載している競技の一覧", body,
          "大学スポーツの掲載競技の一覧。競技ごとの試合結果と順位表に進めます。")


# ---------------------------------------------------------------- /find/

def find_rows(data):
    """(大学, 競技, 男女, 地域) ごとに直近の大会を1件。地域別の記録があれば全国大会の行は省く。"""
    rows = []
    for name, u in data.unis.items():
        best = {}
        for e in u["entries"]:
            c = e["comp"]
            key = (e["sport"], e["gender"], store.region_of(c.meta))
            regular = not data.gs.is_sub_event(c.meta) if c.meta.get("label") else True
            rank = (c.year, regular, e["rank"] is not None,
                    c.meta.get("date_end") or "", store.season_order(c.meta), c.meta.get("order", 0))
            if key not in best or rank > best[key][0]:
                best[key] = (rank, e)
        local = {(s, g) for s, g, r in best if r != store.NATIONAL}
        for (sport, gender, region), (_, e) in best.items():
            if region == store.NATIONAL and (sport, gender) in local:
                continue
            rows.append({"name": name, "slug": u["slug"], "sport": sport, "gender": gender, "region": region,
                         "national_only": region == store.NATIONAL, "entry": e})
    order = {k: i for i, k in enumerate(data.sports)}
    rows.sort(key=lambda r: (order[r["sport"]], r["gender"] != "男子", r["gender"], store.REGION_ORDER.index(r["region"]),
                             r["entry"]["division"], r["slug"]))
    return rows


def find_cells(data, r):
    e = r["entry"]
    rank = universities.rank_label(e)
    region = "全国大会のみ" if r["national_only"] else r["region"]
    sport = f'{data.sport_name(r["sport"])} {data.gender_label(r["sport"], r["gender"])}'.strip()
    return [r["name"], sport, region, e["label"], e["division"], rank,
            f'{e["comp"].year}年度']


def build_find(data):
    rel = "../"
    rows = find_rows(data)

    def options(values, label=lambda v: v):
        return "".join(f'<option value="{escape(str(v))}">{escape(label(v))}</option>' for v in values)

    sports = [k for k in data.sports if any(r["sport"] == k for r in rows)]
    regions = sorted({r["region"] for r in rows}, key=store.REGION_ORDER.index)
    genders = sorted({r["gender"] for r in rows}, key=lambda g: (g != "男子", g != "女子", g))
    divisions = sorted({r["entry"]["division"] for r in rows},
                       key=lambda d: (d == store.UNKNOWN, int(d[:-1]) if d[:-1].isdigit() else 0))
    filters = ('<div class="filters" data-filter="find-table" hidden>'
               f'<label>競技 <select data-key="sport"><option value="">すべて</option>{options(sports, data.sport_name)}</select></label>'
               f'<label>リーグの地域 <select data-key="region"><option value="">すべて</option>{options(regions)}</select></label>'
               f'<label>男女 <select data-key="gender"><option value="">すべて</option>{options(genders)}</select></label>'
               f'<label>部 <select data-key="div"><option value="">すべて</option>{options(divisions)}</select></label>'
               '<p class="note" data-count aria-live="polite"></p></div>')
    head = ('<thead><tr><th>大学</th><th>競技</th><th>リーグの地域</th><th>所属リーグ・大会</th><th>部</th>'
            '<th>直近順位</th><th>年度</th></tr></thead>')
    trs = []
    for r in rows:
        cells = find_cells(data, r)
        trs.append(f'<tr data-sport="{r["sport"]}" data-region="{r["region"]}" data-gender="{r["gender"]}" '
                   f'data-div="{r["entry"]["division"]}"><td><a href="{rel}universities/{r["slug"]}/index.html">'
                   f'{escape(cells[0])}</a></td>' + "".join(f"<td>{escape(v)}</td>" for v in cells[1:]) + "</tr>")
    table = f'<div class="tbl"><table id="find-table">{head}<tbody>{"".join(trs)}</tbody></table></div>'
    out = data.gs.SITE / "data"
    out.mkdir(parents=True, exist_ok=True)
    if len(table.encode("utf-8")) > FIND_LIMIT:
        payload = [[r["slug"], r["sport"], r["region"], r["gender"], r["entry"]["division"], *find_cells(data, r)]
                   for r in rows]
        (out / "find.json").write_text(json.dumps(payload, ensure_ascii=False, separators=(",", ":")),
                                       encoding="utf-8")
        table = (f'<div class="tbl"><table id="find-table" data-src="{rel}data/find.json">{head}<tbody></tbody></table></div>'
                 '<p><button type="button" class="cta" data-more="find-table" hidden>続きを表示</button></p>'
                 f'<noscript><p>一覧の表示には JavaScript が必要です。<a href="{rel}universities/index.html">大学の一覧</a>'
                 'から各大学の成績を確認できます。</p></noscript>')
    body = ('<h1>大学の運動部を探す（高校生の大学選び）</h1>'
            f'<p class="lead">当サイトに掲載している大会の記録から、{len(rows)}件を競技・地域・男女・部で絞り込めます。</p>'
            '<p class="note">地域は大学の所在地ではなく、出場しているリーグの地域です。部が大会名から読み取れないものは「記載なし」です。'
            '「全国大会のみ」は、当サイトの掲載分では地域の大会の記録がない大学です。※は編集部が推定した順位、（参考）は公式サイトの試合結果から編集部が集計した順位です。</p>'
            '<p class="note">部の募集や入試の条件は、各大学の公式サイトで確認してください。</p>'
            + filters + table + script(rel, "hub.js"))
    write(data, "find/", "高校生の大学選び 競技と所属リーグから運動部を探す", body,
          "競技・リーグの地域・男女・部から大学の運動部を探せます。所属リーグと直近の順位を年度つきで掲載。")
    data.find_count = len(rows)


# ---------------------------------------------------------------- /my-team/

def build_my_team(data):
    rel = "../"
    body = ('<h1>マイチーム</h1>'
            '<p class="lead">大学を5校まで登録すると、掲載している全競技の直近の結果と順位をまとめて表示します。'
            '登録した内容は、この端末のブラウザに保存します。</p>'
            f'<noscript><p>マイチームの利用には JavaScript が必要です。<a href="{rel}universities/index.html">大学の一覧</a>'
            'から各大学の成績を確認できます。</p></noscript>'
            '<div id="my-team" data-root="../" hidden>'
            '<p id="my-team-message" class="note" role="status"></p>'
            '<div class="filters"><label>大学名で探す <input type="search" id="my-team-search" '
            'autocomplete="off" placeholder="例: 早稲田"></label></div>'
            '<ul id="my-team-candidates" class="pick-list"></ul>'
            '<div id="my-team-list"></div></div>'
            f'<p><a href="{rel}universities/index.html">大学の一覧から探す</a></p>'
            + script(rel, "myteam.js"))
    write(data, "my-team/", "マイチーム 登録した大学の結果をまとめて見る", body,
          "登録した大学の直近の試合結果と順位を、競技をまたいでまとめて確認できます。")


# ---------------------------------------------------------------- top

def _latest_articles(n):
    try:
        import generate_articles
    except ImportError:
        return []
    fn = getattr(generate_articles, "latest", None)
    return list(fn(n)) if fn else []


def _article_card(a):
    """latest() の1件（title と、url / path / slug のいずれか）。"""
    url = a.get("url") or a.get("path") or f'articles/{a["slug"]}/'
    if not url.startswith("http"):
        url = url.lstrip("/")
        if url.endswith("/"):
            url += "index.html"
    desc = a.get("summary") or a.get("desc") or ""
    return (f'<div class="digest-card"><h3><a href="{escape(url)}">{escape(a["title"])}</a></h3>'
            + (f'<p class="note">{escape(desc)}</p>' if desc else "") + "</div>")


def build_root(data):
    from . import home_design
    home_design.build_root(data)

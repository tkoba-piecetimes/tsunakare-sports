# -*- coding: utf-8 -*-
"""大学ごとの体育会ページと一覧、マイチーム用の JSON。"""
import json
from collections import Counter
from html import escape

from config import SITE_BASE, SPORTS, today_jst

from . import pages, store

RELATED = 12


def is_thin(u):
    """掲載が1競技・1大会の大学は、ページは作るが sitemap に載せない。"""
    return len({e["sport"] for e in u["entries"]}) == 1 and len({e["comp"].path for e in u["entries"]}) <= 1


def recent_matches(u, n=5):
    """日付のある結果のうち、いちばん新しい年度の n 件。"""
    dated = [(c, m) for c, m in u["matches"]
             if m["status"] == "played" and m.get("date") and m["home_score"] is not None]
    if not dated:
        return None, []
    year = max(c.year for c, _ in dated)
    items = sorted(((c, m) for c, m in dated if c.year == year),
                   key=lambda x: (x[1]["date"], (x[1].get("time") or "").zfill(5)), reverse=True)[:n]
    return year, [{"sport": c.sport, "comp": c, "date": m["date"], "time": m.get("time") or "", "m": m}
                  for c, m in items]


def next_matches(u, today, n=3):
    """今日以降の予定。近い順に n 件。"""
    items = sorted(((c, m) for c, m in u["matches"]
                    if m["status"] == "scheduled" and m.get("date") and m["date"] >= today),
                   key=lambda x: (x[1]["date"], (x[1].get("time") or "").zfill(5)))[:n]
    return [{"sport": c.sport, "comp": c, "date": m["date"], "time": m.get("time") or "", "m": m}
            for c, m in items]


def rank_label(e):
    if e["rank"] is None:
        return "記載なし"
    return f'{e["rank"]}位' + ("（参考）" if e["reference"] else "※" if e["inferred"] else "")


def sorted_entries(data, u):
    order = {k: i for i, k in enumerate(data.sports)}
    return sorted(u["entries"], key=lambda e: (order[e["sport"]], e["gender"] != "男子", e["gender"],
                                               -e["comp"].year, -store.season_order(e["comp"].meta),
                                               e["comp"].meta.get("order", 0)))


def related_unis(data, name, members):
    count = Counter()
    for path in {e["comp"].path for e in data.unis[name]["entries"]}:
        count.update(members[path])
    count.pop(name, None)
    return sorted(count, key=lambda n: (-count[n], data.unis[n]["slug"]))[:RELATED]


def band():
    url = ("https://shukatsu.tunakare.jp/register?utm_source=sports_university&utm_medium=cta"
           "&utm_campaign=shukatsu_band")
    pos = "shukatsu_band_university"
    return (f'<aside class="cta-band" data-cta="cv_shukatsu_click" data-position="{pos}" aria-label="PR 就活相談のご案内">'
            '<p class="cta-band-head"><span class="pr-badge">PR</span>就活の進め方を相談できます</p>'
            '<p>45分・オンライン・無料。部活に入っていない方も相談できます。</p>'
            f'<p class="more"><a class="cta" href="{escape(url)}" rel="noopener sponsored" '
            f"onclick=\"window.gtag&&gtag('event','cv_shukatsu_click',{{position:'{pos}'}})\">無料で就活相談する</a></p></aside>")


def past_details(count, inner):
    """前の年度をたたんでおく。"""
    return f'<details class="past-years"><summary>過去の年度（{count}件）</summary>{inner}</details>'


def sport_table(data, sport, es, heading, rel):
    """1競技の成績の表。狭い画面では CSS で1行ずつのカードにするため、表の役割を role で保つ。"""
    def cell(cls, label, value, extra=""):
        return f'<td role="cell" class="{cls}{extra}" data-label="{label}">{value}</td>'

    rows = ""
    for e in es:
        gender = data.gender_label(sport, e["gender"])
        rows += ('<tr role="row">'
                 + cell("c-gender", "男女", escape(gender or "—"), "" if gender else " is-blank")
                 + cell("c-name", "大会", f'<a href="{rel}{e["comp"].url}">{escape(e["label"])}</a>')
                 + cell("c-year", "年度", f'{e["comp"].year}年度')
                 + cell("rank c-rank", "順位", rank_label(e), "" if e["rank"] is not None else " is-none")
                 + cell("c-record", heading, escape(e["record"]))
                 + "</tr>")
    head = "".join(f'<th role="columnheader" scope="col">{t}</th>' for t in ("男女", "大会", "年度", "順位", heading))
    return ('<div class="tbl"><table class="uni-table" role="table">'
            f'<thead role="rowgroup"><tr role="row">{head}</tr></thead>'
            f'<tbody role="rowgroup">{rows}</tbody></table></div>')


def sport_section(data, u, sport, es, rel):
    latest = {}   # 男女で最新の年度が違うことがあるため、男女ごとに見る
    for e in es:
        latest[e["gender"]] = max(e["comp"].year, latest.get(e["gender"], 0))
    now = [e for e in es if e["comp"].year == latest[e["gender"]]]
    past = sorted((e for e in es if e["comp"].year != latest[e["gender"]]), key=lambda e: -e["comp"].year)
    heading = "勝敗" if all(e["comp"].kind == "league" for e in es) else "勝敗・得点・記録"
    links = " ".join(
        f'<a href="{rel}{href}">{escape(data.sport_name(sport))}'
        f'{(" " + data.gender_label(sport, g)).rstrip() if g else ""}の大学ページ</a>'
        for (s, g), href in sorted(u["pages"].items()) if s == sport)
    note = ('<p class="note">※を付けた順位は、公式の最終順位表に載っていないため、勝敗などから編集部が推定した順位です。</p>'
            if any(e["inferred"] for e in es) else "")
    if any(e["reference"] and e["rank"] is not None for e in es):
        note += ('<p class="note">（参考）を付けた順位は、公式サイトの試合結果から編集部が集計したものです。'
                 '確定した順位は連盟の公式サイトでご確認ください。</p>')
    table = sport_table(data, sport, now, heading, rel)
    if past:
        table += past_details(len(past), sport_table(data, sport, past, heading, rel))
    return (f'<section class="uni-sport" id="sport-{sport}" data-c="{sport}"><h2 class="sport-head"><span class="icon-tile">'
            f'{data.gs.icon(data.gs.SPORT_ICONS.get(sport, "trophy"))}</span>{escape(data.sport_name(sport))}</h2>'
            f'{table}{note}<p class="link-row">{links}</p></section>')


def sport_jump(data, sports):
    """競技の欄へ飛ぶ入口。1競技の大学では出さない。"""
    if len(sports) < 2:
        return ""
    links = "".join(
        f'<a class="sport-tag" data-c="{k}" href="#sport-{k}">'
        f'{data.gs.icon(data.gs.SPORT_ICONS.get(k, "trophy"))}{escape(data.sport_name(k))}</a>' for k in sports)
    return f'<section><h2>競技から見る</h2><nav class="sport-jump" aria-label="競技の欄へ移動">{links}</nav></section>'


def firsts_section(data, firsts):
    """公式順位が1位の大会。最新年度の分を見せ、前の年度はたたむ。"""
    def items(es):
        return "<ul>" + "".join(
            f'<li>{escape(data.sport_name(e["sport"]))} '
            f'{"" if e["gender"] in e["label"] else escape(data.gender_label(e["sport"], e["gender"])) + " "}'
            f'{escape(e["label"])}（{e["comp"].year}年度）</li>'
            for e in es) + "</ul>"

    latest = max(e["comp"].year for e in firsts)
    now = [e for e in firsts if e["comp"].year == latest]
    past = sorted((e for e in firsts if e["comp"].year != latest), key=lambda e: -e["comp"].year)
    return (f'<section><h2>公式順位が1位の大会（{len(firsts)}件）</h2>'
            '<p class="note">それぞれの部・リーグ・区分の中の順位です。</p>'
            + items(now) + (past_details(len(past), items(past)) if past else "") + "</section>")


def build_page(data, name, u, members, today=None):
    rel = "../../"
    today = today or today_jst().isoformat()
    entries = sorted_entries(data, u)
    sports = list(dict.fromkeys(e["sport"] for e in entries))
    firsts = [e for e in entries if e["rank"] == 1 and not e["inferred"] and not e["reference"]
              and "予選" not in e["label"]]
    body = (f'<h1>{escape(name)} 体育会の成績</h1>'
            f'<p class="lead">当サイトに掲載している{len(sports)}競技の順位と勝敗を、年度ごとにまとめています。</p>'
            '<p class="note">この一覧は当サイトに掲載している競技の範囲で、大学の全運動部ではありません。</p>'
            f'<p><button type="button" class="cta" data-myteam="{u["slug"]}" data-root="{rel}" hidden>'
            'マイチームに登録する</button> <span class="note" data-myteam-status role="status"></span></p>')
    panels = ""
    upcoming = next_matches(u, today)
    if upcoming:
        panels += '<section><h2>次の試合</h2>' + pages.result_list(data, upcoming, rel) + "</section>"
    year, recent = recent_matches(u)
    if recent:
        panels += f'<section><h2>直近の試合結果（{year}年度）</h2>' + pages.result_list(data, recent, rel) + "</section>"
    if panels:
        body += f'<div class="uni-now">{panels}</div>'
    body += f'<!--versus:{u["slug"]}-->'
    body += sport_jump(data, sports)
    for sport in sports:
        body += sport_section(data, u, sport, [e for e in entries if e["sport"] == sport], rel)
    if firsts:
        body += firsts_section(data, firsts)
    others = related_unis(data, name, members)
    if others:
        body += ('<section><h2>同じ大会に出ている大学</h2><ul class="team-list">'
                 + "".join(f"<li>{data.uni_link(rel, n)}</li>" for n in others) + "</ul></section>")
    body += band() + pages.script(rel, "myteam.js")
    path = f'universities/{u["slug"]}/'
    crumbs = [("index.html", "トップ"), ("universities/index.html", "大学")]
    ld = {"@context": "https://schema.org", "@type": "BreadcrumbList", "itemListElement": [
        {"@type": "ListItem", "position": i + 1, "name": n, "item": SITE_BASE + p}
        for i, (n, p) in enumerate([("トップ", ""), ("大学", "universities/"), (f"{name} 体育会の成績", path)])]}
    head = ('<script type="application/ld+json">' + json.dumps(ld, ensure_ascii=False).replace("<", "\\u003c")
            + "</script>\n")
    pages.write(data, path, f"{name} 体育会の成績", body,
                f"{name}の体育会の順位と勝敗を、掲載している{len(sports)}競技について年度ごとにまとめています。",
                crumbs=crumbs, extra_head=head)
    if is_thin(u):
        data.gs._sitemap.remove(path)


def write_json(data, name, u):
    rows = [{"sport": data.sport_name(e["sport"]), "gender": data.gender_label(e["sport"], e["gender"]) or "—",
             "comp": e["label"],
             "year": e["comp"].year, "rank": rank_label(e), "record": e["record"],
             "href": e["comp"].url} for e in sorted_entries(data, u)]
    year, recent = recent_matches(u)
    results = [{"date": data.gs.date_jp(x["date"]), "sport": data.sport_name(x["sport"]), "comp": x["comp"].name,
                "text": f'{store.team_display(x["m"]["home"])} {x["m"]["home_score"]} - {x["m"]["away_score"]}'
                        f'{data.gs.pk_text(x["m"])} {store.team_display(x["m"]["away"])}',
                "href": data.match_url(x["comp"], x["m"]) or ""} for x in recent]
    (data.gs.SITE / "data" / "universities" / f'{u["slug"]}.json').write_text(
        json.dumps({"name": name, "slug": u["slug"], "rows": rows, "recent": results, "recentYear": year},
                   ensure_ascii=False, separators=(",", ":")), encoding="utf-8")


def build_index(data):
    rel = "../"
    ordered = sorted(data.unis.items(), key=lambda kv: kv[1]["slug"])
    options = "".join(f'<option value="{k}">{escape(data.sport_name(k))}</option>' for k in data.sports)
    items = ""
    for name, u in ordered:
        sports = [k for k in data.sports if any(e["sport"] == k for e in u["entries"])]
        items += (f'<li data-name="{escape(name)}" data-sports="{" ".join(sports)}">{data.uni_link(rel, name)}'
                  f'<span class="note">（{len(sports)}競技）</span></li>')
    body = ('<h1>大学を探す</h1>'
            f'<p class="lead">{len(ordered)}の大学・チームを掲載しています（大学名のローマ字順）。大学名から体育会の成績に進めます。</p>'
            '<div class="filters" data-filter="uni-list" hidden>'
            '<label>大学名 <input type="search" data-text="name" placeholder="例: 早稲田"></label>'
            f'<label>競技 <select data-key="sports"><option value="">すべて</option>{options}</select></label>'
            '<p class="note" data-count aria-live="polite"></p></div>'
            f'<ul class="team-list" id="uni-list">{items}</ul>'
            '<p class="note">学部のチームや大学院のチームは、大学とは別に掲載しています。合同チーム・混成チームのページはありません。</p>'
            + pages.script(rel, "hub.js"))
    pages.write(data, "universities/", "大学を探す 体育会の成績の一覧", body,
                "大学名や競技から、大学ごとの体育会の順位と勝敗を探せます。")


def build(data):
    out = data.gs.SITE / "data" / "universities"
    out.mkdir(parents=True, exist_ok=True)
    members = {}
    for name, u in data.unis.items():
        for e in u["entries"]:
            members.setdefault(e["comp"].path, set()).add(name)
    # 試合にだけ名前がある大学はページの対象にしない
    data.unis = {n: u for n, u in data.unis.items() if u["entries"]}
    for name, u in sorted(data.unis.items()):
        build_page(data, name, u, members)
        write_json(data, name, u)
    (data.gs.SITE / "data" / "universities.json").write_text(
        json.dumps([{"slug": u["slug"], "name": n} for n, u in
                    sorted(data.unis.items(), key=lambda kv: kv[1]["slug"])],
                   ensure_ascii=False, separators=(",", ":")), encoding="utf-8")
    build_index(data)

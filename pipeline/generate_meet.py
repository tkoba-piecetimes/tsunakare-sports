# -*- coding: utf-8 -*-
"""大会型の競技（陸上競技）のページ生成。generate_site.py から呼ばれる。

URL構造（<sport> = track）:
  site/<sport>/index.html                 競技トップ（大会一覧・最新の上位校）
  site/<sport>/<meet-code>/index.html     大会ページ（男子・女子・部別の対校得点表）
  site/<sport>/teams/index.html           大学一覧
  site/<sport>/teams/<slug>/index.html    大学ページ（大会別の順位と得点。末尾に就活相談の帯）
データ: data/<sport>/meets/<code>/ meta.json tables.json teams.json
"""
import json
from datetime import date
from html import escape

from config import SITE_NAME, SPORTS
from team_slugs import slug_for

gs = None  # generate_site モジュール（bind() で渡す。共通部品を使うため）


def bind(module):
    global gs
    gs = module


# ---------------------------------------------------------------- data

def load_meets(sport):
    meets = []
    root = gs.DATA / sport / "meets"
    if not root.exists():
        return meets
    for d in root.iterdir():
        if not (d / "meta.json").exists():
            continue
        m = {n: json.loads((d / f"{n}.json").read_text(encoding="utf-8")) for n in ("meta", "tables", "teams")}
        m["code"] = d.name
        meets.append(m)
    return meets


def sort_meets(sport, meets):
    groups = SPORTS[sport]["groups"]
    meets.sort(key=lambda m: (-m["meta"]["year"], groups.index(m["meta"]["group"]), m["meta"]["order"]))
    return meets


def team_slug(name):
    if name.endswith("大学院"):
        return slug_for(name[:-3]) + "-grad"
    return slug_for(name)


def build_registry(meets):
    """大学名 → {name, slug, entries:[(meet, table, row)]}。男女・複数大会をまたいで1大学1ページ。"""
    reg = {}
    for m in meets:
        for t in m["tables"]:
            for r in t["rows"]:
                e = reg.setdefault(r["team"], {"name": r["team"], "entries": []})
                e["entries"].append((m, t, r))
    used = {}
    for name in sorted(reg):
        slug = team_slug(name)
        base, n = slug, 2
        while slug in used:
            slug = f"{base}-{n}"
            n += 1
        used[slug] = name
        reg[name]["slug"] = slug
    return reg


# ---------------------------------------------------------------- text helpers

def fmt_pts(v):
    if v is None:
        return "—"
    if isinstance(v, int) or v == int(v):
        return str(int(v))
    return f"{v:.2f}".rstrip("0").rstrip(".")


def date_range_jp(meta):
    s, e = meta.get("date_start"), meta.get("date_end")
    if not s:
        return "期日の記載なし"
    if s == e or not e:
        return gs.date_jp(s)
    ds, de = date.fromisoformat(s), date.fromisoformat(e)
    tail = (f"{de.month}月{de.day}日（{gs.WEEKDAYS_JP[de.weekday()]}）" if de.month != ds.month
            else f"{de.day}日（{gs.WEEKDAYS_JP[de.weekday()]}）")
    return gs.date_jp(s) + "〜" + tail


def meet_title(meta):
    return f'{meta["name"]}（{meta["short"]}）' if meta["short"] not in meta["name"] else meta["name"]


def result_cell(meta, row):
    if meta["form"] == "ekiden":
        return row.get("record") or "—"
    return f'{fmt_pts(row["points"])}点'


def source_list(meta):
    out = [(meta["federation"] + " 公式サイト", meta["federation_url"])]
    if meta["form"] == "ekiden":
        out.append(("総合成績ページ", meta["source_urls"][0]))
    else:
        out.append(("対校得点ページ", meta["source_urls"][0]))
    out.append(("大会情報ページ", meta["source_urls"][1]))
    return out


def source_block(meta):
    links = "".join(f'<li><a href="{escape(u)}" rel="noopener" target="_blank">{escape(l)}</a></li>'
                    for l, u in source_list(meta))
    what = ("チームの順位と総合記録" if meta["form"] == "ekiden" else "大学別の対校得点（総合得点と順位）")
    return ('<section><h2>データの出所</h2>'
            f'<p>{what}は、{escape(meta["federation"])}の公式サイトに掲載されている{meta["year"]}年度の'
            f'「{escape(meta["name"])}」の公開情報をもとにしています（情報更新日: {escape(meta["fetched_at"][:10])}）。</p>'
            f'<ul>{links}</ul></section>')


def meet_notes(meta):
    notes = []
    if meta["form"] == "ekiden":
        notes.append("オープン参加の学連選抜チームなど、順位の付かないチームは掲載していません。"
                     if meta.get("open_teams_excluded") else "")
    else:
        notes.append("同じ得点の大学は、公式の表のとおり同じ順位で表示しています。")
    if meta.get("note"):
        notes.append(meta["note"])
    if meta.get("grad_divisions"):
        notes.append("、".join(meta["grad_divisions"]) + "は大学院のチームの部です（公式の表では「筑波大院」のように表記され、"
                     "ここでは「筑波大学大学院」のように表記しています）。")
    notes.append("大学名は、公式の表の略称（例: 順大・早大）を正式名称に直して表記しています。")
    return "".join(f'<p class="note">{escape(n)}</p>' for n in notes if n)


# ---------------------------------------------------------------- tables

def team_link(reg, rel, name):
    e = reg.get(name)
    return f'<a href="{rel}teams/{e["slug"]}/index.html">{escape(name)}</a>' if e else escape(name)


def score_table(meta, table, reg, rel):
    if meta["form"] == "ekiden":
        rows = "".join(
            f'<tr><td class="rank">{r["rank"]}</td><td>{team_link(reg, rel, r["team"])}</td>'
            f'<td class="score">{escape(r["record"] or "—")}</td></tr>' for r in table["rows"])
        return ('<div class="tbl"><table><thead><tr><th>順位</th><th>大学</th><th>総合記録</th></tr></thead>'
                f'<tbody>{rows}</tbody></table></div>')
    kinds = table["part_kinds"]
    head = "<th>順位</th><th>大学</th><th>合計得点</th>" + "".join(f"<th>{k}</th>" for k in kinds)
    rows = ""
    for r in table["rows"]:
        rows += (f'<tr><td class="rank">{r["rank"]}</td><td>{team_link(reg, rel, r["team"])}</td>'
                 f'<td class="score">{fmt_pts(r["points"])}</td>'
                 + "".join(f'<td>{fmt_pts(r["parts"].get(k))}</td>' for k in kinds) + "</tr>")
    return f'<div class="tbl"><table><thead><tr>{head}</tr></thead><tbody>{rows}</tbody></table></div>'


def event_table(table, reg, rel):
    """種目別の得点（種目名と点数だけ。個人名は含まない）。"""
    events = []
    for r in table["rows"]:
        for ev in r["events"]:
            if ev not in events:
                events.append(ev)
    if not events:
        return ""
    head = "<th>大学</th>" + "".join(f"<th>{escape(e)}</th>" for e in events)
    rows = "".join(
        f'<tr><td>{team_link(reg, rel, r["team"])}</td>'
        + "".join(f'<td>{fmt_pts(r["events"].get(e))}</td>' if e in r["events"] else "<td></td>" for e in events)
        + "</tr>" for r in table["rows"] if r["events"])
    return ('<details class="events"><summary>種目別の得点を見る</summary>'
            f'<div class="tbl"><table><thead><tr>{head}</tr></thead><tbody>{rows}</tbody></table></div></details>')


# ---------------------------------------------------------------- navigation

def track_subnav(sport, rel, label="大学" + "陸上競技"):
    links = (f'<a href="{rel}index.html">大会一覧</a><a href="{rel}teams/index.html">大学一覧</a>')
    return ('<div class="league-nav"><div class="league-nav-inner">'
            f'<span class="league-name">{escape(label)}</span>{links}</div></div>')


def meet_subnav(meta, table_ids, rel_sport):
    links = f'<a href="{rel_sport}index.html">大会一覧</a>'
    links += "".join(f'<a href="#{i}">{escape(l)}</a>' for i, l in table_ids)
    return ('<div class="league-nav"><div class="league-nav-inner">'
            f'<span class="league-name">{escape(meta["label"])}</span>{links}</div></div>')


def footer_note(sport):
    return "対校得点・順位は各連盟の公式サイトの公開情報をもとに毎日更新しています。掲載内容の確定情報は、各連盟の公式サイトでご確認ください。"


# ---------------------------------------------------------------- builders

def jsonld_meet(sp, meta):
    data = {"@context": "https://schema.org", "@type": "SportsEvent", "name": meta["name"],
            "sport": sp["schema_sport"]}
    if meta.get("date_start"):
        data["startDate"] = meta["date_start"]
        data["endDate"] = meta.get("date_end") or meta["date_start"]
    if meta.get("venue"):
        data["location"] = {"@type": "Place", "name": meta["venue"]}
    return '<script type="application/ld+json">' + json.dumps(data, ensure_ascii=False) + "</script>"


def build_meet(sport, meet, reg):
    sp = SPORTS[sport]
    meta, tables, code = meet["meta"], meet["tables"], meet["code"]
    base = f"{sport}/{code}/"
    crumbs = [("index.html", "トップ"), (f"{sport}/index.html", f"大学{sp['name']}")]
    ids = [(f"t-{t['id']}", t["label"]) for t in tables]
    title_name = meet_title(meta)
    body = f'<h1>{escape(title_name)} {meta["year"]}年度の対校得点・順位</h1>' if meta["form"] != "ekiden" else \
        f'<h1>{escape(title_name)} {meta["year"]}年度のチーム成績</h1>'
    what = "チームの順位と総合記録" if meta["form"] == "ekiden" else "男女・部別の大学ごとの対校得点（総合得点と順位）"
    info = f'期日は{date_range_jp(meta)}、会場は{escape(meta["venue"])}です。' if meta.get("venue") else \
        f'期日は{date_range_jp(meta)}です。'
    if meta["form"] == "ekiden" and meta.get("course"):
        info += f'コースは{escape(meta["course"])}です。'
    body += (f'<p class="lead">{escape(meta["federation"])}が公表している{what}です。{info}'
             f'{len(meet["teams"])}校を掲載しています。</p>')
    for t in tables:
        n = len(t["rows"])
        body += f'<section id="t-{t["id"]}"><h2>{escape(t["label"])}（{n}校）</h2>'
        body += score_table(meta, t, reg, "../")
        body += event_table(t, reg, "../")
        body += "</section>"
    body += f'<section><h2>表の見方</h2>{meet_notes(meta)}</section>'
    body += source_block(meta)
    desc = (f'{meta["name"]}（{meta["year"]}年度）の' +
            ("チーム成績（順位・総合記録）" if meta["form"] == "ekiden" else "男女・部別の対校得点と順位") +
            f'。出典: {meta["federation"]}。')
    gs.write_page(base, gs.page(
        base, f'{meta["label"]} {"チーム成績" if meta["form"] == "ekiden" else "対校得点・順位"} | {SITE_NAME}', body,
        sport=sport, desc=desc, subnav=meet_subnav(meta, ids, "../"), crumbs=crumbs,
        sources=source_list(meta)[:1], extra_head=jsonld_meet(sp, meta) + "\n",
        footer_text=footer_note(sport)))


def build_teams(sport, meets, reg):
    sp = SPORTS[sport]
    crumbs = [("index.html", "トップ"), (f"{sport}/index.html", f"大学{sp['name']}")]
    for name, e in reg.items():
        path = f"{sport}/teams/{e['slug']}/"
        entries = sorted(e["entries"], key=lambda x: (-x[0]["meta"]["year"],
                                                      sp["groups"].index(x[0]["meta"]["group"]),
                                                      x[0]["meta"]["order"], x[1]["gender"] != "男子", x[1]["division"]))
        rows, feds, first = "", [], None
        for m, t, r in entries:
            mt = m["meta"]
            rows += (f'<tr><td>{mt["year"]}</td><td><a href="../../{m["code"]}/index.html">{escape(mt["short"])}</a></td>'
                     f'<td>{escape(t["label"])}</td><td class="rank">{r["rank"]}位</td>'
                     f'<td class="score">{escape(result_cell(mt, r))}</td></tr>')
            if (mt["federation"], mt["federation_url"]) not in feds:
                feds.append((mt["federation"], mt["federation_url"]))
            if first is None:
                first = (m, t, r)
        n_meets = len({m["code"] for m, _, _ in entries})
        body = f'<h1>{escape(name)} 陸上競技 大会別の順位・対校得点</h1>'
        body += (f'<p class="lead">{escape(name)}の陸上競技部が、日本インカレ・関東インカレ・関西インカレ・全日本大学女子駅伝の'
                 f'公式の表に載っている大会ごとの順位と得点です。{n_meets}大会・{len(entries)}件を掲載しています。</p>')
        body += ('<section><h2>大会ごとの成績</h2><div class="tbl"><table><thead><tr><th>年度</th><th>大会</th>'
                 '<th>区分</th><th>順位</th><th>得点・記録</th></tr></thead><tbody>' + rows
                 + '</tbody></table></div><p class="note">大会名から、その大会の全校の表に進めます。'
                 '区分は公式の表の男女・部です。</p></section>')
        body += ('<section><h2>データの出所</h2><p>各連盟の公式サイトに掲載されている対校得点・総合成績をもとにしています。</p><ul>'
                 + "".join(f'<li><a href="{escape(u)}" rel="noopener" target="_blank">{escape(n)} 公式サイト</a></li>'
                           for n, u in feds) + '</ul></section>')
        body += gs.shukatsu_band(sport)
        gs.write_page(path, gs.page(
            path, f"{name} 陸上競技 大会別の順位・対校得点 | {SITE_NAME}", body, sport=sport,
            desc=f"{name}の陸上競技部の大会別の順位と対校得点（日本インカレ・関東インカレ・関西インカレなど）。{n_meets}大会を掲載。",
            subnav=track_subnav(sport, "../../"), crumbs=crumbs + [(f"{sport}/teams/index.html", "大学一覧")],
            sources=[(n, u) for n, u in feds][:1], footer_text=footer_note(sport)))
    # 大学一覧
    items = "".join(
        f'<li><a href="{e["slug"]}/index.html">{escape(n)}</a>'
        f'<span class="note">（{len({m["code"] for m, _, _ in e["entries"]})}大会）</span></li>'
        for n, e in sorted(reg.items(), key=lambda kv: kv[1]["slug"]))
    body = (f'<h1>大学陸上競技 掲載校一覧</h1><p class="lead">{len(reg)}校。大学名から、大会ごとの順位と対校得点のページに進めます。</p>'
            f'<ul class="team-list">{items}</ul>')
    path = f"{sport}/teams/"
    gs.write_page(path, gs.page(path, f"大学陸上競技 掲載校一覧 | {SITE_NAME}", body, sport=sport,
                                desc=f"陸上競技の対校得点に載っている{len(reg)}校の一覧。",
                                subnav=track_subnav(sport, "../"), crumbs=crumbs, footer_text=footer_note(sport)))
    return len(reg)


def build_sport(sport, meets, reg):
    sp = SPORTS[sport]
    latest_year = max(m["meta"]["year"] for m in meets)
    n_tables = sum(len(m["tables"]) for m in meets)
    body = (f'<div class="hero"><p class="hero-kicker">{escape(sp["kicker"])}</p>'
            f'<h1>大学{escape(sp["name"])}の対校得点・順位を、大会ごとに毎日更新</h1>'
            f'<p class="hero-sub">日本インカレ・関東インカレ・関西インカレの男女・部別の対校得点と、'
            f'全日本大学女子駅伝のチーム成績。全{len(meets)}大会・{len(reg)}校・{n_tables}の表を掲載。</p></div>')
    # 最新年度の上位3校
    latest = [m for m in meets if m["meta"]["year"] == latest_year]
    rows = ""
    for m in latest:
        for t in m["tables"]:
            top = [r for r in t["rows"] if r["rank"] <= 3]
            cells = "、".join(f'{r["rank"]}位 {team_link(reg, "", r["team"])}（{escape(result_cell(m["meta"], r))}）'
                              for r in top)
            rows += (f'<tr><td><a href="{m["code"]}/index.html">{escape(m["meta"]["short"])}</a></td>'
                     f'<td>{escape(t["label"])}</td><td class="wrap">{cells}</td></tr>')
    body += (f'<section><h2>{latest_year}年度の上位校</h2><div class="tbl"><table><thead><tr><th>大会</th><th>区分</th>'
             f'<th>上位3位（同順位は併記）</th></tr></thead><tbody>{rows}</tbody></table></div></section>')
    for grp in sp["groups"]:
        gl = [m for m in meets if m["meta"]["group"] == grp]
        if not gl:
            continue
        body += f'<section><h2>{escape(grp)}の大会</h2><div class="digest">'
        for m in gl:
            mt = m["meta"]
            body += (f'<div class="digest-card"><h3><a href="{m["code"]}/index.html">{escape(mt["label"])}</a></h3>'
                     f'<p class="note">{escape(mt["name"])}</p>'
                     f'<p class="cat-line"><span class="cat">{escape(date_range_jp(mt))}</span> '
                     f'<span class="cat">{len(m["teams"])}校</span></p></div>')
        body += "</div></section>"
    fed = {}
    for m in meets:
        fed[m["meta"]["federation"]] = m["meta"]["federation_url"]
    body += ('<section><h2>データの出所</h2><ul>' + "".join(
        f'<li><a href="{escape(u)}" rel="noopener" target="_blank">{escape(n)}</a></li>'
        for n, u in fed.items()) + '</ul></section>')
    path = sport + "/"
    gs.write_page(path, gs.page(
        path, f"大学{sp['name']}の対校得点・順位表 | {SITE_NAME}", body, sport=sport,
        desc="日本インカレ・関東インカレ・関西インカレの男女・部別の対校得点と、全日本大学女子駅伝のチーム成績を毎日更新。",
        subnav=track_subnav(sport, ""), crumbs=[("index.html", "トップ")],
        sources=[(n, u) for n, u in fed.items()], footer_text=footer_note(sport)))


def build_all(sport):
    meets = sort_meets(sport, load_meets(sport))
    if not meets:
        return None
    reg = build_registry(meets)
    for m in meets:
        build_meet(sport, m, reg)
    n_pages = build_teams(sport, meets, reg)
    build_sport(sport, meets, reg)
    return {"leagues": len(meets), "teams": len(reg), "matches": 0, "form": "meet", "team_pages": n_pages}

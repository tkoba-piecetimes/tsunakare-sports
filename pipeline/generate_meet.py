# -*- coding: utf-8 -*-
"""大会型の競技（陸上競技・水泳・ゴルフ）のページ生成。generate_site.py から呼ばれる。

文言は config.py / pipeline/sports/<sport>/sport_config.py の meet_text から読む（競技ごとに書く）。

URL構造（<sport> = track など）:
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
from mania_names import is_joint
from search_names import meet_label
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
                if m["meta"].get("mania_url") and is_joint(r["team"]):
                    continue  # 合同チーム・混成クルーは大学ごとのページを作らない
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

def tx(sport, key, default=None):
    """競技ごとの文言（meet_text）を返す。"""
    mt = SPORTS[sport]["meet_text"]
    return mt[key] if default is None else mt.get(key, default)


def has_points(tables):
    return any(r["points"] is not None for t in tables for r in t["rows"])


def name_year(meta):
    """大会名に年（度）が入っていなければ（2026年度）を足す。"""
    n = meta["name"]
    return n if ("年度" in n or str(meta["year"]) in n) else f'{n}（{meta["year"]}年度）'


def uniq_shorts(metas):
    out = []
    for mt in metas:
        if mt["short"] not in out:
            out.append(mt["short"])
    return "・".join(out)

def fmt_pts(v):
    if v is None:
        return "—"
    if isinstance(v, int) or v == int(v):
        return str(int(v))
    return f"{v:.2f}".rstrip("0").rstrip(".")


def date_range_jp(meta):
    s, e = meta.get("date_start"), meta.get("date_end")
    if not s:
        return ""
    if s == e or not e:
        return gs.date_jp(s)
    ds, de = date.fromisoformat(s), date.fromisoformat(e)
    tail = (f"{de.month}月{de.day}日（{gs.WEEKDAYS_JP[de.weekday()]}）" if de.month != ds.month
            else f"{de.day}日（{gs.WEEKDAYS_JP[de.weekday()]}）")
    return gs.date_jp(s) + "〜" + tail


def meet_title(meta):
    return f'{meta["name"]}（{meta["short"]}）' if meta["short"] not in meta["name"] else meta["name"]


def result_cell(meta, row):
    if meta["form"] in ("ekiden", "record"):
        return row.get("record") or "—"
    if row["points"] is None:
        return ""
    return f'{fmt_pts(row["points"])}点'


def source_list(sport, meta):
    out = [(meta["federation"] + " 公式サイト", meta["federation_url"])]
    if meta.get("sources"):
        return out + [(x["label"], x["url"]) for x in meta["sources"]]
    u0 = meta["source_urls"][0]
    if meta["form"] == "ekiden":
        out.append(("総合成績ページ", u0))
    elif u0.lower().endswith(".pdf") and tx(sport, "source_label_pdf", ""):
        out.append((tx(sport, "source_label_pdf"), u0))
    else:
        out.append((tx(sport, "source_label"), u0))
    out.append((tx(sport, "info_label"), meta["source_urls"][1]))
    return out


def source_block(sport, meta, scored):
    links = "".join(f'<li><a href="{escape(u)}" rel="noopener" target="_blank">{escape(l)}</a></li>'
                    for l, u in source_list(sport, meta))
    what = ("チームの順位と総合記録" if meta["form"] == "ekiden"
            else tx(sport, "source_what") if scored else tx(sport, "source_what_ranked", tx(sport, "source_what")))
    n = meta["name"]
    yl = "" if ("年度" in n or str(meta["year"]) in n) else f'{meta["year"]}年度の'
    return ('<section><h2>データの出所</h2>'
            f'<p>{what}は、{escape(meta["federation"])}の公式サイトに掲載されている{yl}'
            f'「{escape(meta["name"])}」の公開情報をもとにしています（情報更新日: {escape(meta["fetched_at"][:10])}）。</p>'
            f'<ul>{links}</ul></section>')


def meet_notes(sport, meta, tables, scored):
    notes = []
    if meta["form"] == "ekiden":
        notes.append("オープン参加の学連選抜チームなど、順位の付かないチームは掲載していません。"
                     if meta.get("open_teams_excluded") else "")
    elif scored:
        notes.append(tx(sport, "tie_note"))
    if meta.get("note"):
        notes.append(meta["note"])
    if meta.get("grad_divisions"):
        notes.append("、".join(meta["grad_divisions"]) + "は大学院のチームの部です（公式の表では「筑波大院」のように表記され、"
                     "ここでは「筑波大学大学院」のように表記しています）。")
    if any(r.get("raw_team") not in (None, r["team"]) for t in tables for r in t["rows"]):
        notes.append(tx(sport, "abbr_note"))
    return "".join(f'<p class="note">{escape(n)}</p>' for n in notes if n)


# ---------------------------------------------------------------- tables

def team_link(reg, rel, name):
    e = reg.get(name)
    return f'<a href="{rel}teams/{e["slug"]}/index.html">{escape(name)}</a>' if e else escape(name)


def score_table(sport, meta, table, reg, rel):
    if meta["form"] in ("ekiden", "record"):
        rec_head = "総合記録" if meta["form"] == "ekiden" else tx(sport, "record_head")
        rows = "".join(
            f'<tr><td class="rank">{r["rank"]}</td><td>{team_link(reg, rel, r["team"])}</td>'
            f'<td class="score">{escape(r["record"] or "—")}</td></tr>' for r in table["rows"])
        return ('<div class="tbl"><table><thead><tr><th>順位</th><th>大学</th>'
                f'<th>{escape(rec_head)}</th></tr></thead>'
                f'<tbody>{rows}</tbody></table></div>')
    kinds = table["part_kinds"]
    scored = has_points([table])
    head = ("<th>順位</th><th>大学</th>" + (f'<th>{escape(tx(sport, "total_term"))}</th>' if scored else "")
            + "".join(f"<th>{k}</th>" for k in kinds))
    rows = ""
    for r in table["rows"]:
        rows += (f'<tr><td class="rank">{r["rank"]}</td><td>{team_link(reg, rel, r["team"])}</td>'
                 + (f'<td class="score">{fmt_pts(r["points"])}</td>' if scored else "")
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

def track_subnav(sport, rel):
    label = tx(sport, "nav_label")
    links = (f'<a href="{rel}index.html">大会一覧</a><a href="{rel}teams/index.html">大学一覧</a>')
    return ('<div class="league-nav"><div class="league-nav-inner">'
            f'<span class="league-name">{escape(label)}</span>{links}</div></div>')


def meet_subnav(meta, table_ids, rel_sport):
    links = f'<a href="{rel_sport}index.html">大会一覧</a>'
    links += "".join(f'<a href="#{i}">{escape(l)}</a>' for i, l in table_ids)
    return ('<div class="league-nav"><div class="league-nav-inner">'
            f'<span class="league-name">{escape(meta["label"])}</span>{links}</div></div>')


def footer_note(sport):
    return tx(sport, "footer")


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


def build_meet(sport, meet, reg, meets=()):
    sp = SPORTS[sport]
    meta, tables, code = meet["meta"], meet["tables"], meet["code"]
    base = f"{sport}/{code}/"
    crumbs = [("index.html", "トップ"), (f"{sport}/index.html", f"大学{sp['name']}")]
    ids = [(f"t-{t['id']}", t["label"]) for t in tables]
    title_name = meet_title(meta)
    scored = has_points(tables)
    ek = meta["form"] == "ekiden"
    mania = meta.get("mania_url")
    if ek:
        body = f'<h1>{escape(title_name)} {meta["year"]}年度のチーム成績</h1>'
        what = "チームの順位と総合記録"
    else:
        sfx = "" if scored else "_ranked"
        body = "<h1>" + escape(tx(sport, "h1_fmt").format(
            title=title_name, year=meta["year"], name_year=meet_label(sport, name_year(meta)) if sport == "golf" else name_year(meta),
            tail=tx(sport, "tail" + sfx, tx(sport, "tail")))) + "</h1>"
        what = tx(sport, "what" + sfx, tx(sport, "what"))
    body = gs.switch_html(sport, meet, meets, "", "../") + body
    parts = []
    if meta.get("date_start"):
        parts.append(f'期日は{date_range_jp(meta)}')
    if meta.get("venue"):
        parts.append(f'会場は{escape(meta["venue"])}')
    info = ("、".join(parts) + "です。") if parts else ""
    if ek and meta.get("course"):
        info += f'コースは{escape(meta["course"])}です。'
    body += (f'<p class="lead">{escape(meta["federation"])}が公表している{what}です。{info}'
             f'{len(meet["teams"])}校を掲載しています。</p>')
    for t in tables:
        n = len(t["rows"])
        body += f'<section id="t-{t["id"]}"><h2>{escape(t["label"])}（{n}校）</h2>'
        body += score_table(sport, meta, t, reg, "../")
        body += event_table(t, reg, "../")
        body += "</section>"
    body += f'<section><h2>表の見方</h2>{meet_notes(sport, meta, tables, scored)}</section>'
    if mania:
        body += (f'<p class="more">試合ごとの詳しい記録は<a href="{escape(mania)}" rel="noopener" target="_blank">'
                 f'{escape(meta["mania_name"])}</a>へ。</p>')
    body += source_block(sport, meta, scored)
    sfx = "" if scored else "_ranked"
    desc = (f'{name_year(meta)}の' +
            ("チーム成績（順位・総合記録）" if ek else tx(sport, "desc_what" + sfx, tx(sport, "desc_what"))) +
            f'。出典: {meta["federation"]}。')
    ttail = "チーム成績" if ek else tx(sport, "title_tail" + sfx, tx(sport, "title_tail"))
    gs.write_page(base, gs.page(
        base, f'{meet_label(sport, meta["label"])} {ttail} | {SITE_NAME}', body,
        sport=sport, desc=desc, subnav=meet_subnav(meta, ids, "../"), crumbs=crumbs,
        sources=source_list(sport, meta)[:1], extra_head=jsonld_meet(sp, meta) + "\n",
        footer_text=footer_note(sport), canonical=mania))


def build_teams(sport, meets, reg):
    sp = SPORTS[sport]
    crumbs = [("index.html", "トップ"), (f"{sport}/index.html", f"大学{sp['name']}")]
    for name, e in reg.items():
        path = f"{sport}/teams/{e['slug']}/"
        entries = sorted(e["entries"], key=lambda x: (-x[0]["meta"]["year"],
                                                      sp["groups"].index(x[0]["meta"]["group"]),
                                                      x[0]["meta"]["order"], x[1]["gender"] != "男子", x[1]["division"]))
        rows, feds, first = "", [], None
        show_res = any(result_cell(m["meta"], r) for m, t, r in entries)
        for m, t, r in entries:
            mt = m["meta"]
            rows += (f'<tr><td>{mt["year"]}</td><td><a href="../../{m["code"]}/index.html">{escape(mt["short"])}</a></td>'
                     f'<td>{escape(t["label"])}</td><td class="rank">{r["rank"]}位</td>'
                     + (f'<td class="score">{escape(result_cell(mt, r) or "—")}</td>' if show_res else "") + "</tr>")
            if (mt["federation"], mt["federation_url"]) not in feds:
                feds.append((mt["federation"], mt["federation_url"]))
            if first is None:
                first = (m, t, r)
        n_meets = len({m["code"] for m, _, _ in entries})
        kw = dict(name=name, suffix=sp["team_suffix"], n_meets=n_meets, n_entries=len(entries),
                  names=uniq_shorts([m["meta"] for m, _, _ in entries]))
        h1 = tx(sport, "team_h1").format(**kw)
        body = f'<div class="title-row"><h1>{escape(h1)}</h1><!--journey:reg--></div>'
        body += f'<p class="lead">{escape(tx(sport, "team_lead").format(**kw))}</p>'
        body += "<!--journey:next-->"   # 目印は hub/journey.py が置き換える
        res_head = f'<th>{escape(tx(sport, "team_result_head"))}</th>' if show_res else ""
        body += ('<section><h2>大会ごとの成績</h2><div class="tbl"><table><thead><tr><th>年度</th><th>大会</th>'
                 f'<th>区分</th><th>順位</th>{res_head}</tr></thead><tbody>' + rows
                 + '</tbody></table></div><p class="note">大会名から、その大会の全校の表に進めます。'
                 f'区分は公式の表の{tx(sport, "division_term")}です。</p></section><!--journey:team-->')
        body += (f'<section><h2>データの出所</h2><p>各連盟の公式サイトに掲載されている{tx(sport, "team_source_what")}をもとにしています。</p><ul>'
                 + "".join(f'<li><a href="{escape(u)}" rel="noopener" target="_blank">{escape(n)} 公式サイト</a></li>'
                           for n, u in feds) + '</ul></section>')
        body += gs.club_contact(path, "../../../")
        body += gs.shukatsu_band(sport, "../../../")
        gs.write_page(path, gs.page(
            path, f"{h1} | {SITE_NAME}", body, sport=sport,
            desc=tx(sport, "team_desc").format(**kw),
            subnav=track_subnav(sport, "../../"), crumbs=crumbs + [(f"{sport}/teams/index.html", "大学一覧")],
            sources=[(n, u) for n, u in feds][:1], footer_text=footer_note(sport)))
    # 大学一覧
    items = "".join(
        f'<li><a href="{e["slug"]}/index.html">{escape(n)}</a>'
        f'<span class="note">（{len({m["code"] for m, _, _ in e["entries"]})}大会）</span></li>'
        for n, e in sorted(reg.items(), key=lambda kv: kv[1]["slug"]))
    h1 = tx(sport, "teams_h1")
    body = (f'<h1>{escape(h1)}</h1><p class="lead">{escape(tx(sport, "teams_lead").format(n=len(reg)))}</p>'
            f'<ul class="team-list">{items}</ul>')
    path = f"{sport}/teams/"
    gs.write_page(path, gs.page(path, f"{h1} | {SITE_NAME}", body, sport=sport,
                                desc=tx(sport, "teams_desc").format(n=len(reg)),
                                subnav=track_subnav(sport, "../"), crumbs=crumbs, footer_text=footer_note(sport)))
    return len(reg)


def build_sport(sport, meets, reg):
    sp = SPORTS[sport]
    latest_year = max(m["meta"]["year"] for m in meets)
    n_tables = sum(len(m["tables"]) for m in meets)
    names = uniq_shorts([m["meta"] for m in meets])
    sub = tx(sport, "sport_sub").format(n_meets=len(meets), n_teams=len(reg), n_tables=n_tables, names=names)
    body = (f'<div class="hero sport-hero"><p class="hero-kicker">{escape(sp["kicker"])}</p>'
            f'<h1>{escape(tx(sport, "sport_h1"))}</h1>'
            f'<p class="hero-sub">{escape(sub)}</p></div>')
    # 最新年度の上位3校
    latest = [m for m in meets if m["meta"]["year"] == latest_year]
    rows = ""
    for m in latest:
        for t in m["tables"]:
            top = [r for r in t["rows"] if r["rank"] <= 3]
            cells = "、".join(f'{r["rank"]}位 {team_link(reg, "", r["team"])}'
                              + (f'（{escape(result_cell(m["meta"], r))}）' if result_cell(m["meta"], r) else "")
                              for r in top)
            rows += (f'<tr><td><a href="{m["code"]}/index.html">{escape(m["meta"]["short"])}</a></td>'
                     f'<td>{escape(t["label"])}</td><td class="wrap">{cells}</td></tr>')
    body += (f'<section><h2>{latest_year}年度の上位校</h2><div class="tbl"><table><thead><tr><th>大会</th><th>区分</th>'
             f'<th>上位3位（同順位は併記）</th></tr></thead><tbody>{rows}</tbody></table></div></section>')
    older = [x for m in meets for x in m["meta"].get("archive_links", [])]
    for grp in sp["groups"]:
        gl = [m for m in meets if m["meta"]["group"] == grp]
        if not gl:
            continue
        body += f'<section><h2>{escape(grp)}の大会</h2><div class="digest">'
        for m in gl:
            mt = m["meta"]
            body += (f'<div class="digest-card"><h3><a href="{m["code"]}/index.html">{escape(mt["label"])}</a></h3>'
                     f'<p class="note">{escape(mt["name"])}</p>'
                     f'<p class="cat-line">'
                     + (f'<span class="cat">{escape(date_range_jp(mt))}</span> ' if mt.get("date_start") else "") +
                     f'<span class="cat">{len(m["teams"])}校</span></p></div>')
        body += "</div></section>"
    if older:
        body += (f'<section><h2>過去の年度の記録</h2><p>ここに載せていない年度は、{escape(meets[0]["meta"]["mania_name"])}の'
                 '年度ごとのページで確認できます。</p><p class="cat-line">'
                 + " ".join(f'<a class="cat" href="{escape(u)}" rel="noopener" target="_blank">{escape(l)}</a>'
                            for l, u in older) + '</p></section>')
    fed = {}
    for m in meets:
        fed[m["meta"]["federation"]] = m["meta"]["federation_url"]
    body += ('<section><h2>データの出所</h2><ul>' + "".join(
        f'<li><a href="{escape(u)}" rel="noopener" target="_blank">{escape(n)}</a></li>'
        for n, u in fed.items()) + '</ul></section>')
    path = sport + "/"
    gs.write_page(path, gs.page(
        path, f"{tx(sport, 'sport_title')} | {SITE_NAME}", body, sport=sport,
        desc=tx(sport, "sport_desc").format(names=names),
        subnav=track_subnav(sport, ""), crumbs=[("index.html", "トップ")],
        sources=[(n, u) for n, u in fed.items()], footer_text=footer_note(sport)))


def build_all(sport):
    meets = sort_meets(sport, load_meets(sport))
    if not meets:
        return None
    reg = build_registry(meets)
    for m in meets:
        build_meet(sport, m, reg, meets)
    n_pages = build_teams(sport, meets, reg)
    build_sport(sport, meets, reg)
    return {"leagues": len(meets), "teams": len(reg), "matches": 0, "form": "meet", "team_pages": n_pages}

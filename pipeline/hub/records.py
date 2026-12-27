# -*- coding: utf-8 -*-
"""掲載している試合データから記録を集計する。

計算の関数は試合の辞書のリストを受け取り、年度をまたがない形で呼ぶ。
試合の辞書は matches.json の項目に gender と comp（大会コード）を足したもの。
"""
import re
from collections import defaultdict
from datetime import date
from html import escape

from config import SPORTS

SHOW = 5          # 一覧で出す件数
TIE_LIMIT = 10    # これより多い同点の記録は件数と一部の例を示す
NOTE = "当サイト掲載分の集計で、公式記録ではありません。"


# ---------------------------------------------------------------- compute

def scored(matches):
    return [m for m in matches
            if m.get("status") == "played" and m.get("home_score") is not None and m.get("away_score") is not None]


def periods(m):
    return m.get("quarters") or m.get("halves") or []


def is_unplayed_like(m):
    """不戦の扱いとみられる試合（区分ごとの得点があり、2つ目以降がすべて0）。"""
    p = periods(m)
    return len(p) > 1 and all(q[0] == 0 and q[1] == 0 for q in p[1:])


def consistent(m):
    """区分ごとの得点の合計が最終スコアと一致するか。"""
    p = periods(m)
    return (bool(p) and sum(q[0] for q in p) == m["home_score"]
            and sum(q[1] for q in p) == m["away_score"])


def _recent(ms):
    return sorted(ms, key=lambda m: (m.get("date") or "", (m.get("time") or "").zfill(5)), reverse=True)


def extreme(matches, key, pick):
    """勝敗のついた試合で key が最大/最小の (値, 該当の試合, 対象数)。"""
    ms = [m for m in scored(matches) if m["home_score"] != m["away_score"] and not is_unplayed_like(m)]
    if not ms:
        return None
    value = pick(key(m) for m in ms)
    return value, _recent([m for m in ms if key(m) == value]), len(ms)


def margin(m):
    return abs(m["home_score"] - m["away_score"])


def total(m):
    return m["home_score"] + m["away_score"]


def comebacks(matches, kind):
    """逆転した試合を差の大きい順に返す。kind: "q4" は第4クォーター開始時点、"half" は前半終了時点。

    返り値は ([(差, 勝った側, 負けていた時点の勝者の得点, 相手の得点, 試合)], 対象の試合数)。
    """
    out, n = [], 0
    for m in scored(matches):
        p = m.get("quarters") if kind == "q4" else m.get("halves")
        need = 4 if kind == "q4" else 2
        if not p or len(p) < need or is_unplayed_like(m) or not consistent(m):
            continue
        n += 1
        if m["home_score"] == m["away_score"]:
            continue
        cut = 3 if kind == "q4" else 1
        h, a = sum(q[0] for q in p[:cut]), sum(q[1] for q in p[:cut])
        home_won = m["home_score"] > m["away_score"]
        mine, other = (h, a) if home_won else (a, h)
        if other > mine:
            out.append((other - mine, m["home"] if home_won else m["away"], mine, other, m))
    out.sort(key=lambda x: (-x[0], x[4].get("date") or "", str(x[4].get("id"))))
    return out, n


def _clock(t):
    h, _, mm = (t or "").partition(":")
    return (int(h), mm) if h.isdigit() else None


def drop_reversed(matches):
    """同じ日・同じ組み合わせでスコアが左右逆の重複は、どちらが正しいか分からないので両方除く。"""
    def key(m):
        return (m.get("date"), m.get("gender"), frozenset((m["home"], m["away"])))

    def points(m):
        return {m["home"]: m["home_score"], m["away"]: m["away_score"]}

    groups = defaultdict(list)
    for m in scored(matches):
        if m.get("date"):
            groups[key(m)].append(m)
    bad = set()
    for ms in groups.values():
        for i, a in enumerate(ms):
            for b in ms[i + 1:]:
                h, w = a["home"], a["away"]
                p, q = points(a), points(b)
                if p[h] != p[w] and p[h] == q[w] and p[w] == q[h]:
                    bad.update((id(a), id(b)))
    return [m for m in matches if id(m) not in bad]


def win_streaks(matches, today=None):
    """同じ性別・同じ大学の連勝。渡した試合（同一年度）に日付のない試合を含む大学は数えない。

    同じ日に勝ちと勝ち以外があり、開始時刻で順番が決まらない大学も数えない。
    予定日を過ぎて結果の記載がない試合がある大学も数えない。引き分けは PK戦の結果があればそれで勝敗を付ける。
    返り値は {(gender, 大学): 最長の連勝数}。
    """
    today = today or date.today().isoformat()
    by_team = defaultdict(list)
    for m in matches:
        if m.get("status") == "cancelled":
            continue
        if m.get("status") == "scheduled" and (not m.get("date") or m["date"] >= today):
            continue
        for side in ("home", "away"):
            by_team[(m.get("gender"), m[side])].append((m, side))
    out = {}
    for key, items in by_team.items():
        if any(not m.get("date") or m.get("status") != "played" or m.get("home_score") is None for m, _ in items):
            continue
        seq, days = [], defaultdict(list)
        for m, side in items:
            mine, other = m[f"{side}_score"], m["away_score" if side == "home" else "home_score"]
            if mine == other and m.get("pk"):
                mine, other = m["pk"] if side == "home" else m["pk"][::-1]
            days[m["date"]].append((_clock(m.get("time")), mine > other))
        ambiguous = False
        for day in sorted(days):
            games = days[day]
            if len({w for _, w in games}) > 1:
                clocks = [c for c, _ in games]
                if None in clocks or len(set(clocks)) != len(clocks):
                    ambiguous = True
                    break
            seq.extend(w for _, w in sorted(games, key=lambda g: g[0] or (-1, "")))
        if ambiguous:
            continue
        best = run = 0
        for won in seq:
            run = run + 1 if won else 0
            best = max(best, run)
        out[key] = best
    return out


def unbeaten(standings, matches, min_wins=3):
    """順位表で負けと引き分けがなく min_wins 勝以上の大学。予定の試合が残る大会は対象外。"""
    if any(m.get("status") == "scheduled" for m in matches):
        return []
    return [x for x in standings
            if x.get("losses") == 0 and not x.get("draws") and (x.get("wins") or 0) >= min_wins]


def winner_gap(rows):
    """大会の表の (1位の大学の並び, 1位の得点, 2位との差)。同率1位の差は0。"""
    firsts = [r for r in rows if r.get("rank") == 1]
    if not firsts:
        return [], None, None
    top = firsts[0].get("points")
    rest = [r.get("points") for r in rows if r.get("rank") != 1 and r.get("points") is not None]
    gap = None
    if top is not None:
        if len(firsts) > 1:
            gap = 0
        elif rest:
            if max(rest) <= top:          # 得点が多いほうが上位
                gap = round(top - max(rest), 2)
            elif min(rest) >= top:        # 得点が少ないほうが上位
                gap = round(min(rest) - top, 2)
    return [r["team"] for r in firsts], top, gap


def consecutive_titles(winners):
    """{年度: 1位の大学の集合} から、続いた年度の連覇 [(大学, 開始年度, 終了年度)] を返す。"""
    out = []
    for team in sorted({t for s in winners.values() for t in s}):
        start = prev = None
        for y in sorted(y for y, s in winners.items() if team in s):
            if prev is not None and y == prev + 1:
                prev = y
                continue
            if start is not None and prev > start:
                out.append((team, start, prev))
            start = prev = y
        if start is not None and prev > start:
            out.append((team, start, prev))
    return out


def series_key(meta):
    return meta.get("series") or re.sub(r"\d{4}年?度?", "", meta.get("short") or meta.get("label") or "").strip()


# ---------------------------------------------------------------- collect

def year_matches(data, sport, year):
    out = []
    for c in data.comps_of(sport, year):
        if c.kind == "league":
            out.extend(dict(m, gender=c.meta["gender"], comp=c.code) for m in c.matches)
    return drop_reversed(out)


def meet_titles(data, sport):
    """(series, 性別, 部) ごとの年度と1位。"""
    groups = {}
    for c in data.comps_of(sport):
        if c.kind != "meet":
            continue
        for t in c.tables:
            firsts, _, _ = winner_gap(t["rows"])
            if not firsts:
                continue
            key = (series_key(c.meta), t.get("gender"), t.get("division"))
            g = groups.setdefault(key, {"label": "", "latest": 0, "winners": {}})
            g["winners"].setdefault(c.year, set()).update(firsts)
            if c.year > g["latest"]:
                g["latest"] = c.year
                base = re.sub(r"\s*\d{4}年?度?$", "", c.meta.get("short") or c.meta.get("label") or "")
                g["label"] = f'{base} {t.get("label") or ""}'.strip()
    out = []
    for g in groups.values():
        for team, a, b in consecutive_titles(g["winners"]):
            out.append({"team": team, "label": g["label"], "from": a, "to": b, "n": b - a + 1})
    out.sort(key=lambda x: (-x["to"], -x["n"], x["label"], x["team"]))
    return out


def highlights(data, n=3):
    """トップに出す記録。今年度のデータがある競技から、種類の違うものを優先して選ぶ。"""
    cands = []
    for order, sport in enumerate(data.sports):
        year = SPORTS[sport]["season_year"]
        matches = year_matches(data, sport, year)
        for kind, prio in (("q4", 0), ("half", 1)):
            found, _ = comebacks(matches, kind)
            if found:
                gap, team, mine, other, m = found[0]
                at = "第4クォーター開始時点" if kind == "q4" else "前半終了時点"
                cands.append((prio, order, {
                    "sport": sport, "year": year, "title": f"{gap}点差を逆転",
                    "text": f'{team}は{at}で{mine}-{other}。最終は{max(m["home_score"], m["away_score"])}-'
                            f'{min(m["home_score"], m["away_score"])}でした。'}))
        streaks = win_streaks(matches)
        if streaks:
            best = max(streaks.values())
            teams = sorted(t for (g, t), v in streaks.items() if v == best)
            if best >= 5:
                who = f'{teams[0]}など{len(teams)}チーム' if len(teams) > 1 else teams[0]
                cands.append((2, order, {"sport": sport, "year": year, "title": f"{best}連勝",
                              "text": f"試合日の記載がそろっている大学の中で、最も長い連勝です。{who}。"}))
        titles = [t for t in meet_titles(data, sport) if t["to"] == year]
        if titles:
            t = max(titles, key=lambda x: x["n"])
            cands.append((0, order, {"sport": sport, "year": year, "title": f'{t["n"]}年度続けて1位',
                          "text": f'{t["team"]}が{t["label"]}で{t["from"]}年度から{t["to"]}年度まで1位です。'}))
    cands.sort(key=lambda x: (x[0], x[1]))
    picked, used_sport, used_prio = [], set(), set()
    for strict in (True, False):
        for prio, _, h in cands:
            if len(picked) < n and h["sport"] not in used_sport and not (strict and prio in used_prio):
                picked.append(h)
                used_sport.add(h["sport"])
                used_prio.add(prio)
    return picked


# ---------------------------------------------------------------- html

def _table(head, rows):
    return (f'<div class="tbl"><table><thead><tr>{"".join(f"<th>{h}</th>" for h in head)}</tr></thead>'
            f'<tbody>{"".join(rows)}</tbody></table></div>')


class _Ctx:
    def __init__(self, data, sport, year):
        self.data, self.rel = data, "../../"
        self.comps = {c.code: c for c in data.comps_of(sport, year)}

    def cells(self, m):
        c, gs = self.comps[m["comp"]], self.data.gs
        score = f'{m["home_score"]} - {m["away_score"]}' + gs.pk_text(m)
        return (f'<td>{escape(gs.date_jp(m["date"]) if m.get("date") else "記載なし")}</td>'
                f'<td><a href="{self.rel}{c.url}">{escape(c.name)}</a></td>'
                f'<td>{self.data.team(self.rel, m["home"])}</td>'
                f'<td class="score">{self.data.score_link(self.rel, c, m, score)}</td>'
                f'<td>{self.data.team(self.rel, m["away"])}</td>')


MATCH_HEAD = ["日付", "大会", "対戦校", "スコア", "対戦校"]


def _extreme_section(ctx, title, result, unit_text, examples=True):
    if not result:
        return ""
    value, ms, n = result
    # 同点が多い記録は、件数で示す
    if len(ms) > TIE_LIMIT and (not examples or len(ms) > n * 0.2):
        return (f'<h3>{title}（{unit_text.format(value)}）</h3>'
                f'<p class="note">勝敗のついた{n}試合のうち、該当は{len(ms)}試合です。</p>')
    shown = ms[:SHOW]
    more = f"該当は{len(ms)}試合で、そのうち{len(shown)}試合を表示しています。" if len(ms) > len(shown) else f"該当は{len(ms)}試合です。"
    return (f'<h3>{title}（{unit_text.format(value)}）</h3><p class="note">勝敗のついた{n}試合が対象。{more}</p>'
            + _table(MATCH_HEAD, [f"<tr>{ctx.cells(m)}</tr>" for m in shown]))


def _comeback_section(ctx, matches, kind, when):
    found, n = comebacks(matches, kind)
    if not found:
        return ""
    rows = [f'<tr><td class="score">{gap}</td><td>{ctx.data.uni_link(ctx.rel, team)}</td><td>{mine} - {other}</td>'
            f'{ctx.cells(m)}</tr>' for gap, team, mine, other, m in found[:SHOW]]
    return (f'<h3>{when}からの逆転（最大{found[0][0]}点差）</h3>'
            f'<p class="note">{when}の得点がわかる{n}試合のうち、逆転は{len(found)}試合。差の大きい順に{len(rows)}試合。'
            f'「{when}」の得点は、逆転した大学の得点が先です。</p>'
            + _table(["点差", "逆転した大学", when, *MATCH_HEAD], rows))


def league_year(data, sport, year):
    comps = [c for c in data.comps_of(sport, year) if c.kind == "league"]
    matches = year_matches(data, sport, year)
    ms = scored(matches)
    if not ms:
        return ""
    ctx = _Ctx(data, sport, year)
    body = f'<p class="note">対象: {year}年度の{len(comps)}大会・{len(ms)}試合。</p>'
    skipped = sum(1 for m in ms if is_unplayed_like(m))
    if skipped:
        body += (f'<p class="note">逆転と得点の記録からは、不戦とみられる{skipped}試合'
                 '（2区分目以降の得点がすべて0対0）を除いています。</p>')
    body += _comeback_section(ctx, matches, "q4", "第4クォーター開始時点")
    body += _comeback_section(ctx, matches, "half", "前半終了時点")
    body += _extreme_section(ctx, "得点差が最も小さい試合", extreme(matches, margin, min), "得点差{}")
    body += _extreme_section(ctx, "得点差が最も大きい試合", extreme(matches, margin, max), "得点差{}", examples=False)
    # セット数で競う競技は、得点の合計を記録にしない
    if not any(x.get("set_ratio") is not None for c in comps for x in c.standings):
        body += _extreme_section(ctx, "両チームの得点の合計が最も多い試合", extreme(matches, total, max), "合計{}",
                                 examples=False)

    streaks = win_streaks(matches)
    best = max(streaks.values(), default=0)
    if best >= 3:
        teams = sorted(((g, t) for (g, t), v in streaks.items() if v == best), key=lambda x: (x[0], x[1]))
        dated = sum(1 for m in ms if m.get("date"))
        names = "".join("<li>" + f"{escape(data.gender_label(sport, g))} {data.uni_link(ctx.rel, t)}".strip() + "</li>"
                        for g, t in teams[:TIE_LIMIT])
        more = f"ほか{len(teams) - TIE_LIMIT}チーム。" if len(teams) > TIE_LIMIT else ""
        body += (f'<h3>最も長い連勝（{best}連勝）</h3>'
                 f'<p class="note">対象は、{year}年度の試合すべてに試合日の記載がある{len(streaks)}チーム'
                 f'（日付のある試合は{dated}試合）。同じ日の試合の順番がわからないチームは除きます。該当は{len(teams)}チーム。{more}</p><ul>{names}</ul>')

    perfect = []
    for c in comps:
        if data.gs.is_sub_event(c.meta):
            continue
        perfect.extend((x, c) for x in unbeaten(c.standings, c.matches))
    if perfect:
        perfect.sort(key=lambda p: (-p[0]["wins"], p[1].meta.get("order", 0)))
        rows = [f'<tr><td>{data.uni_link(ctx.rel, x["team"])}</td><td><a href="{ctx.rel}{c.url}">{escape(c.name)}</a></td>'
                f'<td>{x["wins"]}勝{"（参考）" if c.computed else ""}</td></tr>' for x, c in perfect[:30]]
        more = f"勝ち数の多い順に{len(rows)}件を表示しています。" if len(perfect) > len(rows) else ""
        body += (f'<h3>全勝で終えた大学（{len(perfect)}件）</h3>'
                 f'<p class="note">{year}年度の順位表で3勝以上・負けと引き分けのないもの。（参考）は、'
                 f'公式サイトの試合結果から編集部が集計した順位表によるものです。{more}</p>'
                 + _table(["大学", "大会", "勝敗"], rows))
    return f'<section><h2>{year}年度の記録</h2>{body}</section>'


def meet_year(data, sport, year):
    import generate_meet as gm
    comps = [c for c in data.comps_of(sport, year) if c.kind == "meet"]
    if not comps:
        return ""
    rel = "../../"
    rows, gaps = [], []
    for c in comps:
        for t in c.tables:
            firsts, top, gap = winner_gap(t["rows"])
            if not firsts:
                continue
            first_row = next(r for r in t["rows"] if r.get("rank") == 1)
            label = c.meta.get("short") or c.name
            names = "、".join(data.uni_link(rel, n) for n in firsts)
            gap_s = "—" if c.meta.get("form") in ("ekiden", "record") else "記載なし" if gap is None else gm.fmt_pts(gap)
            rows.append(f'<tr><td><a href="{rel}{c.url}">{escape(label)}</a></td>'
                        f'<td>{escape(t.get("label") or "")}</td><td>{names}</td>'
                        f'<td class="score">{escape(gm.result_cell(c.meta, first_row) or "記載なし")}</td><td>{gap_s}</td></tr>')
            if gap is not None and gap > 0 and c.meta.get("form") != "ekiden":
                gaps.append((gap, label, t.get("label") or "", firsts[0]))
    if not rows:
        return ""
    body = f'<p class="note">対象: {year}年度の{len(comps)}大会・{len(rows)}の表。</p>'
    if len(gaps) > 1:
        small = min(gaps)
        big = max(gaps)
        body += ('<h3>1位と2位の得点差</h3><ul>'
                 f'<li>最も小さい差: {gm.fmt_pts(small[0])}（{escape(small[1])} {escape(small[2])}、1位は{data.uni_link(rel, small[3])}）</li>'
                 f'<li>最も大きい差: {gm.fmt_pts(big[0])}（{escape(big[1])} {escape(big[2])}、1位は{data.uni_link(rel, big[3])}）</li>'
                 '</ul><p class="note">得点の付け方は大会と区分で異なります。得点が少ないほうが上位の大会では、'
                 '2位の得点との差を示します。</p>')
    body += "<h3>大会ごとの1位</h3>" + _table(["大会", "区分", "1位", "得点・記録", "2位との得点差"], rows)
    return f'<section><h2>{year}年度の記録</h2>{body}</section>'


def build(data):
    from . import pages
    built = []
    for sport in data.sports:
        name = data.sport_name(sport)
        years = sorted({c.year for c in data.comps_of(sport)}, reverse=True)
        sections = ""
        titles = meet_titles(data, sport)
        if titles:
            rows = [f'<tr><td>{data.uni_link("../../", t["team"])}</td><td>{escape(t["label"])}</td>'
                    f'<td>{t["from"]}年度から{t["to"]}年度（{t["n"]}年度）</td></tr>' for t in titles]
            sections += ('<section><h2>続けて1位の大学</h2><p class="note">掲載している年度の中で、'
                         '同じ大会の同じ区分で2年度以上続けて1位の大学です。</p>'
                         + _table(["大学", "大会・区分", "年度"], rows) + "</section>")
        for year in years:
            sections += meet_year(data, sport, year) + league_year(data, sport, year)
        if not sections:
            continue
        body = (f'<h1>大学{escape(name)} 数字で見る名勝負</h1>'
                f'<p class="lead">掲載している試合と大会のデータから、年度ごとに集計しています。</p>'
                f'<p class="note">{NOTE}</p>' + sections
                + f'<p><a href="../../{sport}/index.html">{escape(name)}の結果と順位表へ</a></p>')
        pages.write(data, f"records/{sport}/", f"大学{name}の記録 数字で見る名勝負", body,
                    f"大学{name}の逆転や連勝、大会ごとの1位などを、掲載データから年度ごとに集計しています。{NOTE}",
                    crumbs=[("index.html", "トップ"), ("records/index.html", "記録")])
        built.append((sport, years))
    cards = "".join(
        f'<div class="digest-card"><h3><a href="{s}/index.html">{escape(data.sport_name(s))}</a></h3>'
        f'<p class="note">{escape("・".join(f"{y}年度" for y in ys))}</p></div>' for s, ys in built)
    body = ('<h1>記録 数字で見る名勝負</h1>'
            f'<p class="lead">逆転、連勝、大会ごとの1位などを競技ごとにまとめています。</p><p class="note">{NOTE}</p>'
            f'<div class="digest">{cards}</div>')
    pages.write(data, "records/", "大学スポーツの記録 数字で見る名勝負", body,
                f"大学スポーツの逆転や連勝などの記録を競技ごとに掲載。{NOTE}")

# -*- coding: utf-8 -*-
"""大学リーグの個人成績（部門別の上位）。

- 連盟の公式サイトが誰でも見られる形で公表し、無断利用を禁じる記載が見当たらないものに限る。
  一球速報・関東と関西のサッカー連盟・関東アメフト連盟などは規約で禁じているので使わない。
- 高校生は載せない。学年・出身校・写真も扱わない。氏名は連盟の表記のまま。
- 部門ごとに上位だけを、別々の表から組み直して載せる。全選手の表は載せない。
データの取り込み: python -m hub.individual fetch （pipeline/ で実行）
手元での確認    : python -m hub.individual
"""
import html as htmllib
import json
import re
import sys
import time
import urllib.request
from fractions import Fraction
from html import escape
from pathlib import Path

from hub.teamstats import r1

DATA = Path(__file__).resolve().parents[2] / "data" / "individual"
TOP = 5
BIG6 = "https://www.big6.gr.jp/system/prog/kojinseiseki_season.php?m=pc"
BIG6_TEAMS = {"W": "早稲田大学", "K": "慶應義塾大学", "M": "明治大学", "H": "法政大学", "T": "東京大学", "R": "立教大学"}
JUBF = "https://jubf.jp/game/%s/type/intercollege/y/2026/s/%s"
TITLES = {"得点王": "PTS", "3P王": "3PM", "リバウンド王": "REB", "アシスト王": "AST"}
KCBBF = "https://www.kcbbf.jp/game/stats/type/league/year/2026/league_id/408"

STYLE = """
/* 個人成績 */
.in-grid { display:grid; grid-template-columns:repeat(auto-fit, minmax(min(300px,100%),1fr)); gap:.8rem; }
.in-card { background:var(--surface); border:1px solid var(--line); border-radius:12px; padding:.8rem 1rem; min-width:0; }
.in-card h3 { margin:0 0 .3rem; }
.in-card ol { list-style:none; margin:0; padding:0; }
.in-card li { display:grid; grid-template-columns:2.2em minmax(0,1fr) auto; gap:.4rem; align-items:center; padding:.4rem 0; border-top:1px solid var(--line); }
.in-card li:first-child { border-top:0; }
.in-card li > span:first-child { color:var(--sub); font-size:.8rem; }
.in-card li small { display:block; font-size:.78rem; color:var(--sub); }
.in-card li b { color:var(--navy); overflow-wrap:anywhere; }
.in-card li strong { color:var(--navy); font-size:1.1rem; font-variant-numeric:tabular-nums; text-align:right; }
.in-card li strong small { font-weight:400; }
.in-prize { max-width:560px; }
.in-prize li { grid-template-columns:6.5em minmax(0,1fr) auto; }
"""


# ---------------------------------------------------------------- 取り込み

def get(url):
    time.sleep(1.2)     # 相手のサイトに負荷をかけない
    req = urllib.request.Request(url, headers={"User-Agent": "Mozilla/5.0"})
    return urllib.request.urlopen(req, timeout=30).read().decode("utf-8")


def table_rows(text):
    clean = lambda c: re.sub(r"\s+", " ", htmllib.unescape(re.sub("<[^>]+>", "", c))).strip()
    return [[clean(c) for c in re.findall(r"<t[dh].*?</t[dh]>", r, re.S)] for r in re.findall(r"<tr.*?</tr>", text, re.S)]


def players_table(rows):
    """見出しの行（氏名…）から、選手の辞書と合計行を取り出す。同じ表が2回出るので最初を使う。"""
    i = next(i for i, r in enumerate(rows) if r and r[0] == "氏名")
    out = []
    for r in rows[i + 1:]:
        if len(r) != len(rows[i]) or r[0] == "氏名":
            continue
        row = dict(zip(rows[i], r))
        if r[0] == "合計":
            return out, row
        out.append(row)
    raise ValueError("合計の行がない")


def innings(text):
    return sum((Fraction(x) for x in text.split()), Fraction(0))


def rank(items, value, reverse=True):
    """[(順位, 値, 項目)]。TOP 位まで。最後の順位に同順位が多く並ぶときは、その順位を載せない。"""
    items = sorted(items, key=value, reverse=reverse)
    out = []
    for i, x in enumerate(items):
        n = out[-1][0] if i and value(x) == value(out[-1][2]) else i + 1
        if n > TOP:
            break
        out.append((n, value(x), x))
    while len(out) > TOP + 2:
        out = [x for x in out if x[0] < out[-1][0]]
    return out


def category(title, note, ranked, shown, sub=None):
    return {"title": title, "note": note, "rows": [
        {"rank": n, "name": x["氏名"], "team": x["team"], "value": shown(x), **({"sub": sub(x)} if sub else {})} for n, _, x in ranked]}


def fetch_big6(season, code, load=get):
    """東京六大学。返り値は (保存する辞書, 合計の辞書)。合計は試合結果との照合に使う。"""
    bat, pit, totals = [], [], {}
    for t, team in BIG6_TEAMS.items():
        for kind, box in (("batting", bat), ("pitching", pit)):
            rows, total = players_table(table_rows(load(f"{BIG6}&gs=season&e=league&s={season}&k={kind}&t={t}")))
            box.extend(dict(r, team=team) for r in rows)
            totals.setdefault(team, {})[kind] = total
    games = {t: int(v["batting"]["試合"]) for t, v in totals.items()}
    ab = lambda x: Fraction(int(x["安打"]), int(x["打数"]))
    era = lambda x: Fraction(int(x["自責点"]) * 9) / innings(x["投球回"])
    # 規定打席=試合数×3.1（端数切り捨て）、規定投球回=試合数×2。公式の表示と照らし合わせて確認済み
    q_bat = [x for x in bat if int(x["打席"]) >= games[x["team"]] * 31 // 10 and int(x["打数"])]
    q_pit = [x for x in pit if innings(x["投球回"]) >= games[x["team"]] * 2]
    num = lambda k: (lambda x: int(x[k]))
    some = lambda xs, k: [x for x in xs if int(x[k]) > 0]
    count = lambda title, xs, k, unit: category(title, "", rank(some(xs, k), num(k)), lambda x: f"{x[k]}{unit}", lambda x: f'{x["試合"]}試合')
    cats = [category("打率", "規定打席に達した選手", rank(q_bat, ab), lambda x: x["打率"][:4], lambda x: f'{x["打数"]}打数{x["安打"]}安打'),
            count("本塁打", bat, "本塁打", "本"), count("打点", bat, "打点", "打点"), count("安打", bat, "安打", "本"), count("盗塁", bat, "盗塁", "個"),
            category("防御率", "規定投球回に達した投手", rank(q_pit, era, False), lambda x: x["防御率"], lambda x: f'{x["投球回"]}回'),
            count("勝利", pit, "勝利", "勝"), count("奪三振", pit, "三振", "個")]
    return {"sport": "baseball", "code": code, "categories": cats, "source": ["東京六大学野球連盟", "https://www.big6.gr.jp/"],
            "name_note": "選手名は連盟の表記（姓、同姓の選手は名の1字を加えたもの）のままです。"}, totals, (q_bat, q_pit)


def basket(base, load):
    """kcbbf.jp と jubf.jp が共通で使う部門別の表から、6部門の上位を作る。"""
    def rows(sort):
        out = []
        for r in table_rows(load(base + (f"/search/player/sort/{sort}" if sort else ""))):
            m = re.fullmatch(r"(.+?)\s*[(（]([^()（）]+)[)）]", r[1]) if len(r) == 19 else None
            if m and r[0].isdigit():
                keys = ["順位", "選手", "G", "PTS", "3PM", "3PA", "2PM", "2PA", "FTM", "FTA", "F", "OR", "DR", "REB", "TO", "AST", "STL", "BLK", "MIN"]
                out.append(dict(zip(keys, r), 氏名=m[1], team=m[2]))
        for x in out:
            # 公式の記録に内訳の合わない選手がまれにいる。載せる数字に関わるときは止める
            x["ng"] = ({"PTS", "3PM"} if int(x["PTS"]) != 3 * int(x["3PM"]) + 2 * int(x["2PM"]) + int(x["FTM"]) else set()) | (
                {"REB"} if int(x["REB"]) != int(x["OR"]) + int(x["DR"]) else set())
        return out
    cats = []
    for title, sort, key, unit in (("得点", "", "PTS", "点"), ("3ポイント成功", "3fg_m", "3PM", "本"), ("リバウンド", "reb_tot", "REB", "本"),
                                   ("アシスト", "as", "AST", "本"), ("スティール", "st", "STL", "本"), ("ブロック", "bs", "BLK", "本")):
        ranked = rank(rows(sort), lambda x: int(x[key]))
        if any(key in x["ng"] for *_, x in ranked):
            raise ValueError(f"{title}: 内訳と合計が合わない選手が上位にいる")
        cats.append(category(title, "", ranked, lambda x: f"{x[key]}{unit}",
                             lambda x: f'{x["G"]}試合・平均{r1(int(x[key]) / int(x["G"])):.1f}'))
    return cats


def box_totals(pages):
    """試合記録のページから、{(選手, 大学): {PTS, 3PM, REB, AST}} の合計を作る。"""
    out = {}
    for text in pages:
        rows = table_rows(text)
        teams = [next(r for r in rows if len(r) == 5)[i] for i in (0, 4)]
        part = -1
        for r in rows:
            if r and r[0] == "No.":
                part += 1
            elif len(r) == 19 and r[3].isdigit() and r[1] != "チーム":
                t = out.setdefault((r[1], teams[part]), dict.fromkeys(TITLES.values(), 0))
                for k, i in (("PTS", 3), ("3PM", 4), ("REB", 13), ("AST", 15)):
                    t[k] += int(r[i])
    return out


def awards(result_page, totals):
    """個人賞の4部門。準決勝以降の2試合の合計と同じで、その部門の最多でなければ止める。"""
    out = []
    for r in table_rows(result_page):
        m = re.fullmatch(r"(.+?)（(.+?)）", r[2]) if len(r) == 5 and r[0] in TITLES else None
        if not m:
            continue
        key, n = TITLES[r[0]], int(re.search(r"(\d+)\D*$", r[4])[1])
        if totals[m[1], m[2]][key] != n or n != max(t[key] for t in totals.values()):
            raise ValueError(f"個人賞が試合記録と合わない: {r} {totals[m[1], m[2]]}")
        out.append({"title": r[0], "name": m[1], "team": m[2], "value": f'{n}{"点" if key == "PTS" else "本"}'})
    if {x["title"] for x in out} != set(TITLES):
        raise ValueError("個人賞がそろわない")
    return out


def fetch_intercollege(sex, code, load=get):
    """インカレ。通算は全試合、個人賞は準決勝・3位決定戦・決勝の合計で決まっている。"""
    games = {}
    for r in re.findall(r'<tr class="game-row.*?</tr>', load(JUBF % ("index", sex)), re.S):
        m = re.search(r"/game/detail/id/(\d+)", r)
        if m:
            games[int(re.search(r"<td>\s*(\d+)", r)[1])] = m[1]
    last = [load(f"https://jubf.jp/game/detail/id/{games[n]}/type/intercollege/s/{sex}") for n in sorted(games)[-4:]]
    return {"sport": "basketball", "code": code, "categories": basket(JUBF % ("stats", sex), load),
            "awards": awards(load(JUBF % ("result", sex)), box_totals(last)),
            "awards_note": "個人賞の数字は、準決勝と、決勝または3位決定戦の2試合の合計と一致します。下の大会通算とは対象の試合が違うため、数字や順位が異なります。",
            "category_note": "大会の全試合の合計です。勝ち進んだ大学の選手ほど試合数が多くなります。",
            "source": ["全日本大学バスケットボール連盟", "https://jubf.jp/"], "name_note": ""}


def fetch_kcbbf(load=get):
    return {"sport": "basketball", "code": "kanto-m-1", "categories": basket(KCBBF, load), "source": ["関東大学バスケットボール連盟", "https://www.kcbbf.jp/"], "name_note": ""}


def check_big6(totals, matches):
    """合計行の得点・失点が、掲載している試合結果の合計と同じか。違う大学の一覧を返す。"""
    from . import teamstats
    got = teamstats.tally(matches)
    return [(t, got.get(t), v["batting"]["得点"], v["pitching"]["失点"]) for t, v in totals.items()
            if t not in got or (got[t]["games"], got[t]["gf"], got[t]["ga"]) != (int(v["batting"]["試合"]), int(v["batting"]["得点"]), int(v["pitching"]["失点"]))]


def fetch_all():
    from config import today_jst
    DATA.mkdir(parents=True, exist_ok=True)
    big6 = []
    for season, code in (("2026a", "rikudai-2026-aki"), ("2026s", "rikudai-2026-haru")):
        d, totals, _ = fetch_big6(season, code)
        ms = json.loads((DATA.parent / f"baseball/leagues/{code}/matches.json").read_text(encoding="utf-8"))
        bad = check_big6(totals, ms)
        if bad:
            raise SystemExit(f"試合結果と合わないので保存しません: {code} {bad}")
        big6.append(d)
    for d in (*big6, fetch_kcbbf(), fetch_intercollege("men", "inca-m"), fetch_intercollege("women", "inca-w")):
        d["fetched"] = today_jst().isoformat()
        (DATA / f'{d["sport"]}-{d["code"]}.json').write_text(json.dumps(d, ensure_ascii=False, indent=1) + "\n", encoding="utf-8")
        print(d["code"], [(c["title"], len(c["rows"])) for c in d["categories"]])


# ---------------------------------------------------------------- ページ

def build(data):
    from . import pages
    from .teamstats import BASE, add_link
    gs, built, entries = data.gs, [], {}
    comps = {(c.sport, c.code): c for c in data.comps}
    for p in sorted(DATA.glob("*.json")):
        d = json.loads(p.read_text(encoding="utf-8"))
        c = comps.get((d["sport"], d["code"]))
        if not c:
            continue
        rel, path = "../../../", f'{BASE}{d["sport"]}/{d["code"]}-players/'
        cards = ""
        for cat in d["categories"]:
            items = "".join(f'<li><span>{r["rank"]}位</span><span><b>{escape(r["name"])}</b><small>{data.uni_link(rel, r["team"])}</small></span>'
                            f'<strong>{escape(r["value"])}<small>{escape(r.get("sub") or "")}</small></strong></li>' for r in cat["rows"])
            note = f'<p class="note">{escape(cat["note"])}が対象です。</p>' if cat["note"] else ""
            cards += f'<div class="in-card"><h3>{escape(cat["title"])}</h3>{note}<ol>{items}</ol></div>'
        src, url = d["source"]
        full = c.name if data.sport_name(d["sport"])[:2] in c.name else f'大学{data.sport_name(d["sport"])} {c.name}'
        if str(c.year) not in full:
            full += f" {c.year}年度"
        prize = ""
        if d.get("awards"):
            items = "".join(f'<li><span>{escape(a["title"])}</span><span><b>{escape(a["name"])}</b><small>{data.uni_link(rel, a["team"])}</small></span>'
                            f'<strong>{escape(a["value"])}</strong></li>' for a in d["awards"])
            prize = (f'<section data-nav="stats_awards"><h2>個人賞</h2><p class="note">{escape(d["awards_note"])}</p>'
                     f'<div class="in-card in-prize"><ol>{items}</ol></div></section>')
        scope = f'<p class="note">{escape(d["category_note"])}</p>' if d.get("category_note") else ""
        team_page = gs.SITE / BASE / d["sport"] / "index.html"
        to_team = (f'<a href="{rel}{BASE}{d["sport"]}/index.html#{escape(c.code)}">チーム別の得点・失点ランキング</a>'
                   if team_page.exists() and f'id="{escape(c.code)}"' in team_page.read_text(encoding="utf-8") else "")
        body = (f'<h1>{escape(full)} 個人成績ランキング</h1>'
                f'<p class="lead">{"・".join(x["title"] for x in d["categories"][:4])}など{len(d["categories"])}部門の上位の選手です。</p>'
                f'{prize}<section data-nav="stats_players"><h2>{"大会通算の部門別上位" if prize else "部門別の上位"}</h2>{scope}<div class="in-grid">{cards}</div></section>'
                f'<p class="note">{escape(src)}が<a href="{url}" rel="noopener" target="_blank">公式サイト</a>で公表している成績をもとに、'
                f'{gs.date_jp(d["fetched"])}に確認して作成しました。{escape(d["name_note"])}同じ数字の選手は同順位で、該当者が多い順位は載せていません。確定情報は公式サイトでご確認ください。</p>'
                '<p class="note">選手ご本人や大学からの訂正・削除のご連絡は、<a href="https://piecetimes.jp/contact/" rel="noopener" target="_blank">お問い合わせフォーム</a>'
                'からお送りください。</p>'
                f'<p class="jr-links">{to_team}'
                f'<a href="{rel}{c.url}">順位表と試合結果</a></p>')
        pages.write(data, path, f"{full} 個人成績ランキング", body,
                    f'{full}の個人成績。{"・".join(x["title"] for x in d["categories"])}の上位の選手を掲載。',
                    crumbs=[("index.html", "トップ"), (BASE + "index.html", "チーム成績"),
                            (f'{BASE}{d["sport"]}/index.html', f'大学{data.sport_name(d["sport"])}')])
        link = '<p class="jr-links" data-nav="{}"><a href="{}">{}</a></p>'
        add_link(gs.SITE / c.path / "index.html", link.format("players_entry", f"../../{path}index.html", "この大会の個人成績ランキング"), "players_entry")
        entries.setdefault(d["sport"], []).append((c.meta.get("order", 0), f'<a href="{d["code"]}-players/index.html">{escape(c.name)}の個人成績</a>'))
        built.append(path)
    for sport, links in entries.items():
        add_link(gs.SITE / BASE / sport / "index.html",
                 f'<p class="jr-links" data-nav="players_entry">{"".join(x for _, x in sorted(links))}</p>', "players_entry")
    return built


if __name__ == "__main__":
    if "fetch" in sys.argv:
        fetch_all()
    else:
        import generate_site as site
        from config import SPORTS
        from hub import store
        site.GA_MEASUREMENT_ID = ""
        print(build(store.load(site, {k: {} for k in SPORTS if (site.SITE / k).exists()})))
        css = site.SITE / "style.css"
        css.write_text(css.read_text(encoding="utf-8").split("\n/* 個人成績 */")[0] + STYLE, encoding="utf-8")

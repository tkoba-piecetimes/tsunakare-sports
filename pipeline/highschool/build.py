# -*- coding: utf-8 -*-
"""高校スポーツのページ（入口・大会・試合・学校）。

大学の集計・記録・大学検索には混ぜない。選手名・写真は扱わず、就活の案内も置かない。
手元での確認: python pipeline/highschool/build.py （site/highschool/ を書き出す）
"""
import json
import re
import shutil
import sys
from collections import defaultdict
from html import escape
from pathlib import Path

if __name__ == "__main__":
    sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from highschool import school_slugs
from hub import teamstats
from team_slugs import slug_for

ROOT = Path(__file__).resolve().parents[2]
DATA = ROOT / "data" / "highschool"
BASE = "highschool/"
ROUNDS = ["1回戦", "2回戦", "3回戦", "準々決勝", "準決勝", "決勝"]
BEST = {"準々決勝": "ベスト8", "準決勝": "ベスト4", "決勝": "準優勝"}
NEXT_STAGE = {"1回戦": "2回戦", "2回戦": "3回戦", "3回戦": "準々決勝", "準々決勝": "準決勝", "準決勝": "決勝"}
CLOSE = {"basketball": 3, "soccer": 0, "baseball": 1}    # 接戦とみなす点差
UNIV = {"basketball": ("大学のバスケットボールを見る", "大学バスケのリーグ・インカレ"),
        "soccer": ("大学のサッカーを見る", "大学サッカーのリーグ・大会"),
        "baseball": ("大学の野球を見る", "大学野球のリーグ・大会")}
KIND = {"basketball": "バスケットボール", "soccer": "サッカー", "baseball": "野球"}
KIND_SHORT = {"basketball": "バスケ", "soccer": "サッカー", "baseball": "野球"}
# 一覧で長くなりすぎる学校の、報道でも使われる呼び方
NICK = {"早稲田大学系属早稲田実業学校高等部": "早稲田実業", "神村学園高等部": "神村学園",
        "高崎健康福祉大学高崎高等学校": "健大高崎", "東日本国際大学附属昌平高等学校": "東日大昌平"}
REGIONS = [("北海道・東北", "北海道 青森県 岩手県 宮城県 秋田県 山形県 福島県"),
           ("関東", "茨城県 栃木県 群馬県 埼玉県 千葉県 東京都 神奈川県"),
           ("北信越", "新潟県 富山県 石川県 福井県 長野県"),
           ("東海・甲信", "山梨県 岐阜県 静岡県 愛知県 三重県"),
           ("近畿", "滋賀県 京都府 大阪府 兵庫県 奈良県 和歌山県"),
           ("中国・四国", "鳥取県 島根県 岡山県 広島県 山口県 徳島県 香川県 愛媛県 高知県"),
           ("九州・沖縄", "福岡県 佐賀県 長崎県 熊本県 大分県 宮崎県 鹿児島県 沖縄県")]
FOOTER = ("このページは、大会の主催者とは関係のないサイトが作成しています。試合結果はウィキペディアの大会記事をもとに、"
          "報道の結果一覧と照らし合わせて掲載しています。確定情報は主催者の発表でご確認ください。")


def contact_html(path):
    """ページの下に出す、訂正・削除の連絡先。窓口に、見ていたページのパスを渡す。"""
    rel = "../" * len([x for x in path.split("/") if x])
    return (f'\n    <p>掲載内容の訂正・削除のご連絡は、<a href="{rel}contact/index.html?page=/{path}">お問い合わせフォーム</a>から'
            "お送りください。</p>")


STYLE = """
/* 高校スポーツ */
.hs-games { display:grid; grid-template-columns:repeat(auto-fill, minmax(min(260px,100%),1fr)); gap:.6rem; }
.hs-game { display:block; min-width:0; padding:.6rem .8rem; background:var(--surface); border:1px solid var(--line); border-radius:10px;
  color:var(--ink); text-decoration:none; font-size:.9rem; line-height:1.6; }
.hs-game:hover { background:var(--accent-soft); }
.hs-game small { display:block; color:var(--sub); font-size:.75rem; }
.hs-side { display:flex; justify-content:space-between; gap:.6rem; color:var(--sub); }
.hs-side > :first-child { min-width:0; overflow-wrap:anywhere; }
.hs-side.is-win { color:var(--navy); font-weight:700; }
.hs-bracket { display:grid; grid-template-columns:repeat(3, minmax(230px,1fr)); gap:.6rem 1.2rem; overflow-x:auto; padding-bottom:.6rem;
  overscroll-behavior-x:contain; }
.hs-bracket h3 { grid-row:1; margin:0; }
.hs-bracket .hs-game { align-self:center; }
.hs-block { background:var(--surface); border:1px solid var(--line); border-radius:12px; margin:.6rem 0; }
.hs-block summary { cursor:pointer; min-height:48px; padding:.7rem 1rem; font-weight:700; color:var(--navy); }
.hs-block summary span { font-weight:400; font-size:.8rem; color:var(--sub); margin-left:.6em; }
.hs-block > div { padding:0 1rem 1rem; }
.hs-block h3 { margin:.6rem 0 .4rem; font-size:.85rem; color:var(--sub); }
.jr-card .hs-champ { margin:.2rem 0; font-size:1.25rem; font-weight:800; color:var(--navy); line-height:1.5; }
.hs-prefs { display:grid; grid-template-columns:repeat(auto-fill, minmax(min(300px,100%),1fr)); gap:.8rem; }
.hs-pref { background:var(--surface); border:1px solid var(--line); border-radius:12px; padding:.8rem 1rem; }
.hs-pref h3 { margin:0 0 .3rem; }
.hs-pref dl { display:grid; grid-template-columns:4.5em minmax(0,1fr); gap:.2rem .6rem; margin:0; font-size:.88rem; }
.hs-pref dt { color:var(--sub); padding:.35em 0; }
.hs-pref dd { margin:0; display:flex; flex-wrap:wrap; gap:0 .9em; }
.hs-pref dd a { display:inline-block; padding:.35em 0; }
.hs-result { font-size:1.15rem; font-weight:800; color:var(--navy); margin:.1rem 0 .6rem; }
"""


def short(name):
    """一覧用の短い校名。設置者と「高等学校」を外す。"""
    if name in NICK:
        return NICK[name]
    return re.sub(r"^(都|道|府|県|市|町|村|私)立(?=.{2})", "", name.replace("高等学校", "").replace(" ", ""))


class Cup:
    def __init__(self, d):
        self.__dict__.update({k: v for k, v in d.items()})
        self.path = f"{BASE}{self.sport}/{self.code}/"
        self.tag = self.gender or KIND_SHORT[self.sport]    # 短い呼び分け（男子・女子・サッカー・野球）
        self.by_team = defaultdict(list)
        for m in self.matches:
            for k in ("home", "away"):
                self.by_team[m[k]].append(m)
        self.final = next(m for m in self.matches if m["round"] == "決勝")

    def url(self, m):
        return f'{self.path}matches/{m["id"]}/index.html'

    def result(self, name):
        """その学校の最終成績。"""
        last = self.by_team[name][-1]
        if sides(last)[0] == name:
            return "優勝"
        return BEST.get(last["round"], last["round"] + "敗退")

    def after(self, m, name):
        """その試合の次に、同じ学校が出た試合。"""
        ms = self.by_team[name]
        i = ms.index(m) + 1
        return ms[i] if i < len(ms) else None


def sides(m):
    """(勝った学校, 負けた学校, 勝った側の得点, 負けた側の得点)。PK戦は勝敗に使い、得点には入れない。"""
    a, b = m["home_score"], m["away_score"]
    pa, pb = m.get("pk") or (a, b)
    return (m["home"], m["away"], a, b) if pa > pb else (m["away"], m["home"], b, a)


def pk_of(m, k):
    """PK戦の得点の添え書き"""
    return f' ({m["pk"][k == "away"]})' if m.get("pk") else ""


def score(m):
    s = f'{m["home_score"]}-{m["away_score"]}'
    return s + (f'（PK {m["pk"][0]}-{m["pk"][1]}）' if m.get("pk") else "")


def fact(cup, m):
    """見どころの1文。掲載している得点と勝ち上がりから言えることに限る。(種類, 文)"""
    win, lose, a, b = sides(m)
    w, l, diff, rnd = short(win), short(lose), a - b, m["round"]
    if cup.sport != "basketball":
        return fact_low(cup, m)
    if rnd == "決勝":
        if diff <= CLOSE["basketball"]:
            return "決勝", f"{diff}点差の決勝を{w}が制し、優勝。"
        return "決勝", f"{w}が{l}を{a}-{b}で下し、優勝。"
    if m["ot"]:
        return "延長", f"延長にもつれた{rnd}を、{w}が{diff}点差で制しました。"
    if diff <= CLOSE["basketball"]:
        return "接戦", f"{diff}点差の接戦を、{w}が制しました。"
    mine = cup.by_team[win]
    run = 0
    for x in mine[:mine.index(m) + 1][::-1]:
        if sides(x)[2] < 100:
            break
        run += 1
    if run >= 2:
        return "100点", f"{w}が{run}試合続けて100点以上を記録。"
    if a >= 100:
        return "100点", f"{w}が{a}点を挙げて{NEXT_STAGE[rnd]}へ。"
    if b == min(sides(x)[3] for x in cup.matches):
        return "失点", f"{w}の失点{b}は、今大会の{cup.gender}で最も少ない記録。"
    if rnd == "準決勝":
        return "勝ち上がり", f"{w}が{l}を{diff}点差で下し、決勝へ。"
    end = cup.result(win)
    if end in ("優勝", "準優勝"):
        first = "初戦" if mine[0] is m else rnd
        return "のちの決勝進出校", f"{end}した{w}の{first}。{diff}点差で勝利しました。"
    return "勝ち上がり", f"{w}が{l}に{diff}点差で勝ち、{NEXT_STAGE[rnd]}へ。"


def fact_low(cup, m):
    """サッカーと野球の見どころの1文。"""
    win, lose, a, b = sides(m)
    w, l, diff, rnd = short(win), short(lose), a - b, m["round"]
    to = "優勝" if rnd == "決勝" else NEXT_STAGE[rnd] + "へ"
    if m.get("pk"):
        return "PK戦", f"{a}-{b}からのPK戦を{w}が{max(m['pk'])}-{min(m['pk'])}で制し、{to}。"
    if m["ot"]:
        return "延長", f"延長{m['innings']}回の末、{w}が{l}に{a}-{b}で勝ち、{to}。"
    if rnd == "決勝":
        return "決勝", f"{diff}点差の決勝を{w}が制し、優勝。" if diff == 1 else f"{w}が{l}を{a}-{b}で下し、優勝。"
    if diff == 1:
        kind = "接戦" if cup.sport == "baseball" else "1点差"
        return kind, f"1点差の試合を{w}が{a}-{b}で制し、{to}。"
    if a == max(sides(x)[2] for x in cup.matches):
        return "最多得点", f"{w}の{a}得点は、今大会の1試合で最も多い得点。"
    clean = 0
    mine = cup.by_team[win]
    for x in mine[:mine.index(m) + 1][::-1]:
        if sides(x)[3] or sides(x)[0] != win:
            break
        clean += 1
    if clean >= 2:
        return "無失点", f"{w}が{clean}試合続けて無失点で勝ち、{to}。"
    if cup.result(win) in ("優勝", "準優勝") and rnd != "準決勝":
        first = "初戦" if mine[0] is m else rnd
        return "のちの決勝進出校", f"{cup.result(win)}した{w}の{first}。{a}-{b}で勝利しました。"
    return "勝ち上がり", f"{w}が{l}に{a}-{b}で勝ち、{to}。"


class Builder:
    def __init__(self, gs):
        self.gs = gs
        self.cups = [Cup(json.loads(p.read_text(encoding="utf-8"))) for p in sorted(DATA.glob("*.json"))]
        self.cups.sort(key=lambda c: (c.final["date"], c.gender == "男子"), reverse=True)     # 新しい大会から
        self.schools = {}       # 正式名 -> {"pref", "slug", "cups"}
        for c in self.cups:
            for name in c.by_team:
                m = c.by_team[name][0]
                s = self.schools.setdefault(name, {"pref": m["home_pref"] if m["home"] == name else m["away_pref"], "cups": []})
                s["cups"].append(c)
        for name in self.schools:
            self.schools[name]["slug"] = school_slugs.slug_for(name)

    # ---- 部品
    def school_url(self, name):
        return f'{BASE}schools/{self.schools[name]["slug"]}/index.html'

    def card(self, c, m, rel, meta=None, attrs=""):
        """1試合の札。全体が試合ページへのリンク。"""
        meta = meta or f'{m["round"]}　{self.gs.date_jp(m["date"], False)}'
        body = "".join(f'<span class="hs-side{" is-win" if m[k] == sides(m)[0] else ""}"><span>{escape(short(m[k]))}</span>'
                       f'<span>{m[k + "_score"]}{pk_of(m, k)}</span></span>' for k in ("home", "away"))
        return f'<a class="hs-game" href="{rel}{c.url(m)}"{attrs}><small>{escape(meta)}</small>{body}</a>'

    def games(self, c, ms, rel):
        return '<div class="hs-games">' + "".join(self.card(c, m, rel) for m in ms) + "</div>"

    def strip(self, c, m, rel):
        """上部の帯。同じ回戦の試合。決勝まわりは準々決勝以降を並べる。"""
        late = ROUNDS[3:]
        ms = [x for x in c.matches if x["round"] == m["round"] or (m["round"] in late and x["round"] in late)]
        i = ms.index(m)
        start = max(0, min(i - 4, len(ms) - 9))
        out = ""
        for x in ms[start:start + 9]:
            inner = f'<small>{x["round"]}</small>' + "".join(
                f'<span class="st-side{" st-win" if x[k] == sides(x)[0] else ""}"><span>{escape(short(x[k]))}</span>'
                f'<span>{x[k + "_score"]}{pk_of(x, k)}</span></span>' for k in ("home", "away"))
            out += (f'<li><span class="st-box" aria-current="true">{inner}</span></li>' if x is m
                    else f'<li><a href="{rel}{c.url(x)}">{inner}</a></li>')
        return (f'<nav class="strip-wrap" aria-label="{escape(c.name)}のほかの試合" data-nav="hs_strip">'
                f'<ul class="match-strip">{out}</ul></nav>')

    def switch(self, c, rel, sub=""):
        same = [x for x in self.cups if x.sport == c.sport and x.year == c.year]
        if len(same) < 2:
            return ""
        links = "".join(f'<li><a href="{rel}{x.path}{sub}index.html"{" aria-current=" + chr(34) + "true" + chr(34) if x is c else ""}>'
                        f'{x.gender}</a></li>' for x in same)
        return f'<div class="switch"><nav aria-label="男女の切り替え" data-nav="hs_gender"><ul class="pill-row">{links}</ul></nav></div>'

    def to_university(self, rel, name=None, sports=("basketball",)):
        """大学のページへの入口。校名と同じ大学の部があれば先に出す。"""
        links = ""
        m = re.match(r"(.+?大学)(?:附属|付属|系属)", name or "")
        if m:
            slug = slug_for(m.group(1))
            page = self.gs.SITE / "universities" / slug / "index.html"
            if page.exists() and f"<h1>{m.group(1)}" in page.read_text(encoding="utf-8"):
                links += f'<a href="{rel}universities/{slug}/index.html">{escape(m.group(1))}の体育会</a>'
        links += ("".join(f'<a href="{rel}{x}/index.html">{UNIV[x][1]}</a>' for x in sports) +
                  f'<a href="{rel}find/index.html">競技と地域から大学の運動部を探す</a>')
        return ('<section data-nav="hs_university"><h2>' + (UNIV[sports[0]][0] if len(sports) == 1 else "大学の試合を見る") + '</h2>'
                f'<p class="jr-links">{links}</p></section>')

    def write(self, path, title, body, desc, c=None, crumbs=(), subnav="", sources=None):
        gs = self.gs
        gs.write_page(path, gs.page(
            path, f"{title} | {gs.SITE_NAME}", body, sport=c.sport if c else None, desc=desc, subnav=subnav,
            crumbs=[("index.html", "トップ")] + ([(BASE + "index.html", "高校スポーツ")] if path != BASE else []) + list(crumbs),
            sources=sources or [tuple(x) for x in c.sources], footer_text=FOOTER,
            footer_contact=contact_html(path)))

    # ---- ページ
    def hub(self):
        rel, cards = "../", ""
        for c in self.cups:
            win, lose, a, b = sides(c.final)
            cards += (f'<article class="jr-card" data-c="{c.sport}"><p class="cat-line">{self.gs.sport_tag(c.sport)}</p>'
                      f'<h3>{escape(c.name)}</h3><p class="hs-champ">優勝 {escape(short(win))}</p>'
                      f'<p>{self.gs.date_jp(c.final["date"], False)} 決勝 {a}-{b} {escape(short(lose))}</p><p class="jr-links">'
                      f'<a href="{rel}{c.path}index.html">勝ち上がりを見る</a><a href="{rel}{c.url(c.final)}">決勝を見る</a></p></article>')
        body = ('<h1>高校スポーツ</h1><p class="lead">高校の全国大会の結果と勝ち上がりを、学校や都道府県から探せます。</p>'
                f'<section data-nav="hs_cups"><h2>大会から見る</h2><div class="jr-grid">{cards}</div></section>'
                f'<section data-nav="hs_prefs"><h2>都道府県から探す</h2>{self.prefs(rel)}</section>'
                + self.to_university(rel, sports=self.sports(self.cups)))
        self.write(BASE, "高校スポーツ 全国大会の結果と勝ち上がり", body,
                   "高校バスケ・サッカー・野球の全国大会の試合結果と勝ち上がりを、学校や都道府県から探せます。", sources=self.all_sources(self.cups))

    @staticmethod
    def sports(cups):
        return tuple(dict.fromkeys(c.sport for c in cups))

    @staticmethod
    def all_sources(cups):
        """出典をまとめる。大会記事は大会ごとに名前を分ける。"""
        out = {}
        for c in cups:
            for label, url in c.sources:
                out[url] = f"{label}（{KIND_SHORT[c.sport]}）" if "ウィキペディア" in label and len(Builder.sports(cups)) > 1 else label
        return [(v, k) for k, v in out.items()]

    def prefs(self, rel, cup=None):
        by = defaultdict(list)
        for name, s in self.schools.items():
            if not cup or cup in s["cups"]:
                by[s["pref"]].append(name)
        out = ""
        for region, prefs in REGIONS:
            rows = "".join(f'<dt>{p}</dt><dd>' + "".join(f'<a href="{rel}{self.school_url(n)}">{escape(short(n))}</a>' for n in sorted(by[p]))
                           + "</dd>" for p in prefs.split() if by.get(p))
            out += f'<div class="hs-pref"><h3>{region}</h3><dl>{rows}</dl></div>'
        return f'<div class="hs-prefs">{out}</div>'

    def feeders(self, c, m):
        """その試合に勝ち上がってきた、一つ前の試合。"""
        out = []
        for k in ("home", "away"):
            ms = c.by_team[m[k]]
            i = ms.index(m)
            if i:
                out.append(ms[i - 1])
        return out

    def cup_page(self, c):
        rel = "../" * 3
        win, lose, a, b = sides(c.final)
        semis = self.feeders(c, c.final)
        quarters = [x for s in semis for x in self.feeders(c, s)]
        cell = lambda m, col, row, span: self.card(c, m, rel, attrs=f' style="grid-column:{col};grid-row:{row}/span {span}"')
        bracket = ('<div class="hs-bracket" tabindex="0" role="group" aria-label="準々決勝から決勝の勝ち上がり">'
                   '<h3>準々決勝</h3><h3>準決勝</h3><h3>決勝</h3>'
                   + "".join(cell(m, 1, 2 + i, 1) for i, m in enumerate(quarters))
                   + "".join(cell(m, 2, 2 + 2 * i, 2) for i, m in enumerate(semis)) + cell(c.final, 3, 2, 4) + "</div>")
        blocks = ""
        for third in [x for q in quarters for x in self.feeders(c, q)]:
            top = sides(third)[0]
            second = self.feeders(c, third)
            first = [x for s in second for x in self.feeders(c, s)]
            inner = "".join(f"<h3>{t}</h3>{self.games(c, ms, rel)}" for t, ms in (("3回戦", [third]), ("2回戦", second), ("1回戦", first)) if ms)
            blocks += f'<details class="hs-block"><summary>{escape(short(top))}<span>{c.result(top)}</span></summary><div>{inner}</div></details>'
        body = (self.switch(c, rel) + f'<h1>{escape(c.name)} 結果・勝ち上がり</h1>'
                f'<p class="lead">{escape(c.full_name)}{f"（{c.gender}）" if c.gender else ""}　{len(c.by_team)}校・{len(c.matches)}試合</p>'
                f'<section class="hook" data-nav="hs_champion"><p class="hook-text">{escape(fact(c, c.final)[1])}</p>'
                f'<a class="hook-next" href="{rel}{self.school_url(win)}"><span><small>優勝 {escape(short(win))}</small>'
                f'<strong>初戦から決勝までの{len(c.by_team[win])}試合を見る</strong></span>{self.gs.icon("arrow-right")}</a></section>'
                f'<p class="jr-links" data-nav="stats_entry"><a href="{rel}{c.path}stats/index.html">学校別の得点・失点ランキング</a></p>'
                f'<section data-nav="hs_bracket"><h2>準々決勝から決勝</h2>{bracket}</section>'
                f'<section data-nav="hs_blocks"><h2>ベスト8までの勝ち上がり</h2><p class="note">学校名を押すと、初戦からの試合を表示します。</p>{blocks}</section>')
        picks = self.picks(c)
        body += f'<section data-nav="hs_picks"><h2>{"PK戦になった試合" if c.sport == "soccer" else "延長・接戦の試合"}</h2>{self.games(c, picks, rel)}</section>'
        body += f'<section data-nav="hs_prefs"><h2>出場校を都道府県から探す</h2>{self.prefs(rel, c)}</section>' + self.to_university(rel, sports=(c.sport,))
        self.write(c.path, f"{c.name} 結果・勝ち上がり", body,
                   f"{c.name}（{c.full_name}）の全{len(c.matches)}試合の結果と勝ち上がり。優勝は{short(win)}。", c)

    def stats_links(self):
        return [(c.sport, c.name, c.path + "stats/") for c in self.cups]

    def stats_page(self, c):
        """学校別の得点・失点。勝ち抜き戦で試合数が違うため、平均は2試合以上の学校を比べる。"""
        rel = "../" * 4
        link = lambda n: f'<a href="{rel}{self.school_url(n)}">{escape(short(n))}</a>'
        rows = [dict(t, team=n, avg_gf=t["gf"] / t["games"], avg_ga=t["ga"] / t["games"]) for n, t in teamstats.tally(c.matches).items()]
        most = max(len(ms) for ms in c.by_team.values())
        multi = [r for r in rows if r["games"] >= 2]
        clean = c.sport != "basketball"
        top = lambda key: sorted(c.matches, key=lambda m: (-key(m), ROUNDS.index(m["round"]) * -1, m["id"]))[:6]
        n, goals = len(c.matches), sum(m["home_score"] + m["away_score"] for m in c.matches)
        body = (self.switch(c, rel, "stats/") + f'<h1>{escape(c.name)} 学校別の得点・失点ランキング</h1>'
                f'<p class="lead">全{n}試合の総得点は{goals}点、1試合平均は両校合わせて{goals / n:.1f}点でした。</p>'
                + ('<p class="note">PK戦の得点は含みません。</p>' if c.sport == "soccer" else "")
                + '<section data-nav="hs_stats_top"><h2>上位の学校</h2>'
                f'<p class="note">1試合平均は、2試合以上戦った{len(multi)}校が対象です。</p>'
                + teamstats.tops(multi, clean, link, teamstats.top_list("大会を通した総得点", rows, lambda r: r["gf"], link, "{:.0f}点")) + "</section>"
                f'<section data-nav="hs_stats_games"><h2>1校の得点が多かった試合</h2>{self.games(c, top(lambda m: max(m["home_score"], m["away_score"])), rel)}</section>'
                f'<section data-nav="hs_stats_games"><h2>両校の合計得点が多かった試合</h2>{self.games(c, top(lambda m: m["home_score"] + m["away_score"]), rel)}</section>'
                f'<section data-nav="hs_stats_table"><h2>2試合以上戦った学校の成績</h2><p class="note">1試合平均の得点が多い順です。勝ち進んだ学校ほど試合数が多く、最多は{most}試合です。</p>'
                + teamstats.table(multi, clean, link, "学校", ("成績", lambda r: c.result(r["team"]))) + "</section>"
                + f'<p class="jr-links"><a href="{rel}{c.path}index.html">{escape(c.name)}の勝ち上がり</a></p>'
                + self.to_university(rel, sports=(c.sport,)))
        self.write(c.path + "stats/", f"{c.name} 学校別の得点・失点ランキング", body,
                   f"{c.name}の全{n}試合から計算した、学校別の平均得点・平均失点・総得点と、得点の多かった試合。", c,
                   [(c.path + "index.html", c.name)])

    def picks(self, c):
        """延長と接戦。点差の小さい順に6試合。"""
        ms = [m for m in c.matches if fact(c, m)[0] in ("延長", "接戦", "PK戦")]
        if c.sport != "basketball":     # 1点差が多いので、延長・PK戦を先に、決勝に近い順
            return sorted(ms, key=lambda m: (not (m["ot"] or m.get("pk")), -ROUNDS.index(m["round"]), m["id"]))[:6]
        return sorted(ms, key=lambda m: (sides(m)[2] - sides(m)[3], m["date"], m["id"]))[:6]

    def match_page(self, c, m):
        rel = "../" * 5
        path = f'{c.path}matches/{m["id"]}/'
        win, lose, a, b = sides(m)
        head = f'{short(m["home"])} vs {short(m["away"])}'
        nxt = c.after(m, win)
        if nxt:
            opp = nxt["away"] if nxt["home"] == win else nxt["home"]
            to = (f'{self.gs.date_jp(nxt["date"], False)}　勝った{short(win)}の次の試合', f'{nxt["round"]} {short(opp)}との試合を見る', c.url(nxt))
        else:
            to = (f"優勝 {short(win)}", f"初戦から決勝までの{len(c.by_team[win])}試合を見る", self.school_url(win))
        cards = ""
        for k in ("home", "away"):
            n = m[k]
            others = [x for x in c.by_team[n] if x is not m]
            cards += (f'<article class="jr-card"><h3><a href="{rel}{self.school_url(n)}">{escape(short(n))}</a></h3>'
                      f'<p>{m[k + "_pref"]}　{c.gender}{" " if c.gender else ""}{c.result(n)}</p>'
                      + (self.games(c, others, rel) if others else "<p>この大会の試合は、この1試合です。</p>")
                      + "</article>")
        body = (f'<h1>{escape(head)}</h1><p class="match-score">{m["home_score"]} - {m["away_score"]}</p>'
                + (f'<p class="lead">PK戦 {m["pk"][0]} - {m["pk"][1]}</p>' if m.get("pk") else "") +
                
                f'<p class="lead">{escape(c.name)} {m["round"]} ／ {self.gs.date_jp(m["date"])}</p>'
                f'<section class="hook" data-nav="hs_hook"><p class="hook-text">{escape(fact(c, m)[1])}</p>'
                f'<a class="hook-next" href="{rel}{to[2]}"><span><small>{escape(to[0])}</small><strong>{escape(to[1])}</strong></span>'
                f'{self.gs.icon("arrow-right")}</a></section>'
                f'<section data-nav="hs_teams"><h2>両校の今大会の試合</h2><div class="jr-grid">{cards}</div></section>'
                '<section><h2>試合情報</h2><div class="tbl"><table class="detail"><tbody>'
                f'<tr><th>日付</th><td>{self.gs.date_jp(m["date"])}</td></tr><tr><th>回戦</th><td>{m["round"]}{f"（延長{m['innings']}回）" if m.get("innings") else "（延長）" if m["ot"] else ""}{"（PK戦）" if m.get("pk") else ""}</td></tr>'
                f'<tr><th>大会</th><td><a href="{rel}{c.path}index.html">{escape(c.name)}</a></td></tr></tbody></table></div></section>'
                + self.to_university(rel, sports=(c.sport,)))
        won = (f'{a}-{b}からのPK戦の末に' if m.get("pk") else f'{a}-{b}で') + "勝ちました。"
        self.write(path, f'{c.name} {m["round"]} {head} 結果 {score(m)}', body,
                   f'{self.gs.date_jp(m["date"])}の{c.name} {m["round"]}。{short(win)}が{short(lose)}に{won}', c,
                   [(c.path + "index.html", c.name)], self.strip(c, m, rel))

    def school_page(self, name):
        rel, s = "../" * 3, self.schools[name]
        sports = self.sports(s["cups"])
        body = f'<h1>{escape(name)}</h1><p class="lead">{s["pref"]}　高校{"・".join(KIND[x] for x in sports)}</p>'
        for c in s["cups"]:
            ms = c.by_team[name]
            pts = [(m["home_score"], m["away_score"]) if m["home"] == name else (m["away_score"], m["home_score"]) for m in ms]
            avg = f'1試合平均 {sum(p[0] for p in pts) / len(pts):.1f}得点・{sum(p[1] for p in pts) / len(pts):.1f}失点' if c.sport == "basketball" else \
                f'{sum(p[0] for p in pts)}得点・{sum(p[1] for p in pts)}失点'
            avg = avg if len(pts) > 1 else ""
            body += (f'<section data-nav="hs_school_games"><h2>{escape(c.name)}</h2><p class="hs-result">{c.result(name)}</p>'
                     + (f'<p class="note">{len(ms)}試合　{avg}</p>' if avg else "") + self.games(c, ms, rel))
            last = ms[-1]
            if sides(last)[1] == name:
                foe = sides(last)[0]
                body += (f'<p class="jr-links"><a href="{rel}{self.school_url(foe)}">敗れた相手の{escape(short(foe))}は{c.result(foe)}。全試合を見る</a>'
                         f'<a href="{rel}{c.path}index.html">{escape(c.name)}の勝ち上がり</a></p>')
            else:
                body += f'<p class="jr-links"><a href="{rel}{c.path}index.html">{escape(c.name)}の勝ち上がり</a></p>'
            body += "</section>"
        near = [n for n in sorted(self.schools) if n != name and self.schools[n]["pref"] == s["pref"]]
        if near:
            body += (f'<section data-nav="hs_school_pref"><h2>{s["pref"]}のほかの出場校</h2><p class="jr-links">' + "".join(
                f'<a href="{rel}{self.school_url(n)}">{escape(short(n))}（{"・".join(c.tag + " " + c.result(n) for c in self.schools[n]["cups"])}）</a>'
                for n in near) + "</p></section>")
        body += self.to_university(rel, name, sports)
        what = "、".join(f"{c.name}は{c.result(name)}" for c in s["cups"])
        self.write(f'{BASE}schools/{s["slug"]}/', f"{short(name)} 高校{"・".join(KIND_SHORT[x] for x in sports)}の試合結果", body, f'{name}（{s["pref"]}）の試合結果。{what}。',
                   s["cups"][0], sources=self.all_sources(s["cups"]))

    def build(self):
        self.hub()
        for c in self.cups:
            self.cup_page(c)
            self.stats_page(c)
            for m in c.matches:
                self.match_page(c, m)
        for name in self.schools:
            self.school_page(name)
        return self


def build_all(gs):
    if STYLE not in gs.STYLE:
        gs.STYLE += STYLE
    return Builder(gs).build()


if __name__ == "__main__":
    import generate_site as site
    from hub import highlight, journey
    site.GA_MEASUREMENT_ID = ""      # 手元の確認を計測に混ぜない
    if (site.SITE / BASE).exists():     # 前回作ったページを残さない
        shutil.rmtree(site.SITE / BASE)
    b = build_all(site)
    css = site.SITE / "style.css"
    text = css.read_text(encoding="utf-8")
    for x in (journey.STYLE, highlight.STYLE):
        text += "" if x in text else x
    css.write_text(text.split("\n/* 高校スポーツ */")[0] + STYLE, encoding="utf-8")
    print("高校: 大会", len(b.cups), "試合", sum(len(c.matches) for c in b.cups), "学校", len(b.schools))

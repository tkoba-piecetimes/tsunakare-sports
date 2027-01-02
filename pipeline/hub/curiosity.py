# -*- coding: utf-8 -*-
"""掲載記録を手がかりに、問いから競技データへ進む入口。"""
import re
from html import escape

from . import pages


def prompt_for(pick):
    """答えの根拠がある項目から問いを作る。説明できない因果関係は推測しない。"""
    match = re.search(r"(第4クォーター開始時点|前半終了時点)で(\d+)-(\d+)", pick["text"])
    if match and "点差を逆転" in pick["title"]:
        when, mine, other = match.groups()
        return f"{when}で{mine}–{other}。最終スコアは？"
    if pick["title"].endswith("連勝"):
        return f'{pick["title"]}を記録した大学は？'
    if pick["title"].endswith("年度続けて1位"):
        return f'{pick["title"]}になった大学と大会は？'
    return "この記録の内訳は？"


def cards(data, picks, rel, position):
    out = []
    for p in picks:
        sport = p["sport"]
        out.append(
            f'<article class="curiosity-card"><p class="curiosity-meta">'
            f'{escape(data.sport_name(sport))} · {p["year"]}年度</p>'
            f'<h3>{escape(prompt_for(p))}</h3>'
            f'<details class="curiosity-answer" data-sport="{escape(sport)}" data-position="{position}">'
            f'<summary>記録の内訳を見る</summary><p>{escape(p["text"])}</p></details>'
            f'<a class="curiosity-source" data-curiosity-link="record" data-sport="{escape(sport)}" '
            f'data-position="{position}" href="{rel}records/{sport}/index.html">競技別の記録を見る →</a>'
            '</article>')
    return '<div class="curiosity-grid">' + "".join(out) + '</div>' if out else ""


def home_section(data):
    picks = data.curiosity_picks
    if not picks:
        return ""
    return ('<section id="home-discover" class="curiosity-section" aria-labelledby="curiosity-title">'
            '<div class="home-section-head"><div><p class="home-kicker">DISCOVER</p>'
            '<h2 id="curiosity-title">数字からひらく、大学スポーツ</h2></div>'
            '<a href="discover/index.html">問いと集計方法を見る →</a></div>'
            '<p class="curiosity-lead">記録を手がかりに予想して、内訳を確かめてみませんか。</p>'
            + cards(data, picks, "", "home")
            + '<p class="note">当サイト掲載分の集計です。公式記録は各連盟でご確認ください。</p></section>')


def build(data):
    body = ('<h1>数字からひらく、大学スポーツ</h1>'
            '<p class="lead">掲載記録から生まれた問いを選び、内訳と競技別の記録をたどれます。</p>'
            '<section><h2>記録を予想して確かめる</h2>'
            + (cards(data, data.curiosity_picks, "../", "discover") or
               '<p class="note">現在、掲載できる記録がありません。競技別の記録をご確認ください。</p>')
            + '<p><a href="../records/index.html">記録の一覧を見る →</a></p>'
            '<p class="note">当サイト掲載分の集計です。逆転は区分ごとの得点と最終得点が一致する試合を対象にします。'
            '連勝は日付や勝敗を確認できる掲載試合から集計します。公式記録は各連盟でご確認ください。</p></section>')
    if getattr(data, "versus", None):
        body += ('<section><h2>大学どうしを比べる</h2><p>掲載している対戦を競技ごとに見比べられます。</p>'
                 '<p><a href="../versus/index.html">大学対決を見る →</a></p></section>')
    body += ('<section class="curiosity-next"><span class="pr-badge">PR</span><h2>体育会学生の就活情報</h2>'
             '<p>就活の情報や相談先を探している方へ。</p>'
             '<a class="cta" data-cta="shukatsu" data-position="discover" '
             'href="https://shukatsu.tunakare.jp/?utm_source=sports_discover&amp;utm_medium=referral">'
             'ツナカレ就活を見る →</a></section>' + pages.script("../", "hub.js"))
    pages.write(data, "discover/", "数字からひらく 大学スポーツの記録", body,
                "掲載記録から大学スポーツの問いを予想し、内訳と競技別の記録を確認できます。",
                crumbs=[("index.html", "トップ")])


STYLE = """
.curiosity-section { border-top:2px solid var(--line); padding-top:1.3rem; }
.curiosity-lead { color:var(--sub); margin:.25rem 0 1rem; }
.curiosity-grid { display:grid; grid-template-columns:repeat(auto-fit,minmax(min(240px,100%),1fr)); gap:1rem; }
.curiosity-card { background:var(--surface); border:1px solid var(--line); border-radius:14px; padding:1.1rem; min-width:0; display:flex; flex-direction:column; align-items:stretch; }
.curiosity-meta { color:var(--accent-dark); font-weight:700; font-size:.82rem; margin:0 0 .5rem; }
.curiosity-card h3 { font-size:1.15rem; line-height:1.55; margin:.2rem 0 1rem; overflow-wrap:anywhere; }
.curiosity-answer { border-top:1px solid var(--line); padding:.7rem 0; }
.curiosity-answer summary { cursor:pointer; color:var(--navy); font-weight:700; min-height:36px; }
.curiosity-answer p { margin:.3rem 0 .6rem; line-height:1.7; }
.curiosity-source { margin-top:auto; padding-top:.5rem; font-size:.9rem; font-weight:600; }
.curiosity-next { background:var(--accent-soft); border:1px solid var(--line); border-radius:14px; padding:1.25rem; }
"""

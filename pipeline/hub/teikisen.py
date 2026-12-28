# -*- coding: utf-8 -*-
"""定期戦 /teikisen/。content/teikisen/*.json（1ファイル1件）をカードの一覧にする。"""
import json
import re
from html import escape
from pathlib import Path

from config import SPORTS

from . import pages, store

CONTENT = Path(__file__).resolve().parents[2] / "content" / "teikisen"
REQUIRED = ("slug", "name", "kind", "universities", "summary", "sources", "checked")
KINDS = (("multi", "大学全体で競う定期戦"), ("single", "競技ごとの定期戦"))


def validate(d):
    """掲載できない理由の一覧。空なら掲載できる。"""
    if not isinstance(d, dict):
        return ["形式が正しくありません"]
    errors = [f"{k} がありません" for k in REQUIRED if not d.get(k)]
    if errors:
        return errors
    if not re.fullmatch(r"[a-z0-9-]+", str(d["slug"])):
        errors.append("slug は半角の英小文字・数字・ハイフンで書いてください")
    if d["kind"] not in [k for k, _ in KINDS]:
        errors.append("kind は multi か single です")
    unis = d["universities"]
    if not isinstance(unis, list) or len(set(unis)) < 2:
        errors.append("universities は2校以上が必要です")
    sources = d["sources"]
    if not isinstance(sources, list) or not all(
            isinstance(s, dict) and s.get("label") and str(s.get("url", "")).startswith(("https://", "http://"))
            for s in sources):
        errors.append("sources は label と http(s) の url を持つ項目にしてください")
    return errors


def load(folder=None):
    out, seen = [], set()
    for f in sorted(Path(folder or CONTENT).glob("*.json")):
        try:
            d = json.loads(f.read_text(encoding="utf-8-sig"))
        except (OSError, ValueError) as e:
            print(f"teikisen: {f.name} は掲載しません（読み込めません: {e}）")
            continue
        errors = validate(d)
        if not errors and d["slug"] in seen:
            errors = ["slug がほかのファイルと重複しています"]
        if errors:
            print(f"teikisen: {f.name} は掲載しません（{'、'.join(errors)}）")
            continue
        seen.add(d["slug"])
        unknown = [k for k in d.get("sports") or [] if k not in SPORTS]
        if unknown:
            print(f"teikisen: {f.name} の競技キー {', '.join(unknown)} は表示しません")
        out.append(d)
    return out


def _latest_text(latest):
    if not latest:
        return ""
    year = str(latest.get("year") or "")
    if year.isdigit():
        year += "年"
    head = " ".join(x for x in (year, str(latest.get("label") or "")) if x)
    return "　".join(x for x in (head, str(latest.get("result") or "")) if x)


GROUP_MIN = 5


def _versus_link(data, t, rel):
    for p in getattr(data, "versus", {}):
        if set(p) == set(t["universities"]):
            slugs = f'{data.unis[p[0]]["slug"]}-vs-{data.unis[p[1]]["slug"]}'
            return f'<p><a href="{rel}versus/{slugs}/index.html">この2校の対戦結果を見る</a></p>'
    return ""


def _card(data, t, rel, show_unis=True):
    tags = "".join(data.gs.sport_tag(k) for k in t.get("sports") or [] if k in SPORTS)
    tags += "".join(f'<span class="cat">{escape(str(v))}</span>' for v in t.get("other_sports") or [])
    unis = "・".join(data.uni_link(rel, n) for n in t["universities"])
    aka = "、".join(str(v) for v in t.get("aka") or [])
    since = str(t.get("since") or "")
    if since.isdigit():
        since += "年"
    rows = [("通称", aka), ("開催時期", t.get("season")), ("開始", since),
            ("主催", t.get("organizer")), ("総合の勝敗の決め方", t.get("rule"))]
    dl = "".join(f"<dt>{label}</dt><dd>{escape(str(value))}</dd>" for label, value in rows if value)
    latest = _latest_text(t.get("latest"))
    latest = f'<p class="tk-latest"><span>確認できた直近の結果</span>{escape(latest)}</p>' if latest else ""
    sources = "、".join(f'<a href="{escape(s["url"])}" rel="noopener" target="_blank">{escape(s["label"])}</a>'
                       for s in t["sources"])
    pair = _versus_link(data, t, rel) if show_unis and len(t["universities"]) == 2 else ""
    return (f'<article class="tk-card" id="{t["slug"]}">'
            + (f'<p class="tk-tags">{tags}</p>' if tags else "")
            + f'<h3>{escape(t["name"])}</h3>' + (f'<p class="tk-unis">{unis}</p>' if show_unis else "")
            + f'<p>{escape(t["summary"])}</p>{latest}'
            f'<details><summary>時期や出典を見る</summary>' + (f"<dl>{dl}</dl>" if dl else "")
            + f'<p class="note">出典: {sources}<br>確認日: {escape(str(t["checked"]))}</p></details>{pair}</article>')


def build(data):
    """掲載できる定期戦がなければ、ページも入口も作らない。"""
    items = getattr(data, "teikisen", [])
    if not items:
        return
    rel = "../"
    body = ("<h1>大学の定期戦</h1>"
            '<p class="lead">大学どうしで続けている定期戦を、公開されている情報をもとに紹介します。</p>')
    for kind, heading in KINDS:
        # 参加校の多い順。同じ数なら slug 順
        group = sorted((t for t in items if t["kind"] == kind), key=lambda t: (-len(t["universities"]), t["slug"]))
        by_unis = {}
        for t in group:
            by_unis.setdefault(tuple(sorted(t["universities"])), []).append(t)
        many = [ts for ts in by_unis.values() if len(ts) >= GROUP_MIN]
        for ts in many:     # 同じ大学どうしの定期戦が多いときは、大学名を見出しにしてまとめる
            names = "と".join(data.uni_link(rel, n) for n in ts[0]["universities"])
            versus = _versus_link(data, ts[0], rel)
            body += (f'<section><h2>{names}の定期戦（{len(ts)}件）</h2>{versus}<div class="tk-grid">'
                     + "".join(_card(data, t, rel, show_unis=False) for t in ts) + "</div></section>")
        rest = [t for t in group if not any(t in ts for ts in many)]
        if rest:
            head = f"そのほかの{heading}" if many else heading
            body += (f'<section><h2>{head}</h2><div class="tk-grid">'
                     + "".join(_card(data, t, rel) for t in rest) + "</div></section>")
    body += ('<p class="note">日程や結果の最新情報は、各大学や主催者の公式サイトでご確認ください。</p>'
             + (f'<p><a href="{rel}versus/index.html">大学対決のページへ</a></p>'
                if getattr(data, "versus", None) else ""))
    pages.write(data, "teikisen/", "大学の定期戦の一覧", body,
                "大学どうしの定期戦を、開催時期や直近の結果、出典とともに紹介します。")

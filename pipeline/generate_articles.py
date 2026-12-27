"""読みもの(/articles/)を作る。

content/articles/<slug>.json を読み、一覧 /articles/ と各記事 /articles/<slug>/ を出力する。
順位・大学数などは data/ から組み立てる(本文に書き写さない)。
generate_site から build_all(gs, stats) を呼ぶ。トップは latest(n) を使う。
"""
import json
import re
from html import escape
from pathlib import Path

CONTENT = Path(__file__).resolve().parent.parent / "content" / "articles"

CATEGORIES = ["大会・観戦ガイド", "引退後の就活"]

BAND_URL = ("https://shukatsu.tunakare.jp/register?utm_source=sports_article"
            "&utm_medium=cta&utm_campaign=shukatsu_band")
BAND_POSITION = "shukatsu_band_article"

FOOTER = "記事の内容は各連盟や公的機関の公開情報をもとにまとめています。日程や規則は変わることがあるため、最新の情報は公式サイトでご確認ください。"

# 公式ページを直接参照していない競技は、各競技メディアの記事へ案内する(実在を確認したページ)
MANIA = [
    ("ラクロス", "ラクロスマニア", [
        ("ルールをわかりやすく", "https://lacrossemania.jp/articles/lacrosse-rules-guide/"),
        ("大学リーグ戦の仕組み", "https://lacrossemania.jp/articles/lacrosse-league-system-guide/"),
        ("観戦ガイド", "https://lacrossemania.jp/articles/lacrosse-spectator-guide/")]),
    ("野球", "野球マニア", [
        ("大学野球部の年間カレンダー", "https://baseballmania.jp/articles/daigaku-yakyubu-nenkan-calendar-guide/"),
        ("東京六大学の順位の見方", "https://baseballmania.jp/articles/rikudai-yakyu-junni-mikata-guide/"),
        ("東都の順位の見方", "https://baseballmania.jp/articles/tohto-daigaku-yakyu-junni-mikata-guide/")]),
    ("サッカー", "サッカーマニア", [
        ("大学サッカーの観戦方法", "https://soccermania.jp/articles/daigaku-soccer-kansen-houhou-guide/"),
        ("大学サッカーの年間スケジュール", "https://soccermania.jp/articles/daigaku-soccer-nenkan-schedule-calendar/")]),
    ("ラグビー", "ラグビーマニア", [
        ("得点のルール", "https://rugbymania.jp/articles/rugby-scoring-points-rules-guide/"),
        ("オフサイドとは", "https://rugbymania.jp/articles/rugby-offside-rule-by-situation-guide/")]),
    ("ローイング", "ローイングマニア", [
        ("ルールを初心者向けに解説", "https://rowingmania.jp/articles/boat-kyougi-rule-kaisetsu/"),
        ("大学ボートの大会カレンダー", "https://rowingmania.jp/articles/daigaku-boat-taikai-calendar/"),
        ("インカレの観戦ガイド", "https://rowingmania.jp/articles/incare-boat-kengaku-guide/")]),
    ("ヨット", "ヨットマニア", [
        ("大会の見方と順位表の読み方", "https://yachtmania.jp/articles/daigaku-yacht-taikai-kansen-mikata/"),
        ("全日本学生選手権の観戦ガイド", "https://yachtmania.jp/articles/zennihon-gakusei-yacht-senshuken-kansen-guide/")]),
    ("アメリカンフットボール", "アメフトマニア", [
        ("観戦ガイド", "https://amefootmania.jp/articles/american-football-watching-guide/"),
        ("用語集", "https://amefootmania.jp/articles/amefoot-yougo-50-senshu-guide/")]),
]

STYLE = """<style>
.article{max-width:760px}
.article h2{margin-top:2rem}
.article p,.article li{overflow-wrap:anywhere;line-height:1.85}
.article .tbl td,.article .tbl th{white-space:normal;vertical-align:top;font-size:.85rem;min-width:4.5em}
.article-toc{background:var(--surface);border:1px solid var(--line);border-radius:12px;padding:.8rem 1rem}
.article-toc ol{margin:.3rem 0 0;padding-left:1.4em}
</style>"""


def load_articles():
    items = []
    for f in sorted(CONTENT.glob("*.json")):
        a = json.loads(f.read_text(encoding="utf-8"))
        if a["slug"] != f.stem or not re.fullmatch(r"[a-z0-9-]+", a["slug"]):
            raise ValueError(f"{f.name}: slug はファイル名と同じ半角英数字とハイフンにしてください")
        if a["category"] not in CATEGORIES:
            raise ValueError(f"{f.name}: 分類 {a['category']} は未定義です")
        items.append(a)
    items.sort(key=lambda a: (CATEGORIES.index(a["category"]), a.get("order", 99), a["slug"]))
    return items


def latest(n):
    """更新日の新しい順に n 件。"""
    items = sorted(load_articles(), key=lambda a: a["updated"], reverse=True)
    keys = ("slug", "title", "category", "summary", "updated")
    return [{k: a[k] for k in keys} for a in items[:n]]


def _read(gs, sport, kind, code, name):
    return json.loads((gs.DATA / sport / kind / code / f"{name}.json").read_text(encoding="utf-8"))


def _ext(label, url):
    return f'<a href="{escape(url)}" rel="noopener" target="_blank">{escape(label)}</a>'


def _table(head, rows, caption=""):
    """セルは出力済みHTML。"""
    cap = f'<p class="note">{escape(caption)}</p>' if caption else ""
    h = "".join(f"<th>{escape(x)}</th>" for x in head)
    b = "".join("<tr>" + "".join(f"<td>{c}</td>" for c in r) + "</tr>" for r in rows)
    return f'<div class="tbl"><table><thead><tr>{h}</tr></thead><tbody>{b}</tbody></table></div>{cap}'


class _Render:
    def __init__(self, gs, article, rel):
        self.gs, self.a, self.rel = gs, article, rel
        self.data_sources = []
        self.related = []

    def _source(self, meta):
        for u in [meta.get("federation_url")] + meta.get("source_urls", [])[:1]:
            if u and u not in [x[1] for x in self.data_sources]:
                label = meta["federation"] + ("" if u == meta.get("federation_url") else " " + meta.get("name", ""))
                self.data_sources.append((label.strip(), u))

    def _relate(self, path, label):
        if (self.gs.SITE / path).exists() and path not in [x[0] for x in self.related]:
            self.related.append((path, label))

    def _podium(self, rows, top):
        cells = []
        for i in range(top):
            if i >= len(rows):
                cells.append("記載なし")
                continue
            r = rows[i]
            tie = f'<br><span class="note">{r["rank"]}位</span>' if r.get("rank") not in (i + 1, None) else ""
            cells.append(escape(r["team"]) + tie)
        return cells

    def block(self, b):
        t = b["type"]
        if t == "p":
            return f'<p>{escape(b["text"])}</p>'
        if t == "note":
            return f'<p class="note">{escape(b["text"])}</p>'
        if t == "ul":
            return "<ul>" + "".join(f"<li>{escape(x)}</li>" for x in b["items"]) + "</ul>"
        if t == "table":
            return _table(b["head"], [[escape(c) for c in r] for r in b["rows"]], b.get("caption", ""))
        if t == "links":
            lis = "".join(
                f"<li>{_ext(l, u)}</li>" if u.startswith("http")
                else f'<li><a href="{self.rel}{escape(u)}">{escape(l)}</a></li>'
                for l, u in b["items"])
            return f"<ul>{lis}</ul>"
        if t == "standings":
            top = b.get("top", 3)
            rows = []
            for sport, code, label in b["leagues"]:
                meta = _read(self.gs, sport, "leagues", code, "meta")
                st = _read(self.gs, sport, "leagues", code, "standings")
                self._source(meta)
                self._relate(f"{sport}/{code}/index.html", label)
                head = f'{escape(label)}<br><span class="note">{meta["season_year"]}年度</span>'
                rows.append([head] + self._podium(st, top))
            return _table(["区分"] + [f"{i}位" for i in range(1, top + 1)], rows, b.get("caption", ""))
        if t == "teams":
            rows = []
            for sport, code, label in b["leagues"]:
                meta = _read(self.gs, sport, "leagues", code, "meta")
                st = _read(self.gs, sport, "leagues", code, "standings")
                self._source(meta)
                rows.append([escape(label), f"{len(st)}校", f'{meta["season_year"]}年度'])
            return _table(["区分", "順位表の大学数", "年度"], rows, b.get("caption", ""))
        if t == "meet":
            top = b.get("top", 3)
            rows = []
            for entry in b["meets"]:
                sport, code, label = entry[:3]
                wanted = entry[3] if len(entry) > 3 else None
                meta = _read(self.gs, sport, "meets", code, "meta")
                self._source(meta)
                self._relate(f"{sport}/{code}/index.html", label)
                for tb in _read(self.gs, sport, "meets", code, "tables"):
                    if wanted and tb["id"] not in wanted:
                        continue
                    head = f'{escape(label)} {escape(tb["label"])}<br><span class="note">{meta["year"]}年度</span>'
                    rows.append([head] + self._podium(tb["rows"], top))
            return _table(["大会・部"] + [f"{i}位" for i in range(1, top + 1)], rows, b.get("caption", ""))
        raise ValueError(f"{self.a['slug']}: 未定義のブロック {t}")


def shukatsu_band(gs):
    ev = gs.SHUKATSU_EVENT
    return (f'<aside class="cta-band" data-cta="{ev}" data-position="{BAND_POSITION}" aria-label="PR 就活相談のご案内">'
            '<p class="cta-band-head"><span class="pr-badge">PR</span>就活相談</p>'
            '<p>45分・オンライン・無料。部活に入っていない方も相談できます。</p>'
            f'<a class="cta" href="{escape(BAND_URL)}" rel="noopener sponsored" '
            f"onclick=\"window.gtag&amp;&amp;gtag('event','{ev}',{{position:'{BAND_POSITION}'}})\">"
            '無料で就活相談する</a></aside>')


def _jsonld(gs, a, path):
    data = {
        "@context": "https://schema.org", "@type": "Article",
        "headline": a["title"], "description": a["summary"],
        "datePublished": a.get("published", a["updated"]), "dateModified": a["updated"],
        "mainEntityOfPage": gs.SITE_BASE + path,
        "author": {"@type": "Organization", "name": gs.SITE_NAME},
        "publisher": {"@type": "Organization", "name": gs.SITE_NAME},
    }
    js = json.dumps(data, ensure_ascii=False).replace("<", "\\u003c")
    return f'<script type="application/ld+json">{js}</script>'


def build_article(gs, a):
    path = f"articles/{a['slug']}/"
    rel = "../" * 2
    r = _Render(gs, a, rel)
    sections = []
    toc = []
    for s in a["sections"]:
        toc.append(f'<li><a href="#{escape(s["id"])}">{escape(s["title"])}</a></li>')
        inner = "".join(r.block(b) for b in s["blocks"])
        sections.append(f'<section id="{escape(s["id"])}"><h2>{escape(s["title"])}</h2>{inner}</section>')

    sport = a.get("sport")
    if sport:
        name = gs.SPORTS[sport]["name"]
        r.related.insert(0, (f"{sport}/index.html", f"{name}の試合結果・順位表"))
    r._relate("universities/index.html", "大学一覧")
    r._relate("results/index.html", "試合結果")
    related = "".join(f'<li><a href="{rel}{escape(p)}">{escape(l)}</a></li>' for p, l in r.related)
    related += f'<li><a href="{rel}articles/index.html">読みものの一覧</a></li>'

    seen, src = set(), []
    for label, url in [tuple(x) for x in a["sources"]] + r.data_sources:
        if url not in seen:
            seen.add(url)
            src.append(f"<li>{_ext(label, url)}</li>")

    body = (f'<article class="article"><h1>{escape(a["title"])}</h1>'
            f'<p class="note">{escape(a["category"])} ・ 更新日 '
            f'<time datetime="{a["updated"]}">{escape(gs.date_jp(a["updated"]))}</time></p>'
            f'<p class="lead">{escape(a["lead"])}</p>'
            f'<nav class="article-toc" aria-label="目次">目次<ol>{"".join(toc)}</ol></nav>'
            + "".join(sections)
            + f'<section><h2>関連するページ</h2><ul>{related}</ul></section>'
            + f'<section><h2>参考にした公式ページ</h2><ul>{"".join(src)}</ul></section>'
            + (shukatsu_band(gs) if a.get("cta") else "")
            + "</article>")
    gs.write_page(path, gs.page(
        path, f"{a['title']} | {gs.SITE_NAME}", body, sport=sport, desc=a["summary"],
        og_type="article", extra_head=STYLE + _jsonld(gs, a, path),
        crumbs=[("index.html", "トップ"), ("articles/index.html", "読みもの")],
        footer_text=FOOTER))
    return len(seen)


def build_index(gs, items):
    path = "articles/"
    parts = ['<h1>読みもの</h1><p class="lead">大会の仕組みと観戦の方法、引退の時期と就活の進め方をまとめています。</p>']
    for cat in CATEGORIES:
        cards = "".join(
            f'<div class="digest-card"><h3><a href="{a["slug"]}/index.html">{escape(a["title"])}</a></h3>'
            f'<p>{escape(a["summary"])}</p><p class="note">更新日 {escape(gs.date_jp(a["updated"]))}</p></div>'
            for a in items if a["category"] == cat)
        if cards:
            parts.append(f'<h2>{escape(cat)}</h2><div class="digest">{cards}</div>')
    cards = "".join(
        f'<div class="digest-card"><h3>{escape(sport)}</h3><p>詳しくは{escape(media)}へ</p><ul>'
        + "".join(f"<li>{_ext(l, u)}</li>" for l, u in links) + "</ul></div>"
        for sport, media, links in MANIA)
    parts.append(f'<h2>ラクロス・野球・サッカーなどのガイド</h2><div class="digest">{cards}</div>')
    gs.write_page(path, gs.page(
        path, f"読みもの | {gs.SITE_NAME}", "".join(parts),
        desc="大学スポーツの大会・観戦ガイドと、部活の引退時期と就活の進め方の読みもの一覧。",
        crumbs=[("index.html", "トップ")], footer_text=FOOTER))


def build_all(gs, stats=None):
    items = load_articles()
    counts = {a["slug"]: build_article(gs, a) for a in items}
    build_index(gs, items)
    return {"articles": len(items), "sources": counts}

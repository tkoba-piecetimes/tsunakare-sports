# -*- coding: utf-8 -*-
"""関東大学バレーボール連盟（kanto.volleyball-u.jp）の2026年度リーグ戦（男子・女子）。

結果はPDFでのみ公開されている。記事のHTMLの表から、次の3種類のPDFへのリンクだけを拾う。
  星取表（順位・勝敗・セット数の正）、最終結果（順位の並び。個人賞の欄は読まない）、日別の試合結果。
帳票・個人技術ランキングは取得しない（選手・監督・審判の氏名を扱わないため）。
"""
import re
import sys
from pathlib import Path
from urllib.parse import urljoin

sys.path.insert(0, str(Path(__file__).resolve().parent))
import _vb  # noqa: E402

BASE = "https://kanto.volleyball-u.jp/"
FED = "関東大学バレーボール連盟"
FED_FULL = "一般財団法人 関東大学バレーボール連盟"
YEAR = 2026

# 1・2部の結果ページ（秋季・春季）
PAGES_12 = [
    ("autumn", "秋季", BASE + "1st_2nd_division/important/17841", 0),
    ("spring", "春季", BASE + "1st_2nd_division/matches/spring_league/17878", 40),
]
# 3部以下の結果ページ（秋季・春季）
PAGES_LOWER = [
    ("秋季", BASE + "under_3rd_division/matches/autumn_league/17843", 0),
    ("春季", BASE + "under_3rd_division/matches/spring_league/17845", 40),
]
GENDER = {"男子": ("m", "男子", "関東男子リーグ", 100), "女子": ("w", "女子", "関東女子リーグ", 200)}


def clean(s):
    return re.sub(r"\s+", " ", re.sub(r"<[^>]+>", "", s)).strip()


def sections(html):
    """記事本文を、見出し（星取表・最終結果・試合結果・帳票・個人技術）ごとに区切る。"""
    i = html.find('class="post_content"')
    body = html[i:] if i >= 0 else html
    end = body.find("</article>")
    if end > 0:
        body = body[:end]
    heads = []
    # 見出しは、リンクのURLを除いた文字の部分（>…<）に現れる語で判定する
    for m in re.finditer(r">([^<>]*)<", body):
        t = clean(m.group(1))
        if not t or len(t) > 40:
            continue
        for key in ("星取表", "最終結果", "試合結果", "帳票", "個人技術"):
            if key in t:
                heads.append((m.start(), key))
                break
    heads.append((len(body), None))
    out = []
    for (p, k), (q, _) in zip(heads, heads[1:]):
        out.append((k, body[p:q]))
    return out


def anchors(block):
    res = []
    for m in re.finditer(r'<a\b[^>]*?href="([^"]+)"[^>]*>(.*?)</a>', block, re.S):
        res.append((m.group(1), _vb.nfkc(clean(m.group(2)))))
    return res


def division_of(text):
    m = re.search(r"(男子|女子)\s*(\d)\s*部", _vb.nfkc(text))
    return (m.group(1), int(m.group(2))) if m else None


def parse_listing(html):
    """{(性別, 部): {star: url, final: url, daily: [(月日ラベル, url)]}}"""
    out = {}
    cats = []
    for kind, block in sections(html):
        if kind in ("星取表", "最終結果"):
            for u, t in anchors(block):
                d = division_of(t)
                if d:
                    out.setdefault(d, {"daily": []})["star" if kind == "星取表" else "final"] = u
        elif kind == "試合結果":
            rows = re.findall(r"<tr\b[^>]*>(.*?)</tr>", block, re.S)
            head = None
            for r in rows:
                ths = [division_of(clean(x)) for x in re.findall(r"<th\b[^>]*>(.*?)</th>", r, re.S)]
                if len([x for x in ths if x]) >= 2:
                    head = ths
                    continue
                if not head:
                    continue
                cells = re.findall(r"<td\b[^>]*>(.*?)</td>", r, re.S)
                for ci, cell in enumerate(cells):
                    a = anchors(cell)
                    if a and ci < len(head) and head[ci]:
                        out.setdefault(head[ci], {"daily": []})["daily"].append((a[0][1], a[0][0]))
    return out


def label_date(label, season):
    m = re.search(r"(\d{1,2})月(\d{1,2})日", _vb.nfkc(label))
    if not m:
        return None
    return f"{YEAR:04d}-{int(m.group(1)):02d}-{int(m.group(2)):02d}"


def fetch_division(f, key, season_label, urls, page_url, order_base, group_info):
    gkey, gname, group, gbase = group_info
    sex, div = key
    code = f"kanto-{gkey}-{div}" + ("" if season_label == "秋季" else "-spring")
    if "star" not in urls or "final" not in urls:
        print(f"  [skip] {sex}{div}部 {season_label}: 星取表または最終結果のリンクがありません")
        return None
    star = None
    star_note = None
    try:
        star = _vb.parse_hoshitori(f.get_bytes(urls["star"]))
    except Exception as e:  # noqa: BLE001
        star_note = str(e)
    daily = list(urls["daily"])
    if star is None:
        # 星取表のリンク先が別の資料のことがある。日別結果のリンクに星取表が置かれていないか確かめる
        for lab, url in list(daily):
            try:
                raw = f.get_bytes(url)
                if raw.startswith(b"%PDF"):
                    star = _vb.parse_hoshitori(raw)
                    daily.remove((lab, url))
                    print(f"  [note] {code}: 星取表のリンク先が星取表ではなかったため、{lab}の欄に置かれていた星取表を使います")
                    break
            except Exception:  # noqa: BLE001
                continue
    if star is None:
        print(f"  [note] {code}: 星取表を読み取れないため、最終結果の勝敗に日別結果を合わせます（{star_note}）")
    fin_doc = _vb.pdf_open(f.get_bytes(urls["final"]))
    final = _vb.parse_final("\n".join(p.get_text() for p in fin_doc))
    if star is not None and len(final) != len(star["rows"]):
        raise ValueError(f"最終結果の行数({len(final)})と星取表の行数({len(star['rows'])})が違います")
    short_map = _vb.build_short_map([x["team"] for x in final])
    sheets, unparsed = [], []
    for lab, url in daily:
        d = label_date(lab, season_label)
        try:
            raw = f.get_bytes(url)
            if not raw.startswith(b"%PDF"):
                raise ValueError("PDFではありません（表計算ファイル）")
            r = _vb.parse_daily(raw, set(short_map))
        except Exception as e:  # noqa: BLE001
            print(f"  [note] {lab} の日別結果は読み取れませんでした: {e}")
            unparsed.append(d)
            continue
        if r["notes"]:
            for n in r["notes"]:
                print(f"  [warn] {lab}: {n}")
        if r["date"] and d and r["date"][5:] != d[5:]:
            print(f"  [note] {lab}: PDF内の日付({r['date']})とページの日付が違うため、ページの日付を使います")
        sheets.append({"date": d or r["date"], "matches": r["matches"]})
    standings, matches, warns = _vb.combine(star, final, sheets, YEAR, unparsed)
    for w in warns:
        print(f"  [warn] {code}: {w}")
    label = f"{season_label}{div}部"
    meta = {"label": label, "name": f"関東{sex} {label}",
            "group": group, "gender": sex, "kind": "league",
            "order": gbase + order_base + div * 3, "season_year": YEAR,
            "federation": FED_FULL, "federation_url": BASE, "source_urls": [page_url],
            "rank_from_order": False, "season": season_label}
    ok = _vb.save_league(code, meta, matches, standings)
    print(f"  {code:20s} {label:8s} 試合{len(matches):3d} 順位表{len(standings):3d}行"
          f"{'' if ok else '（保存せず）'}")
    return code


def parse_lower_listing(html):
    """3部以下の記事の表から、[(性別, 部, ブロック(A/B/None), 星取表PDFのURL)] を拾う。
    表は「N部」の見出し行の次に「星取表」の行が来る。星取表の行の列は、男子A・男子B・女子A・女子B（女子が1つだけの部は3列目）。"""
    i = html.find('class="post_content"')
    body = html[i:] if i >= 0 else html
    end = body.find("</article>")
    if end > 0:
        body = body[:end]
    out = []
    div = None
    for tr in re.findall(r"<tr\b[^>]*>(.*?)</tr>", body, re.S):
        cells = re.findall(r"<t[hd]\b[^>]*>(.*?)</t[hd]>", tr, re.S)
        texts = [_vb.nfkc(clean(c)) for c in cells]
        if not texts:
            continue
        m = re.fullmatch(r"(\d)部", texts[0])
        if m:
            div = int(m.group(1))
            continue
        if texts[0] == "星取表" and div:
            rest = cells[1:]
            urls = []
            for c in rest:
                a = anchors(c)
                urls.append(a[0][0] if a else None)
            if len(urls) >= 4:
                slots = [("男子", "A"), ("男子", "B"), ("女子", "A"), ("女子", "B")]
            else:
                slots = [("男子", "A"), ("男子", "B"), ("女子", None)]
            for (sex, blk), u in zip(slots, urls):
                if u:
                    out.append((sex, div, blk, u))
    return out


def fetch_lower(f, season_label, url, order_base):
    n = 0
    try:
        html = f.get(url)
    except Exception as e:  # noqa: BLE001
        print(f"[warn] {url} を取得できません。既存データを維持します: {e}", file=sys.stderr)
        return 0
    for sex, div, blk, u in parse_lower_listing(html):
        gkey, gname, group, gbase = GENDER[sex]
        code = f"kanto-{gkey}-{div}{blk.lower() if blk else ''}" + ("" if season_label == "秋季" else "-spring")
        try:
            star = _vb.parse_hoshitori_lower(f.get_bytes(u))
            for i, nm in enumerate(star["names"]):
                star["names"][i] = nm.translate(_vb.CHAR_FIX)
            standings, matches, warns = _vb.combine_lower(star, YEAR)
        except Exception as e:  # noqa: BLE001
            print(f"  [skip] {code} ({sex}{div}部{blk or ''} {season_label}): 読み取れないため載せません: {e}")
            continue
        for w in warns:
            print(f"  [warn] {code}: {w}")
        label = f"{season_label}{div}部{blk or ''}"
        meta = {"label": label, "name": f"関東{sex} {label}", "group": group, "gender": sex, "kind": "league",
                "order": gbase + order_base + div * 3 + (1 if blk == "A" else 2 if blk == "B" else 0),
                "season_year": YEAR, "federation": FED_FULL, "federation_url": BASE, "source_urls": [url],
                "rank_from_order": False, "season": season_label, "block": blk,
                "dates_unpublished": True}
        ok = _vb.save_league(code, meta, matches, standings)
        n += 1 if ok else 0
        print(f"  {code:20s} {label:10s} 試合{len(matches):3d} 順位表{len(standings):3d}行{'' if ok else '（保存せず）'}")
    return n


def main():
    f = _vb.PdfFetcher()
    n = 0
    for season, season_label, url, ob in PAGES_12:
        print(f"== {season_label} 1・2部 {url}")
        try:
            html = f.get(url)
        except Exception as e:  # noqa: BLE001
            print(f"[warn] {url} を取得できません。既存データを維持します: {e}", file=sys.stderr)
            continue
        listing = parse_listing(html)
        for key in sorted(listing, key=lambda k: (k[0], k[1])):
            try:
                if fetch_division(f, key, season_label, listing[key], url, ob, GENDER[key[0]]):
                    n += 1
            except Exception as e:  # noqa: BLE001
                print(f"[warn] {key[0]}{key[1]}部 {season_label}: 取得できませんでした。既存データを維持します: {e}",
                      file=sys.stderr)
    for season_label, url, ob in PAGES_LOWER:
        print(f"== {season_label} 3部以下 {url}")
        n += fetch_lower(f, season_label, url, ob)
    print("関東:", n, "リーグ, リクエスト", f.requests)


if __name__ == "__main__":
    main()

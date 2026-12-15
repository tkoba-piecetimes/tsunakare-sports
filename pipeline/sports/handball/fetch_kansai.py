# -*- coding: utf-8 -*-
"""関西学生ハンドボール連盟（kansai-handball.com）の2026年度 秋季・春季リーグ。

試合結果ページ（/blank-13）のリンク一覧から各部の星取表PDFを取り、順位表と試合結果（対戦校・スコア）を保存する。
PDFのファイル名は差し替えのたびに変わるため、毎回ページからリンクを拾う。
"""
import html as htmlmod
import re
import sys

from _hb import BinFetcher, finish_standings, save_league
from _kansai_pdf import build_block, make_standings, parse_pdf

BASE = "https://www.kansai-handball.com/"
PAGE = BASE + "blank-13"
FED = "関西学生ハンドボール連盟"
YEAR = 2026
SEASONS = {"秋季": ("autumn", 400), "春季": ("spring", 500)}


def find_links(page: str):
    """{(年度, 季節, '男子1部'など): PDFのURL} を返す。"""
    body = page[page.find("<body"):]
    body = re.sub(r"<script.*?</script>|<style.*?</style>", "", body, flags=re.S)
    body = re.sub(r'<a [^>]*href="(https://www\.kansai-handball\.com/_files/ugd/[^"]+\.pdf)"[^>]*>',
                  r"\n[[LINK \1]]\n", body)
    body = re.sub(r"<[^>]+>", "\n", body)
    body = htmlmod.unescape(body).replace("​", "")
    lines = [x.strip() for x in body.split("\n") if x.strip()]
    out, cur, url = {}, None, None
    for ln in lines:
        m = re.match(r"(\d{4})年度\s*(秋季|春季)リーグ", ln)
        if m:
            cur = (int(m.group(1)), m.group(2))
            continue
        if re.match(r"\d{4}年度", ln):
            cur = None
            continue
        m = re.match(r"\[\[LINK (\S+)\]\]", ln)
        if m:
            url = m.group(1)
            continue
        if url and cur and re.fullmatch(r"[男女]子\d部", ln):
            out[(cur[0], cur[1], ln)] = url
        url = None
    return out


def main():
    f = BinFetcher()
    try:
        links = find_links(f.get(PAGE))
    except Exception as e:
        print(f"[warn] 関西: ページを取得できません。既存データを維持します ({e})", file=sys.stderr)
        return
    ok = ng = 0
    for (year, season, label), url in sorted(links.items()):
        if year != YEAR:
            continue
        sea_en, base_order = SEASONS[season]
        g = label[0]                      # 男 / 女
        div = int(label[2])
        gcode, gname = ("m", "男子") if g == "男" else ("w", "女子")
        try:
            blocks = parse_pdf(f.get_bytes(url))
        except Exception as e:
            print(f"[warn] 関西 {season}{label} 取得・解析失敗: {e}", file=sys.stderr)
            ng += 1
            continue
        for bi, b in enumerate(blocks):
            blk = (b["block"] or "").lower()
            code = f"kansai-{gcode}-{div}{blk}-{year}-{sea_en}"
            matches_raw, warns = build_block(b)
            standings, official_rank = make_standings(b)
            matches = []
            for m in matches_raw:
                matches.append({"no": f"{m['i'] + 1}-{m['j'] + 1}", "id": f"{blk}{m['i'] + 1}-{m['j'] + 1}".lstrip("-"),
                                "date": None, "time": None, "venue": None,
                                "home": m["home"], "away": m["away"], "quarters": [], "halves": m["halves"],
                                "status": "played", "home_score": m["home_score"], "away_score": m["away_score"]})
            lab = f"{div}部" + (f"{b['block']}ブロック" if b["block"] else "")
            group = f"関西{gname}リーグ {year}年度{season}"
            meta = {"label": f"{lab}（{year}{season}）", "name": f"{group} {lab}", "group": group, "gender": gname, "kind": "league",
                    "order": base_order + (0 if g == "男" else 50) + div * 2 + bi,
                    "season_year": year, "season": season,
                    "federation": FED,
                    "federation_url": BASE, "source_urls": [url, PAGE],
                    "rank_from_official_list": official_rank, "parse_warnings": warns}
            if save_league(code, meta, matches, finish_standings(standings)):
                ok += 1
            print(f"  {code:28s} 試合{len(matches):3d} 順位表{len(standings):3d}行 注意{len(warns)}")
            for w in warns:
                print("     -", w)
    print("関西:", {"ok": ok, "ng": ng, "requests": f.requests})


if __name__ == "__main__":
    main()

# -*- coding: utf-8 -*-
"""関西大学バレーボール連盟（kansai-uvf.net）の2026年度リーグ戦（男子・女子）。

公開されているのは星取表のPDFだけ（日別の結果は帳票＝選手名入りのため取得しない）。
robots.txt は /app/ を Disallow、/app/download/ を Allow、Crawl-Delay: 5。リクエストは5.6秒あける。
チーム名が略称だけの表（4〜7部）と、画像だけの表は読み取らず、載せない。
"""
import re
import sys
import urllib.parse
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import _vb  # noqa: E402

BASE = "https://www.kansai-uvf.net/"
FED_FULL = "関西大学バレーボール連盟"
YEAR = 2026
INTERVAL = 5.6  # Crawl-Delay: 5 を守る
PAGES = [
    ("秋季", "リーグ戦/2026-秋リーグ/星取表/", 0),
    ("春季", "リーグ戦/2026-春リーグ/星取表/", 40),
]
GROUP = {"男子": ("m", "関西男子リーグ", 300), "女子": ("w", "関西女子リーグ", 400)}


def main():
    f = _vb.PdfFetcher(interval=INTERVAL)
    n = 0
    for season_label, path, order_base in PAGES:
        page_url = BASE + urllib.parse.quote(path)
        print(f"== 関西 {season_label} 星取表 {page_url}")
        try:
            html = f.get(page_url)
        except Exception as e:  # noqa: BLE001
            print(f"[warn] {page_url} を取得できません。既存データを維持します: {e}", file=sys.stderr)
            continue
        links = []
        for m in re.finditer(r'href="(/app/download/[^"]+\.pdf[^"]*)"', html):
            u = urllib.parse.unquote(m.group(1))
            if u not in links:
                links.append(u)
        for u in links:
            fname = u.split("/")[-1]
            if re.search(r"[4-7４-７]部", fname):
                print(f"  [skip] {fname}: チーム名が略称だけの様式（4〜7部）のため載せません")
                continue
            try:
                raw = f.get_bytes(BASE.rstrip("/") + urllib.parse.quote(u, safe="/?=&"))
                st = _vb.parse_kansai_star(raw)
                standings, matches, warns = _vb.combine_kansai(st)
            except Exception as e:  # noqa: BLE001
                print(f"  [skip] {fname}: 読み取れないため載せません: {e}")
                continue
            if st["season"] != season_label:
                print(f"  [skip] {fname}: 大会名の季節が{st['season']}のため載せません")
                continue
            gkey, group, gbase = GROUP[st["sex"]]
            tier = {"上位": "upper", "下位": "lower"}.get(st["tier"])
            code = f"kansai-{gkey}-{st['div']}" + (f"-{tier}" if tier else "") + ("" if season_label == "秋季" else "-spring")
            label = f"{season_label}{st['div']}部{st['tier'] or ''}"
            for w in warns:
                print(f"  [warn] {code}: {w}")
            meta = {"label": label, "name": f"関西{st['sex']} {label}", "group": group, "gender": st["sex"],
                    "kind": "league",
                    "order": gbase + order_base + st["div"] * 3 + (1 if tier == "upper" else 2 if tier == "lower" else 0),
                    "season_year": YEAR, "federation": FED_FULL, "federation_url": BASE,
                    "source_urls": [page_url], "rank_from_order": False, "season": season_label,
                    "dates_unpublished": True}
            ok = _vb.save_league(code, meta, matches, standings)
            n += 1 if ok else 0
            print(f"  {code:22s} {label:10s} 試合{len(matches):3d} 順位表{len(standings):3d}行{'' if ok else '（保存せず）'}")
    print("関西:", n, "リーグ, リクエスト", f.requests)


if __name__ == "__main__":
    main()

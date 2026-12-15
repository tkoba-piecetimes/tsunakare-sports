# -*- coding: utf-8 -*-
"""関西学生ゴルフ連盟（https://ksgu.net/）のリーグ戦の順位を取得する。

/past_play-2/（過去の試合結果）に並ぶPDFのうち、次の2種類だけを取る。
  - 「リーグ戦順位表」: 男子1〜4部・女子1〜2部の順位（大学名のみ）。年度はPDFが置かれた月（2025年10月）と
    同じ年の男子1部の総合成績表の順位との一致で確認した。
  - 「男子秋季1部リーグ総合成績表」: 男子1部の総当たり戦の勝ち点とポイント数（年ごと）。
選手の氏名・個人スコアを載せたPDF（成績表・組み合わせ）は取得しない。"""
import re
import sys
import urllib.parse

from _golf import (BytesFetcher, nfkc, parse_kansai_league_matrix, parse_kansai_standing, pdf_lines, pdf_words,
                   reiwa_date, save_meet)

FED = "関西学生ゴルフ連盟"
FED_URL = "https://ksgu.net/"
PAGE = "https://ksgu.net/past_play-2/"
YEARS = (2026, 2025, 2024)


def pdf_hrefs(html: str):
    out = []
    for h in re.findall(r'href="([^"]+\.pdf)"', html):
        h = urllib.parse.unquote(h)
        if h not in out:
            out.append(h)
    return out


def main():
    f = BytesFetcher()
    try:
        page = f.get(PAGE)
    except Exception as e:  # noqa: BLE001
        print(f"[warn] 関西学生ゴルフ連盟 ページの取得失敗: {e}", file=sys.stderr)
        return
    hrefs = pdf_hrefs(page)
    # 男子秋季1部リーグ 総合成績表（令和6〜8年度）
    for h in hrefs:
        name = nfkc(h.rsplit("/", 1)[-1])
        if not re.search(r"男子秋季1部リーグ総合成績表", name):
            continue
        try:
            data = f.get_bytes(h)
            lines = pdf_lines(data)
            words = pdf_words(data)
        except Exception as e:  # noqa: BLE001
            print(f"[warn] {name} 取得失敗: {e}", file=sys.stderr)
            continue
        start, end = reiwa_date(" ".join(lines))
        if not start or int(start[:4]) not in YEARS:
            continue
        year = int(start[:4])
        venue = next((re.sub(r"^使用コース\s*", "", x).strip() for x in lines if x.startswith("使用コース")), "")
        tbl = parse_kansai_league_matrix(words)
        meta = {"label": f"関西男子秋季1部リーグ{year}", "short": "関西男子秋季1部リーグ", "series": "kansai-autumn-m1",
                "name": "関西学生男子秋季1部校学校対抗戦", "group": "関西", "kind": "meet", "form": "tokuten",
                "year": year, "edition": None, "order": 100 + (2026 - year), "date_start": start, "date_end": end,
                "venue": venue, "federation": FED, "federation_url": FED_URL, "source_urls": [h, PAGE],
                "grad_divisions": [],
                "note": "順位は勝ち点の多い順です。ポイント数は、シングルス8ポイント・ダブルス8ポイントの対戦ごとの獲得ポイントの合計です。"}
        ok = save_meet(f"kansai-autumn-m1-{year}", meta, [tbl])
        print(f"  関西男子秋季1部リーグ{year}: 行{len(tbl['rows'])} 保存={ok}")
    # リーグ戦順位表
    for h in hrefs:
        name = nfkc(h.rsplit("/", 1)[-1])
        if not name.startswith("リーグ戦順位表"):
            continue
        m = re.search(r"/uploads/(\d{4})/(\d\d)/", h)
        year = int(m.group(1)) if m else None
        if year not in YEARS:
            continue
        try:
            tables = parse_kansai_standing(pdf_words(f.get_bytes(h)))
        except Exception as e:  # noqa: BLE001
            print(f"[warn] {name} 取得失敗: {e}", file=sys.stderr)
            continue
        meta = {"label": f"関西リーグ戦順位表{year}", "short": "関西リーグ戦順位表", "series": "kansai-league-standing",
                "name": f"関西学生ゴルフ連盟 リーグ戦順位表（{year}年度）", "group": "関西", "kind": "meet",
                "form": "tokuten", "year": year, "edition": None, "order": 10 + (2026 - year),
                "date_start": None, "date_end": None, "venue": "", "federation": FED, "federation_url": FED_URL,
                "source_urls": [h, PAGE], "grad_divisions": [],
                "note": (f"{year}年度（令和{year - 2018}年度）の男子1〜4部・女子1〜2部の順位です。連盟の表は大学名と順位のみで、"
                         "得点の記載はありません。年度は、表が掲載された月と、同年の男子秋季1部リーグの勝ち点の順位との一致で確認しています。")}
        ok = save_meet(f"kansai-league-standing-{year}", meta, tables)
        print(f"  関西リーグ戦順位表{year}: 表{len(tables)} 行{sum(len(t['rows']) for t in tables)} 保存={ok}")


if __name__ == "__main__":
    main()

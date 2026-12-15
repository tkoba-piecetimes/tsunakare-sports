# -*- coding: utf-8 -*-
"""関東学生ゴルフ連盟（http://www.ksga.jp/）のブロック対抗戦の順位を取得する。

/publics/index/20/（競技日程【男子】）の「ブロック別順位」のPDF（/files/libs/… 直下。robots.txt は /files を許可）から、
男女のブロックごとの順位と大学名だけを読み取る。結果の詳細（golferweb.jp など第三者サイト）は取得しない。"""
import re
import sys

from _golf import BytesFetcher, nfkc, pdf_words, save_meet, table

FED = "関東学生ゴルフ連盟"
FED_URL = "http://www.ksga.jp/"
PAGE = "http://www.ksga.jp/publics/index/20/"
YEARS = (2026, 2025, 2024)


def parse_blocks(words):
    """見出し（Aブロック…）の下に、同じ列（x）の「N位 大学名」が並ぶ。
    男女は「＜男子＞」「＜女子＞」の位置（y）で分ける。見出しの無い列（続きの順位）は、どのブロックか明記が無いため載せない。"""
    sec = {w[4]: w[1] for w in words if w[4] in ("<男子>", "<女子>")}
    heads = [w for w in words if re.fullmatch(r"[A-F]ブロック", w[4].replace(" ", ""))]
    ranks = [w for w in words if re.fullmatch(r"\d+位", w[4])]
    names = [w for w in words if w[4].endswith("大学")]
    out = []
    for gender, key in (("男子", "<男子>"), ("女子", "<女子>")):
        y0 = sec[key]
        y1 = min([y for k, y in sec.items() if y > y0] or [1e9])
        gh = [h for h in heads if y0 < h[1] < y1]
        for h in sorted(gh, key=lambda h: (round(h[1] / 20), h[0])):
            nxt = [x[1] for x in gh if x[1] > h[1] + 20]  # 次の見出しの行より下は別のブロック（または続きの行）
            lo, hi = h[3], min(nxt or [y1])
            rows = []
            for r in ranks:
                if not (lo < r[1] < hi and abs(r[0] - h[0]) < 80 and r[0] > h[0] - 10):
                    continue
                cand = [n for n in names if abs((n[1] + n[3]) / 2 - (r[1] + r[3]) / 2) < 4 and n[0] > r[2] and n[0] - r[2] < 40]
                if cand:
                    rows.append((int(r[4][:-1]), cand[0][4], None, {}))
            if rows:
                rows.sort()
                blk = h[4].replace(" ", "")
                out.append(table(("m" if gender == "男子" else "w") + blk[0], gender, blk, rows))
    return out


def main():
    f = BytesFetcher()
    try:
        page = f.get(PAGE)
    except Exception as e:  # noqa: BLE001
        print(f"[warn] 関東学生ゴルフ連盟 ページの取得失敗: {e}", file=sys.stderr)
        return
    seen = set()
    # ページは記事（data-edit-type="record"）ごとに区切られる。タイトルか、リンクの文字が「ブロック別順位」の記事のPDFだけを取る。
    for blk in page.split('data-edit-type="record"')[1:]:
        text = re.sub(r"<[^>]+>", " ", blk)
        pm = re.search(r"\?file=(/files/libs/\d+/\d+\.pdf)", blk)
        if "ブロック別順位" not in text or not pm:
            continue
        path = pm.group(1)
        if path in seen:
            continue
        seen.add(path)
        url = "http://www.ksga.jp" + path
        try:
            data = f.get_bytes(url)
            words = pdf_words(data)
        except Exception as e:  # noqa: BLE001
            print(f"[warn] ブロック別順位 取得失敗: {e}", file=sys.stderr)
            continue
        line = " ".join(w[4] for w in sorted(words, key=lambda w: (round(w[1]), w[0])) if w[1] < 100)
        t = re.search(r"(\d{4})(春季|秋季)ブロック対抗戦(入替後)?順位", line.replace(" ", ""))
        if not t or int(t.group(1)) not in YEARS:
            print(f"[warn] ブロック別順位: 表題から年・季節が読めないため載せない（{line}）", file=sys.stderr)
            continue
        year, season = int(t.group(1)), t.group(2)
        tables = parse_blocks(words)
        meta = {"label": f"関東{season}ブロック対抗戦{year}", "short": f"関東{season}ブロック対抗戦", "series": "kanto-block",
                "name": f"関東学生ゴルフ連盟 {year}{season}ブロック対抗戦" + ("入替後順位" if t.group(3) else "順位"),
                "group": "関東", "kind": "meet", "form": "tokuten", "year": year, "edition": None,
                "order": 100 + (2026 - year), "date_start": None, "date_end": None, "venue": "",
                "federation": FED, "federation_url": FED_URL, "source_urls": [url, PAGE], "grad_divisions": [],
                "note": ("順位は各ブロックの中での順位です。得点の記載はありません。"
                         "連盟の表で、見出し（ブロック名）の付いていない順位の行と、大学名が省略されている行は載せていません。")}
        ok = save_meet(f"kanto-block-{season == '春季' and 'spring' or 'autumn'}-{year}", meta, tables)
        print(f"  関東{season}ブロック対抗戦{year}: 表{len(tables)} 行{sum(len(t['rows']) for t in tables)} 保存={ok}")


if __name__ == "__main__":
    main()

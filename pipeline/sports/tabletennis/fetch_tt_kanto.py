# -*- coding: utf-8 -*-
"""関東学生卓球連盟（kanto-sttf.jp）2026年度秋季リーグ戦の星取表。

大会ページ（HTML）から星取表（1・2部はExcel、3部以下はPDF）を辿り、大学名・団体スコア・順位だけを読む。
各戦の記録用紙（個人の氏名・スコアが並ぶ画像PDF）、個人成績表、個人賞は取得しない。
星取表の下にある「殊勲賞」などの行（氏名を含む）は読まない。
"""
import re
import sys
import unicodedata
from pathlib import Path
from urllib.parse import unquote

sys.path.insert(0, str(Path(__file__).resolve().parents[2]))
from common import Fetcher  # noqa: E402
from _tt import BinFetcher, build_round_robin, hw, norm_team, save_league  # noqa: E402

BASE = "https://www.kanto-sttf.jp"
EVENT = BASE + "/tournament/detail/id=617"
FED = "関東学生卓球連盟"
YEAR = 2026
TITLE = re.compile(r"(男子|女子)([１-９1-9])部([A-DＡ-Ｄ]?)")
PAIR = re.compile(r"(\d+)\s*[－ー\-]\s*(\d+)")


def parse_xlsx(raw: bytes):
    """Excelの星取表（1シートに複数の表があってよい）。 [(性別, 部, 名前の並び, セル, 順位)]"""
    import io
    import openpyxl
    wb = openpyxl.load_workbook(io.BytesIO(raw), data_only=True)
    out = []
    for ws in wb:
        rows = [[v for v in r if v is not None] for r in ws.iter_rows(values_only=True)]
        rows = [r for r in rows if r]
        k = 0
        while k < len(rows):
            r = rows[k]
            m = TITLE.search(str(r[0])) if isinstance(r[0], str) and "リーグ戦" in r[0] else None
            if not m:
                k += 1
                continue
            gender, div = m.group(1), int(hw(m.group(2)))
            # 見出し行（勝敗の語を含む）
            h = next((q for q in range(k + 1, min(k + 8, len(rows))) if "勝敗" in rows[q]), None)
            if h is None:
                k += 1
                continue
            heads = [norm_team(str(x)) for x in rows[h][:rows[h].index("勝敗")]]
            n = len(heads)
            cells, ranks, names = {}, {}, []
            for i in range(n):
                row = rows[h + 1 + i] if h + 1 + i < len(rows) else None
                if not row or norm_team(str(row[0])) != heads[i]:
                    break
                t = row[1:]
                idx = 0
                for j in range(n):
                    if j == i:
                        continue
                    mk, a, dash, b = t[idx:idx + 4]
                    if mk not in ("○", "〇", "●") or not isinstance(a, (int, float)):
                        raise ValueError(f"{gender}{div}部 {heads[i]}: 想定外の形式")
                    cells[(i, j)] = (int(a), int(b))
                    idx += 4
                ranks[i] = int([x for x in t[idx:] if isinstance(x, (int, float))][-1])
                names.append(heads[i])
            if len(names) == n:
                out.append((gender, div, "", heads, cells, ranks))
            k = h + 1 + n
    return out


def parse_pdf_table(page_text: str):
    """3部以下の星取表PDF（1ページ）。氏名を含む「殊勲賞」以降は読まない。"""
    t = page_text.split("殊勲賞")[0]
    m = TITLE.search(t)
    if not m:
        return None
    gender, div, blk = m.group(1), int(hw(m.group(2))), unicodedata.normalize("NFKC", m.group(3)).lower()
    body = hw(t[m.end():])
    # 行の頭の大学名（行の並び = 列の並び）
    names = [(mm.start(), norm_team(mm.group(1))) for mm in
             re.finditer(r"(?m)^([^\n\d○〇●－（）()：:]{2,12}大)$", body)]
    n = len(names)
    if n < 3:
        return None
    cells, ranks = {}, {}
    for i, (pos, _) in enumerate(names):
        seg = body[pos:names[i + 1][0] if i + 1 < n else len(body)]
        prs = [(int(a), int(b)) for a, b in PAIR.findall(seg)]
        # 対戦のスコア n-1 個、続けて勝敗・得失（勝敗は対戦のスコアから数えた値と一致するか確かめる）
        if len(prs) < n:
            return None
        cs = prs[:n - 1]
        if (sum(a > b for a, b in cs), sum(a < b for a, b in cs)) != prs[n - 1]:
            return None
        for j, c in zip([q for q in range(n) if q != i], cs):
            cells[(i, j)] = c
        lone = [int(x) for x in re.findall(r"(?m)^\s*(\d{1,2})\s*$", seg)]
        if not lone:
            return None
        ranks[i] = lone[-1]
    return gender, div, blk, [x[1] for x in names], cells, ranks


def main():
    import pymupdf
    f, bf = Fetcher(), BinFetcher()
    html = f.get(EVENT)
    xl, pdfs = {}, {}
    for u in re.findall(r'href="([^"]+)"', html):
        d = unicodedata.normalize("NFKC", unquote(u))
        if re.search(r"星取表\.xlsx$", d) and "秋" in d and "1部" in d:
            xl["1"] = u
        m = re.search(r"AKI-([MW])-2-HOSITORI\.xlsx$", d)
        if m:
            xl[m.group(1) + "2"] = u
        m = re.search(r"AKI\s*-([MW])-(\d)-([A-D])-HOSITORI\.pdf$", d)
        if m:
            pdfs[(m.group(1), int(m.group(2)), m.group(3).lower())] = u
    tables = []  # (出典URL, 表)
    for key, u in sorted(xl.items()):
        try:
            for t in parse_xlsx(bf.get(u if u.startswith("http") else BASE + u)):
                tables.append((u, t))
        except Exception as e:  # noqa: BLE001
            print(f"[warn] 関東卓球 Excel {key} 取得失敗: {e}", file=sys.stderr)
    for key, u in sorted(pdfs.items()):
        try:
            doc = pymupdf.open(stream=bf.get(u if u.startswith("http") else BASE + u), filetype="pdf")
            t = parse_pdf_table(doc[0].get_text())
            if t:
                tables.append((u, t))
            else:
                print(f"[warn] 関東卓球 {key} 読み取れず", file=sys.stderr)
        except Exception as e:  # noqa: BLE001
            print(f"[warn] 関東卓球 PDF {key} 取得失敗: {e}", file=sys.stderr)
    ok = 0
    for u, (gender, div, blk, names, cells, ranks) in tables:
        code = f"kanto-{'m' if gender == '男子' else 'w'}-{div}{blk}"
        label = f"{div}部" + (f"{blk.upper()}ブロック" if blk else "")
        matches, standings, warn = build_round_robin(names, cells, ranks, tag=code)
        if warn:
            print(f"[warn] {code} 表の対戦が左右で食い違うため保存しない: {warn[:2]}", file=sys.stderr)
            continue
        meta = {"label": label, "name": f"関東{gender} {label}", "group": f"関東{gender}リーグ",
                "gender": gender, "kind": "league",
                "order": (200 if gender == "男子" else 300) + div * 10 + (ord(blk) - 96 if blk else 0),
                "season_year": YEAR, "federation": FED, "federation_url": "https://www.kanto-sttf.jp/",
                "source_urls": [EVENT, u if u.startswith("http") else BASE + u], "rank_from_order": False,
                "season_name": "2026年度秋季リーグ戦", "source_method": "公式の星取表（Excel／PDF）の文字情報"}
        if save_league(code, meta, matches, standings):
            ok += 1
        print(f"  {code:10s} {label:10s} 試合{len(matches):3d} 順位表{len(standings)}行")
    print("関東卓球:", {"ok": ok, "requests": f.requests + bf.requests})


if __name__ == "__main__":
    main()

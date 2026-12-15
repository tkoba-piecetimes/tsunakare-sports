# -*- coding: utf-8 -*-
"""日本水泳連盟 学生委員会（https://www.swim-g.net/）の得点速報から、学校対抗総合成績を取得する。

一覧 intercollege/points/index.html（UTF-8）の2024〜2026年度の大会ごとに、大会ページ m_index.html の
コメントを除いた本文に「学校対抗総合成績」等のPDFへのリンクがあるものだけを取る。
PDFの表題の大会名が一覧の大会名と食い違うものは載せない。"""
import re
import sys
from datetime import date

from _swim import BytesFetcher, build_tables, nfkc, parse_points_pdf, pdf_lines, pdf_title, save_meet

BASE = "https://www.swim-g.net/intercollege/points/"
FED = "日本水泳連盟 学生委員会"
FED_URL = "https://www.swim-g.net/"
YEARS = (2026, 2025, 2024)


def squash(s: str) -> str:
    return re.sub(r"[\s　]+", "", nfkc(s))


def list_meets(html: str):
    out = []
    for m in re.finditer(r'<td><a href="\./(\d+)/m_index\.html[^"]*">(.*?)</a></td>\s*<td>(.*?)</td>\s*<td>(.*?)</td>', html, re.S):
        code, name, period, venue = (re.sub(r"<[^>]+>|\s+", " ", x).strip() for x in m.groups())
        d = re.fullmatch(r"(\d{4})/(\d\d)/(\d\d)～(\d{4})/(\d\d)/(\d\d)", period)
        if not d or int(d.group(1)) not in YEARS:
            continue
        out.append({"code": code, "name": name, "start": "-".join(d.groups()[0:3]), "end": "-".join(d.groups()[3:6]),
                    "venue": venue})
    return out


def pdf_link(page_html: str):
    body = re.sub(r"<!--.*?-->", "", page_html, flags=re.S)  # コメントアウトされたリンクは使わない
    for href, label in re.findall(r'href="([^"]+\.pdf)"[^>]*>(.*?)<', body):
        if "総合成績" in label or "学校対抗" in label:
            return href
    return None


def series_of(name: str):
    """(コード用の系列名, 表示用の短い名前, グループ, 並び順)"""
    n = squash(name)
    if "関東学生選手権" in n and "25m" in n:
        return "kanto-gakusei-25m", "関東学生選手権(25m)", "関東", 110
    if "関東学生選手権" in n:
        return "kanto-gakusei", "関東学生選手権", "関東", 100
    if "日本学生選手権" in n:
        return "nihon-gakusei", "日本学生選手権(インカレ)", "全国", 100
    if "全国国公立" in n:
        return "kokukoritsu", "全国国公立大学選手権", "全国", 110
    return None


def main():
    f = BytesFetcher()
    try:
        idx = f.get(BASE + "index.html")
    except Exception as e:  # noqa: BLE001
        print(f"[warn] 水泳 一覧の取得失敗: {e}", file=sys.stderr)
        return
    for m in list_meets(idx):
        s = series_of(m["name"])
        if not s:
            continue  # 学校対抗総合成績を扱う大会（関東・日本学生・国公立）以外は取得しない
        series, short, group, order = s
        year = 2000 + int(m["code"][2:4])
        try:
            page = f.get(f"{BASE}{m['code']}/m_index.html")
            href = pdf_link(page)
            if not href:
                print(f"  {m['name']}: 学校対抗総合成績のPDFリンクなし（掲載していない）")
                continue
            url = f"{BASE}{m['code']}/{href}"
            lines = pdf_lines(f.get_bytes(url))
        except Exception as e:  # noqa: BLE001
            print(f"[warn] {m['name']} 取得失敗: {e}", file=sys.stderr)
            continue
        title = pdf_title(lines)
        tt = squash(title)
        if squash(m["name"]) not in tt:
            print(f"[warn] {m['name']}: PDFの表題「{title}」と大会名が一致しないため載せない", file=sys.stderr)
            continue
        sections, skipped = parse_points_pdf(lines)
        tables = build_tables(sections)
        ed = re.match(r"第(\d+)回", squash(m["name"]))
        note = ("公式の表で順位欄が「-」の大学（部の対象外の大学など）は掲載していません。"
                if skipped else "")
        meta = {"label": f"{short}{year}", "short": short, "series": series,
                "name": re.sub(r"[\s　]+", "", nfkc(m["name"])), "group": group, "kind": "meet", "form": "tokuten",
                "year": year, "edition": int(ed.group(1)) if ed else None, "order": order + (2026 - year),
                "date_start": m["start"], "date_end": m["end"], "venue": m["venue"],
                "federation": FED, "federation_url": FED_URL,
                "source_urls": [url, BASE + "index.html"], "grad_divisions": [], "note": note,
                "skipped_unranked_rows": skipped}
        ok = save_meet(f"{series}-{year}", meta, tables)
        print(f"  {m['name']}: 表{len(tables)} 行{sum(len(t['rows']) for t in tables)} 順位なし除外{skipped} 保存={ok}")


if __name__ == "__main__":
    main()

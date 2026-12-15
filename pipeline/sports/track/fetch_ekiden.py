# -*- coding: utf-8 -*-
"""全日本大学女子駅伝（日本学生陸上競技連合）のチーム成績。
総合成績ページのチーム行から 順位・大学名・総合記録 だけを取り出す。
走者の氏名・学年・区間記録などのセルは読み取らず、保存もしない。"""
import re
import sys
from _meet import CachedFetcher, SJIS, date_range_iso, nfkc, plain_text, save_meet
from names import normalize_team

FED = "公益社団法人日本学生陸上競技連合"
FED_URL = "https://www.iuau.jp/"
# 年 → (回, 速報サイトのフォルダ)。2026年のみ確認済み。
EDITIONS = {2026: (44, "44weki")}

HEAD = re.compile(r'<td>((?:(?!</td>).)*)</td>\s*<td NOWRAP>((?:(?!</td>).)*)</td>\s*<td>[^<]*</td>\s*'
                  r'<td class="txt">\s*((?:(?!<br>).)*?)\s*<br>', re.S)


def team_text(cell: str) -> str:
    """チーム名のセル。外字が画像になっている場合は [img:<番号>] に置き換えて names.py の対応表で解決する。"""
    cell = re.sub(r'<img[^>]*src="(\d+)\.gif"[^>]*>', r"[img:\1]", cell)
    return re.sub(r"<[^>]+>", "", cell).strip()


def parse_rows(html: str):
    """チーム行の先頭4セル（順位・記録・ビブス・チーム名）だけを読む。走者のセルは読まない。
    順位が空欄の行（オープン参加の学連選抜など）は大学の成績ではないため除く。"""
    rows, skipped = [], 0
    for chunk in re.split(r'<tr class="trwom\d">', html)[1:]:
        m = HEAD.match(chunk)
        if not m:
            print(f"[warn] 駅伝: チーム行を解析できず: {chunk[:60]!r}", file=sys.stderr)
            continue
        rank, rec, team = nfkc(re.sub(r"<[^>]+>", "", m.group(1))), m.group(2), team_text(m.group(3))
        if not rank.isdigit():
            skipped += 1
            continue
        t = re.search(r"\d+:\d{2}:\d{2}", rec)
        raw = nfkc(team)
        rows.append({"rank": int(rank), "team": normalize_team(raw), "raw_team": raw,
                     "record": t.group(0) if t else None, "points": None, "events": {}, "parts": {}})
    return rows, skipped


def main():
    f = CachedFetcher()
    for year, (edition, folder) in EDITIONS.items():
        url = f"https://iuau.jp/ev{year}/{folder}/res/rel001.html"
        list_url = f"https://www.iuau.jp/taikaijoho{year}.html"
        try:
            html = f.get(url, encoding=SJIS)
            rows, skipped = parse_rows(html)
            info = plain_text(f.get(list_url, encoding=SJIS))
        except Exception as e:
            print(f"[warn] 全日本大学女子駅伝{year} 取得失敗: {e}", file=sys.stderr)
            continue
        m = re.search(r"第%d回全日本大学女子駅伝対校選手権大会\s*期日：(.*?)会場：(.*?)(?:テレビ|大会要項|詳細)" % edition, info)
        start = end = venue = None
        if m:
            start, end = date_range_iso(m.group(1))
            venue = m.group(2).strip()
            a, _, b = venue.partition("～")
            if b and a.split(" ")[-1] == b.split(" ")[-1]:
                venue = a.strip()  # 発着が同じ場所のときは1つにまとめる
        km = re.search(r"(\d+)区間(\d+(?:\.\d+)?)km", nfkc(plain_text(html)))
        meta = {"label": f"全日本大学女子駅伝{year}", "short": "全日本大学女子駅伝", "series": "women-ekiden",
                "name": f"第{edition}回全日本大学女子駅伝対校選手権大会", "group": "駅伝",
                "kind": "meet", "form": "ekiden", "year": year, "edition": edition, "order": 400 + (2026 - year),
                "date_start": start, "date_end": end, "venue": venue,
                "course": f"{km.group(1)}区間 {km.group(2)}km" if km else None, "open_teams_excluded": skipped,
                "federation": FED, "federation_url": FED_URL, "source_urls": [url, list_url]}
        tables = [{"id": "w", "gender": "女子", "division": "", "label": "女子",
                   "part_kinds": [], "rows": rows}]
        ok = save_meet(f"women-ekiden-{year}", meta, tables)
        print(f"  全日本大学女子駅伝{year}: チーム{len(rows)} 保存={ok}")


if __name__ == "__main__":
    main()

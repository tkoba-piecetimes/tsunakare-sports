# -*- coding: utf-8 -*-
"""関東学生ハンドボール連盟の旧サイト（asahi-net.or.jp/~zb3m-knk/）から、2024年度 春季・秋季リーグ戦の
星取り表（男子1〜4部・女子1〜2部）を取り、日別結果ページと突き合わせて日付・会場を補う。

2025年度以降は外部のNotionに掲載されており、ブラウザで描画しないと中身を取れないため対象にしていない。
読み取るのは大学名・スコア・順位表のみ（個人賞・得点王は読まない）。
"""
import datetime as dt
import re
import sys
import time
import unicodedata
import urllib.error
import urllib.request

from _hb import BinFetcher, finish_standings, save_league
from common import INTERVAL, UA, strip_tags

BASE = "https://www.asahi-net.or.jp/~zb3m-knk/"
FED = "関東学生ハンドボール連盟"
YEAR = 2024
SEASONS = {"autumn": ("秋季", "A", 700), "spring": ("春季", "S", 800)}
# 星取り表のページ（接頭辞 + 男女 + 部）。男子5部以下・女子3部以下は日別結果ページにしか載っていない
PAGES = [("m", d) for d in (1, 2, 3, 4)] + [("w", d) for d in (1, 2)]
HOLIDAYS = {dt.date(2024, 4, 29), dt.date(2024, 5, 3), dt.date(2024, 5, 4), dt.date(2024, 5, 5),
            dt.date(2024, 5, 6), dt.date(2024, 9, 16), dt.date(2024, 9, 23)}
WINDOWS = {"spring": (dt.date(2024, 4, 6), dt.date(2024, 6, 9)),
           "autumn": (dt.date(2024, 8, 31), dt.date(2024, 10, 20))}
nf = lambda s: unicodedata.normalize("NFKC", s).strip()


class OldFetcher(BinFetcher):
    def get_page(self, name):
        """ページを取得して文字コードを判定して文字列にする。無ければ None（404は再試行しない）。"""
        url = BASE + name
        key = "page:" + url
        if key in self._cache:
            return self._cache[key]
        wait = INTERVAL - (time.time() - self._last)
        if wait > 0:
            time.sleep(wait)
        self._last = time.time()
        try:
            with urllib.request.urlopen(urllib.request.Request(url, headers={"User-Agent": UA}), timeout=30) as r:
                raw = r.read()
            self.requests += 1
        except urllib.error.HTTPError as e:
            if e.code == 404:
                self._cache[key] = None
                return None
            raise
        try:
            txt = raw.decode("utf-8")
        except UnicodeDecodeError:
            txt = raw.decode("cp932", errors="replace")
        self._cache[key] = txt
        return txt


def parse_league_page(txt):
    """星取り表のページ → ブロックのリスト（A/Bの組がある場合は複数）。"""
    tables = [(m.start(), m.end(), m.group(0)) for m in re.finditer(r"<table.*?</table>", txt, re.S | re.I)]
    tables = [t for t in tables if "******" in t[2]]
    blocks = []
    for k, (s, e, tb) in enumerate(tables):
        nxt = tables[k + 1][0] if k + 1 < len(tables) else len(txt)
        trs = re.findall(r"<tr[^>]*>(.*?)</tr>", tb, re.S | re.I)
        rows = [[strip_tags(c) for c in re.findall(r"<td[^>]*>(.*?)</td>", tr, re.S | re.I)] for tr in trs]
        head = next(r for r in rows if "数" in r)
        data = [r for r in rows if any("******" in c for c in r)]
        n = len(data)
        title = nf(head[0]) if head else ""
        abbrs = [c.strip() for c in head[head.index("数") - n:head.index("数")]]
        blk = None
        m = re.search(r"[A-Z]$", title.replace("組", "").replace("グループ", ""))
        if m and re.search(r"[男女]子\d部[A-Z]", title):
            blk = m.group(0)
        # 最終順位の一覧（順位 → 正式な大学名）
        region = txt[e:nxt].replace("<br>", "\n").replace("<BR>", "\n")
        region = re.sub(r"</(p|tr|td|h\d|blockquote)>", "\n", region, flags=re.I)
        full = {}
        for ln in strip_tags_lines(region):
            m2 = re.match(r"(優勝|\d+位)\s*(\S+)", nf(ln))
            if m2:
                r = 1 if m2.group(1) == "優勝" else int(m2.group(1)[:-1])
                full.setdefault(r, m2.group(2))
        # 二次リーグの表（試合の列数が大学数と合わない）は対象外
        sc_re = re.compile(r"\d+\s*[○●△〇]\s*\d+")
        if any(sum(1 for c in r if "******" in c or sc_re.fullmatch(nf(c))) != n for r in data):
            continue
        rows_out, scores = [], {}
        for i, r in enumerate(data):
            rank = None
            m3 = re.match(r"(\d+)位", nf(r[0]))
            if m3:
                rank = int(m3.group(1))
            c0 = next(x for x, c in enumerate(r) if "******" in c)
            cells = r[c0 - i:c0 - i + n]
            wdl = next((x for x, c in enumerate(r) if re.fullmatch(r"\d+\s*-\s*\d+\s*-\s*\d+", nf(c))), None)
            w, d, l = [int(x) for x in re.findall(r"\d+", r[wdl])]
            games = int(nf(r[wdl - 1]))
            gf, ga, diff = (int(nf(r[wdl + 1])), int(nf(r[wdl + 2])), int(nf(r[wdl + 3])))
            pts = int(re.sub(r"\D", "", nf(r[wdl + 4])) or 0)
            rows_out.append({"abbr": r[1].strip(), "rank": rank, "w": w, "d": d, "l": l, "games": games,
                             "gf": gf, "ga": ga, "pts": pts})
            for j, c in enumerate(cells):
                m4 = re.fullmatch(r"(\d+)\s*([○●△])\s*(\d+)", nf(c).replace("〇", "○"))
                if m4:
                    scores[(i, j)] = (int(m4.group(1)), int(m4.group(3)), m4.group(2))
        blocks.append({"first_stage": "一次リーグ" in region or "１次リーグ" in region, "block": blk, "abbrs": abbrs, "rows": rows_out, "scores": scores, "full": full})
    return blocks


def strip_tags_lines(region):
    return [strip_tags(x) for x in re.split(r"\n", region) if strip_tags(x)]


def parse_daily(txt):
    """日別結果ページ → [(部の見出し, 会場, 略称A, 点A, 前半後半, 点B, 略称B)]"""
    t = txt.replace("<br>", "\n").replace("<BR>", "\n")
    t = re.sub(r"</(p|tr|td|th|h\d|blockquote|div|li)>|<(tr|p|br)[^>]*>", "\n", t, flags=re.I)
    t = re.sub(r"<[^>]+>", " ", t)
    import html as H
    lines = [nf(H.unescape(x)) for x in t.split("\n")]
    lines = [re.sub(r"\s+", " ", x) for x in lines if x.strip()]
    out, div, venue = [], None, None
    for ln in lines:
        mh = re.match(r"([男女]子\d部)(?: (.*?))?(?: ?星取り表)?$", ln)
        if mh and "(" not in ln:
            div, venue = mh.group(1), (mh.group(2) or "").replace("星取り表", "").strip() or None
            continue
        m = re.search(r"(\S+?) (\d+) \((\d+)\s*-\s*(\d+), (\d+)\s*-\s*(\d+)\) (\d+) (\S+)$", ln)
        if m and div:
            a_name = m.group(1).split()[-1]
            out.append((div, venue, a_name, int(m.group(2)),
                        [[int(m.group(3)), int(m.group(4))], [int(m.group(5)), int(m.group(6))]],
                        int(m.group(7)), m.group(8)))
    return out


def probe_days(season):
    a, b = WINDOWS[season]
    d = a
    while d <= b:
        if d.weekday() >= 5 or d in HOLIDAYS:
            yield d
        d += dt.timedelta(1)


def main():
    f = OldFetcher()
    ok = ng = 0
    for sea_en, (sea_jp, letter, base_order) in SEASONS.items():
        # 日別結果ページ（日付・会場・前半後半の点を補うため）
        daily = {}
        for d in probe_days(sea_en):
            try:
                txt = f.get_page(d.strftime("%Y%m%d.html"))
            except Exception as e:
                print(f"[warn] 日別ページ {d}: {e}", file=sys.stderr)
                continue
            if txt:
                for rec in parse_daily(txt):
                    daily.setdefault((rec[0], rec[2], rec[6], rec[3], rec[5]), (d, rec[1], rec[4]))
                    daily.setdefault((rec[0], rec[6], rec[2], rec[5], rec[3]), (d, rec[1], [h[::-1] for h in rec[4]]))
        for g, div in PAGES:
            name = f"{YEAR}{letter}{g}{div}.html"
            try:
                txt = f.get_page(name)
                if not txt:
                    raise RuntimeError("ページがありません")
                blocks = parse_league_page(txt)
            except Exception as e:
                print(f"[warn] 関東 {name} 取得・解析失敗: {e}", file=sys.stderr)
                ng += 1
                continue
            gname = "男子" if g == "m" else "女子"
            for bi, b in enumerate(blocks):
                names = []
                for r in b["rows"]:
                    names.append(b["full"].get(r["rank"], r["abbr"]) if r["rank"] else r["abbr"])
                ab2full = dict(zip(b["abbrs"], names))
                ab2full.update({r["abbr"]: nm for r, nm in zip(b["rows"], names)})
                blk = (b["block"] or "").lower()
                code = f"kanto-{g}-{div}{blk}-{YEAR}-{sea_en}"
                matches, warns = [], []
                n = len(names)
                dkey = f"{gname[0]}子{'１２３４５６７'[div - 1]}部"
                dkey = nf(dkey)
                for (i, j), (a, c, sym) in sorted(b["scores"].items()):
                    if i >= j:
                        continue
                    ab_i, ab_j = b["rows"][i]["abbr"], b["abbrs"][j]
                    dt_, venue, halves = daily.get((dkey, ab_i, ab_j, a, c), (None, None, None))
                    matches.append({"no": f"{i + 1}-{j + 1}", "id": f"{blk}{i + 1}-{j + 1}",
                                    "date": dt_.isoformat() if dt_ else None, "time": None, "venue": venue,
                                    "home": names[i], "away": names[j], "quarters": [], "halves": halves or [],
                                    "status": "played", "home_score": a, "away_score": c})
                    low = b["scores"].get((j, i))
                    if low and (low[0], low[1]) != (c, a):
                        warns.append(f"{names[i]}-{names[j]}: 表の上下で点が一致しない")
                standings = []
                for r, nm in zip(b["rows"], names):
                    standings.append({"team": nm, "rank": r["rank"], "wins": r["w"], "draws": r["d"],
                                      "losses": r["l"], "games": r["games"], "points": r["pts"],
                                      "goals_for": r["gf"], "goals_against": r["ga"]})
                standings.sort(key=lambda x: x["rank"])
                # 試合から数えた勝敗との照合
                for st in standings:
                    w = d = l = 0
                    for m in matches:
                        if st["team"] in (m["home"], m["away"]):
                            gf, ga = ((m["home_score"], m["away_score"]) if m["home"] == st["team"]
                                      else (m["away_score"], m["home_score"]))
                            w += gf > ga
                            l += gf < ga
                            d += gf == ga
                    if (w, d, l) != (st["wins"], st["draws"], st["losses"]):
                        warns.append(f"{st['team']}: 公式{st['wins']}-{st['draws']}-{st['losses']} / 試合から{w}-{d}-{l}")
                lab = f"{div}部" + (f"{b['block']}組" if b["block"] else "") + ("（一次リーグ）" if b["first_stage"] else "")
                group = f"関東{gname}リーグ {YEAR}年度{sea_jp}"
                meta = {"label": f"{lab}（{YEAR}{sea_jp}）", "name": f"{group} {lab}", "group": group, "gender": gname, "kind": "league",
                        "order": base_order + (0 if g == "m" else 50) + div * 2 + bi,
                        "season_year": YEAR, "season": sea_jp, "federation": FED,
                        "federation_url": BASE, "source_urls": [BASE + name],
                        "rank_from_official_list": True, "parse_warnings": warns}
                if save_league(code, meta, matches, finish_standings(standings)):
                    ok += 1
                dated = sum(1 for m in matches if m["date"])
                print(f"  {code:28s} 試合{len(matches):3d}(日付あり{dated}) 順位表{len(standings):3d}行 注意{len(warns)}")
                for w_ in warns:
                    print("     -", w_)
    print("関東(旧サイト):", {"ok": ok, "ng": ng, "requests": f.requests})


if __name__ == "__main__":
    main()

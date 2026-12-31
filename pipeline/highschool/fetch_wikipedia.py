# -*- coding: utf-8 -*-
"""ウインターカップの結果を、ウィキペディアの大会記事から読み取り、報道の結果一覧と照らし合わせて保存する。

使い方: python pipeline/highschool/fetch_wikipedia.py <作業フォルダ>
  作業フォルダに置くもの  wiki.txt（大会記事のウィキテキスト）、wiki.rev（版の番号）、
                          bbking.txt・nishispo-m.txt（報道の結果一覧を文字に直したもの）
保存するのは学校名・都道府県・回戦・日付・スコア・延長の有無。主催者の公式サイトからは取らない。
報道と食い違う試合や、どの報道でも確かめられない試合があれば、保存せずに止まる。fetch_all.py からは呼ばない。
"""
import json
import re
import sys
from pathlib import Path

if __name__ == "__main__":
    sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from highschool import school_slugs

OUT = Path(__file__).resolve().parents[2] / "data" / "highschool"
ARTICLE = "第79回全国高等学校バスケットボール選手権大会"
WIKI = "https://ja.wikipedia.org/w/index.php?title=" + ARTICLE + "&oldid="
NEWS = {"bbking": ("バスケットボールキング", "https://basketballking.jp/news/japan/fixed/648930.html"),
        "nishispo": ("西スポWEB OTTO!", "https://nishispo.nishinippon.co.jp/article/1059736")}
GENDERS = {"男子": "m", "女子": "w"}
ROUNDS = ["1回戦", "2回戦", "3回戦", "準々決勝", "準決勝", "決勝"]


def plain(s):
    s = re.sub(r"(?s)<ref.*?(?:</ref>|/>)", "", s)
    s = re.sub(r"\[\[(?:[^\]|]*\|)?([^\]]*)\]\]", r"\1", s)
    return s.replace("'''", "").strip()


def short(name):
    return re.sub(r"^県立", "", name.replace("高等学校", "").replace(" ", ""))


FORMAL = {short(n): n for n in school_slugs.SCHOOLS}


def parse_schools(text):
    """出場校の表 → {性別: {校名: 都道府県}}"""
    out = {"男子": {}, "女子": {}}
    table = text.split("== 出場校 ==")[1].split("== 試合結果 ==")[0]
    for row in table.split("\n|-")[3:]:
        cells = [plain(c) for line in row.split("\n") if line.startswith("|") and not line.startswith("|}")
                 for c in re.split(r"\|\|", line.lstrip("|"))]
        if len(cells) != 5:
            raise ValueError(f"出場校の表を読めない: {cells}")
        for gender, cell in (("男子", cells[1]), ("女子", cells[3])):
            m = re.fullmatch(r"(.+?)(?:（(.+?[都道府県])）)?", cell)
            pref = m.group(2) or re.sub(r"\d+$", "", cells[0])
            if not re.search(r"[都道府県]$", pref) or m.group(1) in out[gender]:
                raise ValueError(f"都道府県を読めない、または重複: {cells}")
            out[gender][m.group(1)] = pref
    return out


def parse_games(text, schools):
    games = {}
    body = text.split("== 試合結果 ==")[1].split("== 大会ベスト5 ==")[0]
    parts = re.split(r"===\s*(男子|女子)\s*===", body)[1:]
    for gender, part in zip(parts[::2], parts[1::2], strict=True):
        ms = []

        def add(rnd, day, a, sa, b, sb, ot):
            n = sum(m["round"] == rnd for m in ms) + 1
            ms.append({"id": f"r{ROUNDS.index(rnd) + 1}-{n:02d}", "date": f"2026-12-{int(day):02d}", "round": rnd,
                       "home": FORMAL[a], "home_pref": schools[gender][a], "away": FORMAL[b], "away_pref": schools[gender][b],
                       "home_score": int(sa), "away_score": int(sb), "ot": ot})
        rounds = re.split(r"(?m)^;(.+)$", part)[1:]
        for rnd, sec in zip(rounds[::2], rounds[1::2], strict=True):
            if rnd == "決勝":
                f = {k: plain(v) for k, v in re.findall(r"\|(team1|team2|score1|score2)=([^|\n]+)", sec)}
                add(rnd, re.search(r"date=12月(\d+)日", sec).group(1), f["team1"], f["score1"], f["team2"], f["score2"], "OT" in sec)
                continue
            for row in sec.split("\n|-")[1:]:
                day = re.search(r"\|(\d+)日", row).group(1)
                for cell in row.split("||align=center|")[1:]:
                    cell = plain(cell.split("\n")[0])
                    if cell == "―":
                        continue
                    m = re.fullmatch(r"(.+?) (\d+) - (\d+) (.+?)(（OT）)?", cell)
                    if not m:
                        raise ValueError(f"試合を読めない: {cell}")
                    add(rnd, day, m[1], m[2], m[4], m[3], bool(m[5]))
        games[gender] = ms
    return games


def check(games):
    """勝ち抜き戦として筋が通るか。負けた学校は次の回戦に出ず、優勝校以外は1回ずつ負ける。"""
    n = len({g[k] for g in games for k in ("home", "away")})
    assert len(games) == n - 1, (len(games), n)
    lost = set()
    for r in ROUNDS:
        ms = [g for g in games if g["round"] == r]
        names = [g[k] for g in ms for k in ("home", "away")]
        assert len(names) == len(set(names)) and not lost & set(names), r
        for g in ms:
            a, b = g.get("pk") or (g["home_score"], g["away_score"])
            assert a != b and (not g.get("pk") or g["home_score"] == g["away_score"]), g["id"]
            lost.add(g["home"] if a < b else g["away"])
    assert len(lost) == n - 1


def alike(label, name):
    """報道の略した校名（福大大濠、高松商など）が、その学校を指すか。字の並びが順に含まれるかで見る。"""
    norm = lambda s: s.replace("国学院", "國學院").replace("ケ", "ヶ").replace("駒沢", "駒澤").replace("高校", "").replace("付", "附")
    it = iter(norm(short(name)))
    return all(c in it for c in norm(label))


def news_bbking(text):
    """[(日付, 校名, 得点, 校名, 得点, 県, 県, 延長)]。一覧の「試合終了」の行ごとに読む。"""
    out = []
    pat = (r"12月(\d+)日（.）[^\n]*試合終了([^\n]*)\n([^\n]+)\n(\d+) – (\d+)\n([^\n]+)\n"
           r"([^\n｜]+[都道府県])｜[^\n]*＝(\d+)\n([^\n｜]+[都道府県])｜[^\n]*＝(\d+)")
    for d, note, a, sa, sb, b, pa, ta, pb, tb in re.findall(pat, text):
        if (sa, sb) == (ta, tb):
            out.append((f"2026-12-{int(d):02d}", a, int(sa), b, int(sb), pa, pb, "OT" in note))
    return out


def compare_bbking(games, rows):
    ok, ng = set(), []
    for i, g in enumerate(games):
        for d, a, sa, b, sb, pa, pb, ot in rows:
            for x, sx, px, y, sy, py in ((a, sa, pa, b, sb, pb), (b, sb, pb, a, sa, pa)):
                if d == g["date"] and px == g["home_pref"] and py == g["away_pref"] and alike(x, g["home"]) and alike(y, g["away"]):
                    if (sx, sy, ot) == (g["home_score"], g["away_score"], g["ot"]):
                        ok.add(i)
                    else:
                        ng.append((g["home"], g["away"], g["home_score"], g["away_score"], sx, sy, ot))
    return ok, ng


def compare_nishispo(games, text):
    """「A（県）72－47 B（県）」の並びを、回戦ごとに照らし合わせる。"""
    ok, ng = set(), []
    body = text[text.find("1回戦（以下"):text.find("おすすめ関連記事")].replace("岡山理科大府", "岡山理大附")    # 記事側の誤字
    parts = re.split(r"(?m)^(1回戦|2回戦|3回戦|準々決勝|準決勝|決勝)[^\n]*$", body)[1:]
    for rnd, sec in zip(parts[::2], parts[1::2], strict=True):
        rows = re.findall(r"([^\s（）★]+)(?:（[^）]*）)?[★\s]*(\d{2,3})－(\d{2,3})[★\s]*([^\s（）★]+)", sec)
        for i, g in enumerate(games):
            if g["round"] != rnd:
                continue
            for x, sx, sy, y in rows:
                for (l, sl), (r, sr) in (((x, sx), (y, sy)), ((y, sy), (x, sx))):
                    if alike(l, g["home"]) and alike(r, g["away"]):
                        if (int(sl), int(sr)) == (g["home_score"], g["away_score"]):
                            ok.add(i)
                        else:
                            ng.append((rnd, g["home"], g["away"], sl, sr))
    return ok, ng


def main():
    work = Path(sys.argv[1])
    read = lambda n: (work / n).read_text(encoding="utf-8")
    wiki, rev = read("wiki.txt"), read("wiki.rev").strip()
    schools = parse_schools(wiki)
    games = parse_games(wiki, schools)
    rows = news_bbking(read("bbking.txt"))
    print("バスケットボールキングで読めた試合", len(rows))
    stop = False
    for gender, code in GENDERS.items():
        ms = games[gender]
        check(ms)
        assert {g[k] for g in ms for k in ("home", "away")} == {FORMAL[n] for n in schools[gender]}
        done = {}
        done["bbking"], ng = compare_bbking(ms, rows)
        if gender == "男子":
            done["nishispo"], ng2 = compare_nishispo(ms, read("nishispo-m.txt"))
            ng += ng2
        rest = [ms[i] for i in range(len(ms)) if not any(i in s for s in done.values())]
        print(gender, len(ms), "試合", {k: len(v) for k, v in done.items()}, "食い違い", ng,
              "未確認", [(g["round"], g["home"], g["home_score"], g["away_score"], g["away"]) for g in rest])
        if ng or rest:
            stop = True
            continue
        data = {"code": f"wintercup-2026-{code}", "sport": "basketball", "gender": gender, "year": 2026,
                "name": f"ウインターカップ2026 {gender}", "full_name": ARTICLE,
                "sources": [["ウィキペディアの大会記事", WIKI + rev]] + [list(NEWS[k]) for k in done],
                "checked": {k: len(v) for k, v in done.items()}, "matches": ms}
        (OUT / f"{data['code']}.json").write_text(json.dumps(data, ensure_ascii=False, indent=1), encoding="utf-8")
    if stop:
        sys.exit("確かめられない試合があるため、その性別は保存していません。")


if __name__ == "__main__":
    main()

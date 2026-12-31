# -*- coding: utf-8 -*-
"""高校サッカーと高校野球の結果を、ウィキペディアの大会記事から読み取り、報道の結果一覧と照らし合わせて保存する。

使い方: python pipeline/highschool/fetch_soccer_baseball.py <作業フォルダ>
  作業フォルダに置くもの  soccer104.txt・bb108.txt（ウィキテキスト）、同じ名前の .rev（版の番号）、
                          fch・goal・bch1〜3・rese・hbn の .news（報道のページを文字に直したもの）
保存するのは学校名・都道府県・回戦・日付・スコア・PK戦・延長。選手名と、主催者の公式サイトの内容は扱わない。
どの報道でも確かめられない試合や、説明のつかない食い違いがあれば、保存せずに止まる。終わった大会に使う。
"""
import json
import re
import sys
from pathlib import Path

if __name__ == "__main__":
    sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from highschool import school_slugs
from highschool.fetch_wikipedia import OUT, ROUNDS, alike, check, plain

WIKI = "https://ja.wikipedia.org/w/index.php?title={}&oldid={}"
SOURCES = {"fch": ("フットボールチャンネル", "https://www.footballchannel.jp/2026/01/12/post826641/"),
           "goal": ("GOAL", "https://www.goal.com/jp/jp/%E3%83%AA%E3%82%B9%E3%83%88/"
                            "all-japan-high-school-soccer-tournament-schedule-results-2025/bltc2fe8d7140ba41bf"),
           "rese": ("リセマム", "https://resemom.jp/article/2026/08/22/87256.html"),
           "bch": ("ベースボールチャンネル", "https://www.baseballchannel.jp/etc/278481/"),
           "hbn": ("高校野球ドットコム", "https://www.hb-nippon.com/articles/16142")}
# 一覧の側の誤りと確かめたもの: (一覧, 学校, 学校, 一覧の得点) → 別の報道の (ファイル, その中の文字)
KNOWN = {("bch", "履正社高等学校", "享栄高等学校", (6, 1)): ("hbn", "履正社\n6－2")}
SPECIAL = {"早稲田大学系属早稲田実業学校初等部・中等部・高等部": "早稲田大学系属早稲田実業学校高等部",
           "神村学園初等部・中等部・高等部": "神村学園高等部",
           "岡山学芸館清秀中学校・岡山学芸館高等学校": "岡山学芸館高等学校",
           "東福岡自彊館中学校・東福岡高等学校": "東福岡高等学校",
           "霞ヶ浦高等学校附属中学校・霞ヶ浦高等学校": "霞ヶ浦高等学校",
           "智辯学園和歌山小学校・中学校・高等学校": "智辯学園和歌山高等学校"}


def formal(title):
    """ウィキペディアの記事名 → 登録してある高校の正式名"""
    t = SPECIAL.get(title) or re.sub(r" \(.+\)$", "", title)
    t = re.sub(r"^(?:北海道|東京都|京都府|大阪府|.{2,3}県)立", "県立", t)
    t = re.sub(r"(?:中学校・|中学・|中・|中学)高等学校$|高等学校・?(?:附属|付属)?中学校$", "高等学校", t)
    if t not in school_slugs.SCHOOLS:
        raise KeyError(f"登録のない学校: {title} → {t}")
    return t


def pref_of(label):
    label = re.sub(r"[AB]$", "", label)
    label = {"北北海道": "北海道", "南北海道": "北海道", "東東京": "東京", "西東京": "東京"}.get(label, label)
    if label == "北海道":
        return label
    return label.rstrip("都府県") + {"東京": "都", "京都": "府", "大阪": "府"}.get(label, "県") if label != "京都" else "京都府"


def game(games, rnd, date, a, sa, b, sb, schools, **more):
    n = sum(g["round"] == rnd for g in games) + 1
    games.append({"id": f"r{ROUNDS.index(rnd) + 1}-{n:02d}", "date": date, "round": rnd,
                  "home": schools[a][0], "home_pref": schools[a][1], "away": schools[b][0], "away_pref": schools[b][1],
                  "home_score": int(sa), "away_score": int(sb), "ot": False, **more})


def soccer(text):
    schools = {}
    for row in text.split("== 出場チーム ==")[1].split("=== 宮城県代表")[0].split("\n|-")[1:]:
        c = [x[1:].strip() for x in row.strip().split("\n") if x.startswith("|") and not x.startswith("|}")]
        if len(c) >= 2:
            m = re.fullmatch(r"\[\[([^\]|]+)\|([^\]]+)\]\]", c[1])
            schools[m[2]] = (formal(m[1]), pref_of(plain(c[0])))
    games = []
    for rnd in ROUNDS:
        sec = re.search(rf"(?s)\n=== {rnd} ===\n(.*?)(?=\n==)", text)[1]
        for box in sec.split("{{Footballbox")[1:]:
            f = dict(re.findall(r"(?m)^\| *(\w+) *= *(.*?) *$", box))
            d = re.search(r"(\d+)年(\d+)月(\d+)日", f["date"])
            sa, sb = re.fullmatch(r"(\d+) - (\d+)", f["score"]).groups()
            pk = re.findall(r"\d+", f.get("penaltyscore", ""))
            game(games, rnd, f"{int(d[1])}-{int(d[2]):02d}-{int(d[3]):02d}", f["team1"], sa, f["team2"], sb, schools,
                 **({"pk": [int(x) for x in pk]} if pk else {}))
            g = games[-1]
            s = g.get("pk") or (g["home_score"], g["away_score"])
            assert (s[0] > s[1]) == (f["winner"] == "1"), g
    return {v[0] for v in schools.values()}, games


def baseball(text):
    schools = {}
    table = text.split("== 代表校 ==")[1].split("== 組み合わせ・試合結果 ==")[0]
    for label, title, name in re.findall(r"\[\[全国高等学校野球選手権[^|]+\|([^\]]+)\]\]\s*\|\|\s*\[\[([^\]|]+)\|([^\]]+)\]\]", table):
        schools[name] = (formal(title), pref_of(label))
    games = []
    day = lambda s: "2026-08-{:02d}".format(int(re.search(r"8月(\d+)日", s)[1]))
    innings = lambda s: {"innings": int(re.search(r"延長(\d+)回", s)[1]), "ot": True} if "延長" in s else {}

    def add(rnd, *a, note=""):
        game(games, rnd, *a, schools)
        games[-1].update(innings(note))
    body = text.split("=== 1回戦 - 3回戦 ===")[1].split("=== 準々決勝 ===")[0]
    for rnd in ROUNDS[:3]:
        for sec in re.findall(rf"(?s)\|RD\d={rnd}\n(.*?)(?=\n\|RD|\n}}}})", body):
            for line in sec.split("\n"):
                c = [plain(x) for x in line.split("|")[1:]]
                if any(c):
                    add(rnd, day(c[0]), c[1], c[2].rstrip("x"), c[3], c[4].rstrip("x"), note=c[0])
    for rnd in ROUNDS[3:5]:
        sec = text.split(f"=== {rnd} ===")[1].split("\n|}")[0]
        d = day(sec)
        for a, sa, sb, b, rest in re.findall(r"第\d試合\|\|([^|]+)\|\|(\d+)x? - (\d+)x?\|\|([^|]+)\|\|([^\n]*)", sec):
            add(rnd, d, a, sa, b, sb, note=rest.split("||")[0])
    f = dict(re.findall(r"\|(Date|Road|Home|RR|HR)=([^|\n]*)", text.split("=== 決勝 ===")[1].split("{{野球打順一覧")[0]))
    add("決勝", day(f["Date"]), f["Road"], f["RR"], f["Home"], f["HR"])
    return {v[0] for v in schools.values()}, games


# ---- 報道の一覧。[(日付か回戦, 校名, 得点, 校名, 得点, PK)]
def news_fch(t):
    out, d = [], None
    for line in t.split("\n"):
        if m := re.match(r"(\d{4})年(\d+)月(\d+)日", line):
            d = f"{m[1]}-{int(m[2]):02d}-{int(m[3]):02d}"
        elif m := re.match(r"\d+:\d+ (.+?)（.+?） (\d+)-(\d+)(?:（PK[：: ]*(\d+)-(\d+)）)? (.+?)（", line):
            out.append((d, m[1], int(m[2]), m[6], int(m[3]), [int(m[4]), int(m[5])] if m[4] else None))
    return out


def news_goal(t):
    out, rnd = [], None
    t = re.sub("[ｰ：]", lambda m: "-" if m[0] == "ｰ" else ":", t[t.find("トーナメント表\n1回戦"):])
    for line in t.split("\n"):
        if line.replace("決勝戦", "決勝") in ROUNDS:
            rnd = line.replace("決勝戦", "決勝")
        elif m := re.fullmatch(r"(\S+) (\d+)-(\d+) (\S+)", line):
            out.append([rnd, m[1], int(m[2]), m[4], int(m[3]), None])
        elif m := re.fullmatch(r"［PK:(\d+)-(\d+)］", line):
            out[-1][5] = [int(m[1]), int(m[2])]
    return out


def news_baseball(t):
    out, d = [], None
    pat = (r"(?P<d>8月\d+日)[（(].[^\n]*【第\d+日】|【第\d+日】(?P<e>8月\d+日)"
           r"|(?m:^)(?P<a>[^\n（）»]+)（[^）]+）\n?(?P<sa>\d+)\n?[-ー]\n?(?P<sb>\d+)\n?(?P<b>[^\n（）]+)（")
    for m in re.finditer(pat, t):
        if m["d"] or m["e"]:
            d = "2026-08-{:02d}".format(int(re.search(r"月(\d+)", m["d"] or m["e"])[1]))
        else:
            out.append((d, m["a"], int(m["sa"]), m["b"], int(m["sb"]), None))
    return out


def compare(games, rows):
    """→ (一致した試合の番号, 食い違い[(学校, 学校, 記事の得点, 報道の得点)])"""
    ok, ng = set(), []
    for i, g in enumerate(games):
        for key, a, sa, b, sb, pk in rows:
            if key not in (g["date"], g["round"]):
                continue
            for x, sx, y, sy, p in ((a, sa, b, sb, pk), (b, sb, a, sa, pk and pk[::-1])):
                if alike(x, g["home"]) and alike(y, g["away"]):
                    if (sx, sy, p) == (g["home_score"], g["away_score"], g.get("pk")):
                        ok.add(i)
                    else:
                        ng.append((g["home"], g["away"], (g["home_score"], g["away_score"]), (sx, sy)))
    return ok, ng


# 野球の大会名は「大会に関する情報の提供」まで含めて商標登録されているため、ページ名には説明の形を使う
CUPS = [{"file": "soccer104", "parse": soccer, "news": {"fch": (["fch"], news_fch), "goal": (["goal"], news_goal)},
         "meta": {"code": "senshuken-2025", "sport": "soccer", "gender": "", "year": 2025,
                  "name": "全国高校サッカー選手権 2025年度", "full_name": "第104回全国高等学校サッカー選手権大会"}},
        {"file": "bb108", "parse": baseball, "news": {"rese": (["rese"], news_baseball), "bch": (["bch1", "bch2", "bch3"], news_baseball)},
         "meta": {"code": "senshuken-2026", "sport": "baseball", "gender": "", "year": 2026,
                  "name": "高校野球 2026年夏の全国大会", "full_name": "第108回全国高等学校野球選手権大会"}}]


def main():
    work = Path(sys.argv[1])
    read = lambda n: (work / n).read_text(encoding="utf-8")
    stop = False
    for cup in CUPS:
        names, games = cup["parse"](read(cup["file"] + ".txt"))
        check(games)
        assert {g[k] for g in games for k in ("home", "away")} == names
        done, bad, extra = {}, [], []
        for key, (files, fn) in cup["news"].items():
            done[key], ng = compare(games, fn("\n".join(read(f + ".news") for f in files)))
            for x in ng:
                known = KNOWN.get((key, x[0], x[1], x[3]))
                if known and known[1] in read(known[0] + ".news"):
                    extra.append(known[0])
                else:
                    bad.append((key, *x))
        rest = [g for i, g in enumerate(games) if not any(i in s for s in done.values())]
        print(cup["meta"]["name"], len(games), "試合", len(names), "校", {k: len(v) for k, v in done.items()},
              "食い違い", bad, "確認済みの一覧の誤り", len(extra), "未確認", rest,
              "PK", sum("pk" in g for g in games), "延長", sum(g["ot"] for g in games))
        for key, s in done.items():
            print("  ", key, "で見つからない試合", [(g["id"], g["home"], g["away"]) for i, g in enumerate(games) if i not in s])
        if bad or rest:
            stop = True
            continue
        data = {**cup["meta"], "sources": [["ウィキペディアの大会記事", WIKI.format(cup["meta"]["full_name"], read(cup["file"] + ".rev").strip())]]
                + [list(SOURCES[k]) for k in [*done, *extra]], "checked": {k: len(v) for k, v in done.items()}, "matches": games}
        (OUT / f"{data['sport']}-{data['code']}.json").write_text(json.dumps(data, ensure_ascii=False, indent=1), encoding="utf-8")
    if stop:
        sys.exit("確かめられない試合があるため、その大会は保存していません。")


if __name__ == "__main__":
    main()

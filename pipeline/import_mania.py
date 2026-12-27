# -*- coding: utf-8 -*-
"""マニア7サイトの公開リポジトリ（main の data/）を読み、このサイトの data/<sport>/ の形に変換する。

使い方:
  python pipeline/import_mania.py                    GitHub から取得（認証なし。ファイルは展開しない）
  python pipeline/import_mania.py --src DIR          DIR/<repo>/data/ から読む
  python pipeline/import_mania.py lacrosse yacht     競技を指定

1競技の失敗はほかの競技を止めず、失敗した競技は既存データのまま残す。
取り込みが0件、または前回の半分未満のときは書き込まない。
中身が fetched_at 以外同じ大会は書き換えない。
"""
import io
import json
import re
import shutil
import sys
import tarfile
import traceback
import unicodedata
import urllib.request
from collections import Counter
from datetime import datetime, timedelta, timezone
from pathlib import Path
from urllib.parse import urlsplit

sys.path.insert(0, str(Path(__file__).resolve().parent))
from mania_names import formal, is_joint, is_placeholder  # noqa: E402

DATA = Path(__file__).resolve().parent.parent / "data"
JST = timezone(timedelta(hours=9))
OWNER = "tkoba-piecetimes"
# 生成後の点検（check_site.py）で公開が止まらないように、備考・会場にこれらの語があれば載せない
BAD_WORDS = ("自動", "協賛", "TUNAKARE", "唯一", "だけ", "準備中")

MANIA_NAMES = {"lacrosse": "ラクロスマニア", "baseball": "ベースボールマニア", "soccer": "サッカーマニア",
               "rugby": "ラグビーマニア", "rowing": "ローイングマニア", "yacht": "ヨットマニア",
               "amefoot": "アメフトマニア"}

SPORTS = {  # sport: (repo, domain, 種類)
    "lacrosse": ("tsunakare-clubs", "lacrossemania.jp", "league"),
    "baseball": ("baseballmania", "baseballmania.jp", "league"),
    "soccer": ("soccermania", "soccermania.jp", "league"),
    "rugby": ("rugbymania", "rugbymania.jp", "league"),
    "rowing": ("rowingmania", "rowingmania.jp", "meet"),
    "yacht": ("yachtmania", "yachtmania.jp", "meet"),
    "amefoot": ("amefootmania", "amefootmania.jp", "league"),
}

FEDERATION_URL = {
    "東北サッカー協会": "https://www.jfa.jp/",
}


# ---------------------------------------------------------------- source

def read_remote(repo):
    """main の tar.gz をメモリ上で開き、data/ 以下の JSON を {相対パス: 中身} で返す。"""
    url = f"https://codeload.github.com/{OWNER}/{repo}/tar.gz/refs/heads/main"
    req = urllib.request.Request(url, headers={"User-Agent": "sports-site-import"})
    with urllib.request.urlopen(req, timeout=120) as r:
        blob = r.read()
    out = {}
    with tarfile.open(fileobj=io.BytesIO(blob), mode="r:gz") as tar:
        for m in tar:
            parts = m.name.split("/", 2)
            if m.isfile() and len(parts) == 3 and parts[1] == "data" and parts[2].endswith(".json"):
                out[parts[2]] = json.loads(tar.extractfile(m).read().decode("utf-8-sig"))
    return out


def read_dir(src, repo):
    root = Path(src) / repo / "data"
    if not root.is_dir():
        raise FileNotFoundError(root)
    return {p.relative_to(root).as_posix(): json.loads(p.read_text(encoding="utf-8-sig"))
            for p in root.rglob("*.json")}


# ---------------------------------------------------------------- helpers

def jst(stamp):
    """取得時刻を日本時間の ISO 表記にそろえる（時差の指定がないものは日本時間とみなす）。"""
    if not stamp:
        return datetime.now(JST).isoformat(timespec="seconds")
    d = datetime.fromisoformat(stamp)
    d = d.replace(tzinfo=JST) if d.tzinfo is None else d.astimezone(JST)
    return d.isoformat(timespec="seconds")


def site_root(name, url):
    if name in FEDERATION_URL:
        return FEDERATION_URL[name]
    u = urlsplit(url)
    return f"{u.scheme}://{u.netloc}/"


def clean_text(s):
    s = (s or "").strip()
    return "" if any(w in s for w in BAD_WORDS) else s


def clean_time(t):
    t = unicodedata.normalize("NFKC", t or "").strip()
    return t if re.fullmatch(r"\d{1,2}:\d{2}", t) else None


def clean_venue(v):
    v = clean_text(v)
    return None if v in ("", "未定", "ー", "-") else v


def to_int(v):
    if v is None or v == "":
        return None
    return int(str(v).replace("+", "").replace("−", "-"))


def warn(sport, msg):
    print(f"[warn] {sport}: {msg}")


def make_match(sport, code, m, mid, mania_url=None, **extra):
    home, away = formal(sport, m.get("home"), code), formal(sport, m.get("away"), code)
    status = m.get("status") or ("played" if m.get("home_score") is not None else "scheduled")
    played = status == "played" and m.get("home_score") is not None and m.get("away_score") is not None
    if status == "played" and not played:
        status = "unscored"
    note = clean_text(m.get("note"))
    raw_time = (m.get("time") or "").strip()
    if not note and "終了" in raw_time:
        note = clean_text(raw_time)
    out = {"no": mid, "id": mid, "date": m.get("date") or None, "time": clean_time(m.get("time")),
           "venue": clean_venue(m.get("venue")), "home": home, "away": away, "quarters": [],
           "status": status, "home_score": m.get("home_score") if played else None,
           "away_score": m.get("away_score") if played else None, "note": note}
    if mania_url:
        out["mania_url"] = mania_url
    out.update(extra)
    return out


def dedupe(sport, code, matches):
    """正式名称にそろえた結果まったく同じになった試合を1件にし、id の重複には番号を足す。"""
    seen, ids, out = set(), Counter(), []
    for m in matches:
        key = (m["date"], m["time"], m["home"], m["away"], m["home_score"], m["away_score"], m.get("round"))
        if key in seen:
            warn(sport, f"{code}: 同じ試合を1件にまとめた {m['date']} {m['home']} - {m['away']}")
            continue
        seen.add(key)
        ids[m["id"]] += 1
        if ids[m["id"]] > 1:
            m["id"] = m["no"] = f'{m["id"]}-{ids[m["id"]]}'
        out.append(m)
    return out


def team_names(standings, matches):
    out = []
    for n in [r["team"] for r in standings] + [x for m in matches for x in (m["home"], m["away"])]:
        if not is_placeholder(n) and n not in out:
            out.append(n)
    return out


# ---------------------------------------------------------------- league sports

PLAYOFF_WORDS = ("プレーオフ", "入れ替え", "入替", "準決勝", "決勝", "ワイルドカード", "順位決定")
LACROSSE_REGIONS = ["kanto", "kansai", "tokai", "hokkaido", "tohoku", "chushikoku", "kyushu"]
BASEBALL_FEDS = ["rikudai", "tohto", "shintokyo", "chugoku", "hanshin"]
SOCCER_REGIONS = ["kanto", "kansai", "tohoku", "hokushinetsu"]
RUGBY_CODES = ["kanto-taiko-a", "kanto-taiko-b", "kanto-league-1", "kanto-league-2", "kansai-a", "kansai-b",
               "kyushu-a", "kyushu-b", "kyushu-c", "kyushu-d"]


def block_suffix(block, i):
    b = unicodedata.normalize("NFKC", block)
    if "二次上位" in b:
        return "2nd-upper"
    if "二次チャレンジ" in b:
        return "2nd-challenge"
    div = re.search(r"(\d)部", b)
    blk = re.search(r"([A-Z])ブロック", b)
    s = (div.group(1) if div else "") + (blk.group(1).lower() if blk else "")
    return s or f"b{i + 1}"


def league_meta(sport, code, src):
    """大会の group / label / name / order と、連盟の名前。"""
    region, gender = src.get("region"), src.get("gender") or "男子"
    fed = src.get("source")
    if sport == "lacrosse":
        r = code.split("-")[0]
        order = LACROSSE_REGIONS.index(r) * 1000 + (0 if gender == "男子" else 500)
        return f"{region}{gender}リーグ", "リーグ戦", f"{region}{gender}", gender, order, fed
    if sport == "baseball":
        key = re.match(r"[a-z]+", code).group(0)
        season, div = src.get("season_name") or "", src.get("division") or ""
        group = src.get("competition") or fed
        label = f'{src["season_year"]}年度{season} {div}'.strip() + ("" if div else "リーグ戦")
        dv = re.search(r"\d", div)
        order = (BASEBALL_FEDS.index(key) * 1000 + (0 if src.get("season_code") == "aki" else 500)
                 + (int(dv.group(0)) * 10 if dv else 0) + (1 if "西" in div else 0))
        return group, label, group.replace("連盟", ""), "男子", order, fed
    if sport == "soccer":
        div = re.search(r"(\d)部", src["league"]).group(1)
        order = SOCCER_REGIONS.index(code.split("-")[0]) * 1000 + int(div) * 10
        return f"{region}{gender}リーグ", f"{div}部", f"{region}{gender}", gender, order, fed
    if sport == "rugby":
        label = re.sub(r"^(関東大学|関西大学ラグビー|九州)", "", src["league"])
        return (f"{region}{gender}リーグ", label, f"{region}{gender}", gender,
                RUGBY_CODES.index(code) * 100 if code in RUGBY_CODES else 9000, fed)
    # amefoot
    return "関東学生リーグ", src["league"], "関東学生", "男子", 0 if code == "top8" else 100, fed


def standing_row(sport, code, r):
    out = {"team": formal(sport, r["team"], code), "rank": r.get("rank"), "wins": r.get("wins"),
           "losses": r.get("losses"), "draws": r.get("draws"), "games": r.get("games"),
           "points": r.get("points"), "goals_for": r.get("goals_for", r.get("gf")),
           "goals_against": r.get("goals_against", r.get("ga")), "goal_diff": to_int(r.get("goal_diff")),
           "win_rate_is_computed": False}
    pct = r.get("win_pct")
    if pct not in (None, "", "-"):
        pct = str(pct)
        out["win_rate"] = out["win_rate_official"] = "0" + pct if pct.startswith(".") else pct
    out = {k: v for k, v in out.items() if v is not None}
    if sport == "baseball" and code.startswith("hanshin"):
        out["rank_inferred"] = True  # 阪神大学野球連盟の表には順位の欄がない
    return out


def is_computed(sport, code, src):
    """順位表が公式の表ではなく、試合結果からの集計かどうか。"""
    if sport == "lacrosse":
        return True
    if sport == "soccer":
        return not code.startswith("kansai")
    if sport == "rugby":
        return src.get("standings_kind") != "official"
    return False


def convert_leagues(sport, files, domain):
    out = {}
    cross_seen = set()  # 入れ替え戦などは両方の区分の資料に載るため、競技全体で1件にする
    codes = sorted({p.split("/")[1] for p in files if p.startswith("leagues/") and p.endswith("/meta.json")
                    and len(p.split("/")) == 3 and not p.split("/")[1].startswith("_")})
    for code in codes:
        base = f"leagues/{code}/"
        src, matches, standings = (files[base + n] for n in ("meta.json", "matches.json", "standings.json"))
        group, label, stem, gender, order, fed = league_meta(sport, code, src)
        season = src.get("season_name") or ""
        year = src["season_year"]
        mania = f"https://{domain}/{code}/"
        su = src.get("standings_source_url")
        urls = [src["source_url"]] + ([su] if su and su != src["source_url"] else [])
        common = {"gender": gender, "season_year": year, "federation": fed,
                  "federation_url": site_root(fed, src["source_url"]), "source_urls": urls,
                  "rank_from_order": False, "fetched_at": jst(src.get("fetched_at")), "mania_url": mania}
        if season:
            common["season"] = season
        blocks = [b for b, rows in standings.items() if rows]
        # 2チーム以下の「ブロック」は区分の付け違いとみて本体にまとめ、順位表は載せない（集計が欠けるため）
        stray = [b for b in blocks if len(standings[b]) <= 2]
        no_table = bool(stray) and len(blocks) > len(stray)
        if no_table:
            blocks = [b for b in blocks if b not in stray]
            main_block = max(blocks, key=lambda b: len(standings[b]))
            matches = [dict(m, category=main_block) if m.get("category") in stray else m for m in matches]
            standings = {b: ([] if b == main_block else standings[b]) for b in blocks}
            warn(sport, f"{code}: {stray} を {main_block} にまとめ、順位表は載せない")
        # 「(女子)〇〇大学」のように反対の性別を示す試合は、もう一方の資料にも載っているため外す
        other = "女子" if gender == "男子" else "男子"
        matches = [m for m in matches
                   if f"({other})" not in unicodedata.normalize("NFKC", f'{m.get("home")}{m.get("away")}')]
        buckets = {b: [] for b in blocks} or {"総合": []}
        playoff = []
        single = len(buckets) == 1
        for m in matches:
            cat = m.get("category") or ""
            if cat in buckets:
                buckets[cat].append(m)
            elif any(w in cat for w in PLAYOFF_WORDS):
                playoff.append(m)
            elif single:
                buckets[next(iter(buckets))].append(m)
            else:
                playoff.append(m)

        # 公式の順位表にないチームとの試合は、区分をまたぐ入れ替え戦などとして分ける
        for b, ms in buckets.items():
            members = {formal(sport, r["team"], code) for r in standings.get(b, [])}
            if not members or is_computed(sport, code, src):
                continue
            cross = [m for m in ms if formal(sport, m["home"], code) not in members
                     or formal(sport, m["away"], code) not in members]
            playoff += cross
            buckets[b] = [m for m in ms if m not in cross]
        kept = []
        for m in playoff:
            key = (gender, m.get("date"), formal(sport, m["home"], code), formal(sport, m["away"], code),
                   m.get("home_score"), m.get("away_score"))
            if key not in cross_seen:
                cross_seen.add(key)
                kept.append(m)
        playoff = kept

        def build(lcode, llabel, lname, lorder, ms, rows, **extra):
            if not ms and not rows:
                return
            conv = dedupe(sport, lcode, [make_match(sport, code, m, m["id"], f"{mania}matches/{m['id']}/")
                                         for m in ms])
            stand, seen = [], []
            for r in rows:
                x = standing_row(sport, code, r)
                if x not in seen and not any(
                        y["team"] == x["team"] and y.get("games") == 0 == x.get("games") for y in stand):
                    seen.append(x)
                    stand.append(x)
            stand.sort(key=lambda x: (x.get("rank") is None, x.get("rank") or 0))
            names = [x["team"] for x in stand]
            if len(set(names)) != len(names):
                warn(sport, f"{lcode}: 同じ大学が順位表に2行あるため、順位表は載せない")
                stand = []
                extra.pop("standings_computed", None)
            meta = dict(common, label=llabel, name=lname, group=group, kind="league", order=lorder, code=lcode)
            meta.update(extra)
            out[lcode] = {"meta": meta, "matches": conv, "standings": stand, "teams": team_names(stand, conv)}

        for i, (block, ms) in enumerate(buckets.items()):
            rows = standings.get(block, [])
            if single:
                lcode, llabel = code, label
                if sport == "lacrosse" and block != "リーグ" and block != "総合":
                    llabel = block
            else:
                lcode = f"{code}-{block_suffix(block, i)}"
                text = re.sub(r"\s+", " ", unicodedata.normalize("NFKC", block))
                if sport == "baseball":
                    llabel = f"{label} {text}"
                else:
                    llabel = text
            lname = f"{stem} {llabel}"
            extra = {}
            if rows and is_computed(sport, code, src):
                extra["standings_computed"] = True
            build(lcode, llabel, lname, order + i, ms, rows, **extra)
        if playoff:
            llabel = "入れ替え戦・プレーオフ"
            if sport == "baseball":
                llabel = f"{label} {llabel}"
            build(f"{code}-playoff", llabel, f"{stem} {llabel}", order + 90, playoff, [], no_standings=True)
    convert_tournaments(sport, files, domain, out)
    return out


def tournament_rounds(t):
    for r in t.get("rounds", []):
        for m in r.get("knockout") or []:
            yield r, m
        for g in r.get("groups") or []:
            for m in g.get("matches") or []:
                yield r, dict(m, group=m.get("group") or g.get("name"))


def convert_tournaments(sport, files, domain, out):
    paths = sorted(p for p in files if p.startswith("tournaments/") and not p.endswith("-overrides.json"))
    for n, path in enumerate(paths):
        t = files[path]
        if not isinstance(t, dict) or "rounds" not in t:
            continue
        tid = t["id"]
        over = files.get(f"tournaments/{tid}-overrides.json", {}).get("matches", {})
        items = list(tournament_rounds(t))
        genders = sorted({m.get("category") for _, m in items if m.get("category")}, key=lambda g: g != "男子")
        for gender_key in genders or [None]:
            gender = gender_key or ("女子" if "女子" in t["name"] else "男子")
            code = tid + ({"男子": "-m", "女子": "-w"}[gender_key] if gender_key else "")
            conv = []
            for i, (r, m) in enumerate(items):
                if gender_key and m.get("category") != gender_key:
                    continue
                m = dict(m)
                fix = over.get(str(m.get("no")), {})
                for side in ("home", "away"):
                    m[side] = m.get(side) or fix.get(side) or m.get(side + "_label") or "未定"
                    if m[side] == "未定":
                        warn(sport, f"{code}: 対戦校が空欄の枠 {r['name']} {m.get('date')}")
                m["status"] = "played" if m.get("home_score") is not None else "scheduled"
                notes = []
                extra = {"round": r["name"] + (f' {m["group"]}' if m.get("group") else "")}
                if m.get("pk"):
                    extra["pk"] = m["pk"]
                elif m.get("extra_time"):
                    notes.append("延長")
                m["note"] = "、".join(notes + ([m["note"]] if m.get("note") else []))
                mid = f'{code}-{m.get("no") or i + 1}'
                mm = make_match(sport, code, m, mid, **extra)
                conv.append(mm)
            conv = dedupe(sport, code, conv)
            if not conv:
                continue
            irekae = "入替" in t["name"] or "入れ替え" in t["name"]
            title = "入れ替え戦" if irekae else (t.get("nickname") or t["name"])
            if t["name"].startswith("全日本") or t["name"].startswith("全国"):
                title = t["name"]
            elif "全日本" in t["name"]:
                title = t["name"].replace("ラクロス", "")
            suffix = f" {gender}" if gender_key else ""
            year = t["year"]
            srcs = t.get("sources", [])
            label = f"{title}{suffix}"
            meta = {"label": label,
                    "name": f"関東学生リーグ 入れ替え戦 {year}年度" if irekae else f"{label} {year}年度",
                    "group": "関東学生リーグ" if irekae else "全国大会",
                    "gender": gender, "kind": "league" if irekae else "intercollege",
                    "order": (8000 if irekae else 9000) + n * 10 + (1 if gender == "女子" else 0),
                    "season_year": year, "federation": t["organizer"],
                    "federation_url": site_root(t["organizer"], srcs[0]["url"]),
                    "source_urls": [s["url"] for s in srcs], "rank_from_order": False,
                    "fetched_at": jst(t.get("as_of")), "mania_url": f"https://{domain}/{tid}/",
                    "no_standings": True, "no_subpages": True, "code": code}
            out[code] = {"meta": meta, "matches": conv, "standings": [], "teams": team_names([], conv)}


# ---------------------------------------------------------------- meet sports

ROWING_YEARS = 3
YACHT_REGIONS = ["hokkaido", "tohoku", "kanto", "chubu", "kinki-hokuriku", "kansai", "chugoku", "shikoku",
                 "kyushu"]


def row(rank, team, raw, **kw):
    out = {"rank": rank, "team": team, "raw_team": raw, "points": None, "events": {}, "parts": {}}
    out.update(kw)
    return out


def convert_rowing(sport, files, domain):
    years = sorted((int(Path(p).stem) for p in files if re.fullmatch(r"results/\d{4}\.json", p)), reverse=True)
    older = [[f"{y}年度", f"https://{domain}/years/{y}/"] for y in years[ROWING_YEARS:]]
    out = {}
    for i, y in enumerate(years[:ROWING_YEARS]):
        d = files[f"results/{y}.json"]
        tables, dates = [], []
        for key, ev in d["events"].items():
            finals = [r for r in ev["races"] if r["round"] == "final_a"]
            dates += [r["date"] for r in ev["races"] if r.get("date")]
            if len(finals) != 1:
                warn(sport, f"{y} {ev['name']}: 決勝Aが{len(finals)}件のため載せない")
                continue
            rows = []
            for r in finals[0]["results"]:
                raw = r.get("university")
                if r.get("rank") is None or not raw or not r.get("time"):
                    warn(sport, f"{y} {ev['name']}: 順位か記録のない艇は載せない（{raw} {r.get('qualify')}）")
                    continue
                t = re.sub(r"^0", "", r["time"])
                rows.append(row(r["rank"], formal(sport, raw), formal(sport, raw), record=t))
            rows.sort(key=lambda x: x["rank"])
            if rows:
                tid = key.replace("+", "c").replace("-", "n")
                tables.append({"id": tid, "gender": "女子" if key.startswith("w") else "男子",
                               "division": ev["name"], "label": ev["name"], "part_kinds": [], "rows": rows})
        if not tables:
            continue
        code = f"zenkoku-{y}"
        meta = {"label": f"全日本大学ローイング選手権 {y}年度", "short": "全日本大学選手権",
                "name": d["tournament_name"], "group": "全日本大学選手権", "kind": "meet", "form": "record",
                "year": y, "edition": d.get("edition"), "order": 1, "date_start": min(dates, default=None),
                "date_end": max(dates, default=None), "venue": None, "federation": "日本ローイング協会",
                "federation_url": "https://www.jara.or.jp/", "source_urls": [d["source_url"]],
                "sources": [{"label": "大会の公式結果ページ", "url": d["source_url"]}], "grad_divisions": [],
                "note": "種目ごとの決勝Aの順位と記録です。", "code": code, "fetched_at": jst(d.get("fetched_at")),
                "mania_url": f"https://{domain}/years/{y}/"}
        if i == 0:
            meta["archive_links"] = older
        out[code] = {"meta": meta, "tables": tables, "teams": meet_teams(tables)}
    return out


def meet_teams(tables):
    out = []
    for t in tables:
        for r in t["rows"]:
            if r["team"] not in out and not is_joint(r["team"]):
                out.append(r["team"])
    return out


def number(s):
    try:
        v = float(unicodedata.normalize("NFKC", str(s)).strip())
    except ValueError:
        return None
    return int(v) if v.is_integer() else v


def yacht_rows(sport, doc, name):
    """団体順位の行を返す。個人・艇の順位の表や、順位と得点が食い違う表は None。"""
    pairs = []
    if doc["tier"] == "summary":
        if "個" in doc.get("rank_label", ""):
            warn(sport, f"{name}: 艇ごとの順位の表のため載せない")
            return None
        pairs = [(r.get("name"), r.get("rank"), r.get("score")) for r in doc["rows"]]
    elif doc["tier"] == "boat":
        teams = {}
        for b in doc["boats"]:
            teams.setdefault(b.get("university"), set()).add((b.get("team_rank"), b.get("team_score")))
        for team, vals in teams.items():
            if len(vals) != 1:
                warn(sport, f"{name}: {team} の団体順位が艇ごとに食い違うため、この表は載せない")
                return None
            pairs.append((team, *next(iter(vals))))
    else:
        warn(sport, f"{name}: 形式 {doc['tier']} は読まない")
        return None
    rows = []
    for team, rank, score in pairs:
        rk, sc = number(rank), number(score)
        if not team or rk is None or sc is None:
            warn(sport, f"{name}: 団体順位か得点のない大学は載せない（{team}）")
            continue
        rows.append(row(int(rk), formal(sport, team), formal(sport, team), points=sc))
    rows.sort(key=lambda x: (x["rank"], x["points"]))
    ok = (rows and rows[0]["rank"] == 1 and len({r["team"] for r in rows}) == len(rows)
          and all(a["points"] <= b["points"] for a, b in zip(rows, rows[1:])))
    if not ok:
        warn(sport, f"{name}: 順位と得点が矛盾する（または行がない）ため、この表は載せない")
        return None
    return rows


def convert_yacht(sport, files, domain):
    docs = {}
    for p in files["results_pdfs.json"]:
        doc = files.get(f"results_parsed/{p['id']}.json")
        year = re.match(r"\d{4}", p.get("year_label") or "")
        if not doc or not year:
            warn(sport, f"{p.get('filename')}: 読み取り結果か年度がないため載せない")
            continue
        docs.setdefault((p["region"], int(year.group(0))), []).append((p, doc))
    out = {}
    for (region, year), items in sorted(docs.items()):
        tables, sources, stamps = [], [], []
        for p, doc in sorted(items, key=lambda x: (x[0]["class"] != "470級", "予選" in x[0]["filename"])):
            rows = yacht_rows(sport, doc, f"{p['region_label']} {p['class']} {p['filename']}")
            if rows is None:
                continue
            stage = "決勝" if "決勝" in p["filename"] else "予選" if "予選" in p["filename"] and region == "kanto" else ""
            label = f"{p['class']} {stage}".strip()
            tid = ("470" if "470" in p["class"] else "snipe") + {"決勝": "-final", "予選": "-qualify"}.get(stage, "")
            if any(t["id"] == tid for t in tables):
                tid = f"{tid}-{p['id']}"
            tables.append({"id": tid, "gender": "男女", "division": p["class"], "label": label,
                           "part_kinds": [], "rows": rows})
            sources.append({"label": f"公式の成績表(PDF) {label}", "url": p["url"]})
            stamps.append(p.get("last_seen_at"))
        if not tables:
            continue
        p = items[0][0]
        rl = p["region_label"]
        sources.append({"label": "連盟の成績掲載ページ", "url": p["source_url"]})
        code = f"{region}-{year}"
        meta = {"label": f"{rl} {year}年度", "short": rl, "name": f"{rl} 学生ヨット団体成績 {year}年度",
                "group": rl, "kind": "meet", "form": "tokuten", "year": year, "edition": None,
                "order": YACHT_REGIONS.index(region), "date_start": None, "date_end": None, "venue": None,
                "federation": p["source"], "federation_url": site_root(p["source"], p["source_url"]),
                "source_urls": [s["url"] for s in sources], "sources": sources, "grad_divisions": [],
                "note": "団体得点は少ないほうが上位です。順位と得点は公式の成績表のとおりで、団体順位の記載がない大学は載せていません。",
                "code": code, "fetched_at": jst(max(s for s in stamps if s)),
                "mania_url": f"https://{domain}/regions/{region}/"}
        out[code] = {"meta": meta, "tables": tables, "teams": meet_teams(tables)}
    return out


# ---------------------------------------------------------------- write

def count(kind, items):
    if kind == "league":
        return sum(len(v["matches"]) for v in items)
    return sum(len(t["rows"]) for v in items for t in v["tables"])


def load_old(root):
    out = {}
    if root.is_dir():
        for d in root.iterdir():
            if (d / "meta.json").exists():
                out[d.name] = {p.stem: json.loads(p.read_text(encoding="utf-8")) for p in d.glob("*.json")}
    return out


def strip_stamp(v):
    return dict(v, meta={k: x for k, x in v["meta"].items() if k != "fetched_at"})


def write(sport, kind, new):
    root = DATA / sport / ("leagues" if kind == "league" else "meets")
    old = load_old(root)
    n_new, n_old = count(kind, new.values()), count(kind, old.values())
    if n_new == 0 or n_new * 2 < n_old:
        warn(sport, f"取り込みが{n_new}件（前回{n_old}件）のため書き込まない")
        return False
    changed = 0
    for code, v in new.items():
        if not re.fullmatch(r"[a-z0-9-]+", code):
            raise ValueError(f"大会コードが英数字とハイフンではない: {code}")
        if code in old and strip_stamp(old[code]) == strip_stamp(v):
            continue
        d = root / code
        d.mkdir(parents=True, exist_ok=True)
        for name, obj in v.items():
            (d / f"{name}.json").write_text(json.dumps(obj, ensure_ascii=False, indent=1) + "\n",
                                            encoding="utf-8", newline="\n")
        changed += 1
    for code in set(old) - set(new):
        shutil.rmtree(root / code)
        changed += 1
    what = "試合" if kind == "league" else "順位の行"
    teams = {t for v in new.values() for t in v["teams"]}
    print(f"{sport}: {len(new)}大会 / {n_new}{what} / {len(teams)}チーム（書き換え{changed}大会）")
    return True


def main(argv):
    src = None
    if "--src" in argv:
        i = argv.index("--src")
        src = argv[i + 1]
        argv = argv[:i] + argv[i + 2:]
    failed = []
    for sport in argv or list(SPORTS):
        repo, domain, kind = SPORTS[sport]
        try:
            files = read_dir(src, repo) if src else read_remote(repo)
            conv = {"rowing": convert_rowing, "yacht": convert_yacht}.get(sport, convert_leagues)
            data = conv(sport, files, domain)
            for v in data.values():
                v["meta"]["mania_name"] = MANIA_NAMES[sport]
            if not write(sport, kind, data):
                failed.append(sport)
        except Exception:  # noqa: BLE001  1競技の失敗でほかを止めない
            traceback.print_exc()
            failed.append(sport)
    if failed:
        print("取り込めなかった競技（既存データのまま残しています）: " + ", ".join(failed))
    return 1 if failed else 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))

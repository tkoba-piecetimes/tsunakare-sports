# -*- coding: utf-8 -*-
"""data/ の全競技を読み、大学を横断してまとめる。競技の一覧は SPORTS と data/ から組み立てる。"""
import re
from html import escape

from config import SPORTS
from mania_names import is_joint, is_placeholder

NOT_UNIVERSITY = ("合同", "混成", "学連選抜", "高校")

# 出場しているリーグの地域。大会のグループ名・大会名・連盟名の順に見る。
REGION_WORDS = [
    ("北海道", ("北海道",)), ("東北", ("東北",)), ("北信越", ("北信越",)),
    ("関東", ("関東", "東京", "首都", "東都", "関甲新", "神奈川", "千葉", "埼玉")),
    ("東海", ("東海",)),
    ("関西", ("関西", "阪神", "近畿", "京滋")),
    ("中国・四国", ("中四国", "中国四国", "中国学生", "四国")),
    ("九州", ("九州",)),
]
NATIONAL_WORDS = ("全国", "全日本", "インカレ", "日本学生", "駅伝")
NATIONAL = "全国大会"
UNKNOWN = "記載なし"
REGION_ORDER = [r for r, _ in REGION_WORDS] + [NATIONAL, UNKNOWN]

_DIGITS = str.maketrans("０１２３４５６７８９一二三四五六七八九", "0123456789123456789")


def is_university(name):
    """大学ごとのページ・大学選び・マイチームに載せる名称か。合同・混成・高校・未定の枠は除く。"""
    return not (is_placeholder(name) or is_joint(name) or any(w in name for w in NOT_UNIVERSITY))


def team_display(name):
    """対戦の表示に使う名称。大学が決まっていない枠は「対戦校未定」。"""
    return "対戦校未定" if is_placeholder(name) else name


def region_of(meta):
    if meta.get("kind") == "intercollege":
        return NATIONAL
    for key in ("group", "name", "federation"):
        text = meta.get(key) or ""
        if "日本学生" not in text:
            for region, words in REGION_WORDS:
                if any(w in text for w in words):
                    return region
        if any(w in text for w in NATIONAL_WORDS):
            return NATIONAL
    return UNKNOWN


def division_of(*labels):
    """大会名や区分の文字から「N部」を読み取る。読み取れなければ「記載なし」。"""
    for text in labels:
        m = re.search(r"([0-9０-９一二三四五六七八九]+)部", text or "")
        if m:
            return f"{m.group(1).translate(_DIGITS)}部"
    return UNKNOWN


def season_order(meta):
    text = " ".join(str(meta.get(k) or "") for k in ("season", "label", "group", "name"))
    if "秋" in text:
        return 2
    return 0 if "春" in text else 1


class Comp:
    """大会（リーグ型の1リーグ、または大会型の1大会）。"""

    def __init__(self, sport, kind, raw):
        self.sport, self.kind, self.code = sport, kind, raw["code"]
        self.meta = raw["meta"]
        self.matches = raw.get("matches") or []
        self.standings = raw.get("standings") or []
        self.tables = raw.get("tables") or []
        self.teams = raw.get("teams") or []
        self.year = self.meta["season_year"] if kind == "league" else self.meta["year"]
        self.name = self.meta.get("name") or self.meta.get("label")
        self.computed = bool(self.meta.get("standings_computed"))   # 順位は編集部の集計（参考）
        self.path = f"{sport}/{self.code}/"

    @property
    def mania_url(self):
        return self.meta.get("mania_url")


    @property
    def url(self):
        return f"{self.path}index.html"


class Data:
    def __init__(self, gs, stats):
        self.gs = gs
        self.stats = stats
        self.sports = [k for k in SPORTS if k in stats]
        self.comps = []          # 全大会
        self.unis = {}           # 大学名 -> {"name", "slug", "entries": [], "matches": [], "pages": {}}

    def sport_name(self, key):
        return SPORTS[key]["name"]

    def comps_of(self, sport, year=None):
        return [c for c in self.comps if c.sport == sport and (year is None or c.year == year)]

    def uni(self, name):
        return self.unis.setdefault(name, {"name": name, "entries": [], "matches": [], "pages": {}})

    def match_url(self, comp, m):
        """試合のリンク先（外部の URL か site/ 直下からの相対）。無ければ None。"""
        return self.gs.match_href({"meta": comp.meta}, m, comp.path) if comp.path else None

    def score_link(self, rel, comp, m, text, cls=""):
        url = self.match_url(comp, m)
        attr = f' class="{cls}"' if cls else ""
        if not url:
            return f"<span{attr}>{text}</span>"
        if not url.startswith(("https://", "http://")) and not url.endswith(".html"):
            url += "index.html"
        return f'<a{attr} href="{self.href(rel, url)}">{text}</a>'

    def team(self, rel, name):
        return self.uni_link(rel, team_display(name))

    def gender_label(self, sport, gender):
        return self.gs.gender_word(SPORTS[sport], gender)

    def href(self, rel, url):
        return escape(url) if url.startswith(("https://", "http://")) else rel + escape(url)

    def uni_link(self, rel, name):
        u = self.unis.get(name)
        if not u:
            return escape(name)
        return f'<a href="{rel}universities/{u["slug"]}/index.html">{escape(name)}</a>'


def load(gs, stats):
    import generate_meet
    generate_meet.bind(gs)
    data = Data(gs, stats)
    for sport in data.sports:
        if SPORTS[sport].get("form") == "meet":
            _load_meet_sport(data, generate_meet, sport)
        else:
            _load_league_sport(data, gs, sport)
    # 大学は出場校の一覧・順位表・大会の表から集める。試合はその大学に結び付ける。
    for c in data.comps:
        for m in c.matches:
            for name in (m["home"], m["away"]):
                if name in data.unis:
                    data.unis[name]["matches"].append((c, m))
    _assign_slugs(data, generate_meet)
    return data


def _record(st, matches, name, result_for):
    """(表示する勝敗, 勝敗のある試合があるか)。順位表の値を優先し、無ければ試合から数える。"""
    if st and st.get("wins") is not None and st.get("losses") is not None:
        w, d, l = st["wins"], st.get("draws"), st["losses"]
    else:
        marks = [result_for(m, name) for m in matches if name in (m["home"], m["away"])]
        w, l = marks.count("○"), marks.count("●")
        d = marks.count("△") or None
        if not any(marks):
            return "記載なし"
    return f"{w}勝{d}分{l}敗" if d else f"{w}勝{l}敗"


def _load_league_sport(data, gs, sport):
    leagues = gs.load_sport(sport)
    reg = gs.build_registry(leagues)
    for lg in leagues:
        c = Comp(sport, "league", lg)
        data.comps.append(c)
        g = c.meta["gender"]
        by_team = {x["team"]: x for x in c.standings}
        names = list(dict.fromkeys([*c.teams, *by_team]))
        for name in names:
            if not is_university(name):
                continue
            u = data.uni(name)
            st = by_team.get(name)
            rank = st.get("rank") if st else None
            home = reg.get((g, name))
            if home:
                u["pages"].setdefault((sport, g), f'{sport}/{home["home"]}/teams/{home["slug"]}/index.html')
            u["entries"].append({
                "sport": sport, "gender": g, "comp": c, "rank": rank,
                "inferred": bool(st and st.get("rank_inferred")),
                "reference": c.computed,
                "record": _record(st, c.matches, name, gs.result_for),
                "label": c.name, "division": division_of(c.meta.get("label"), c.name),
            })


def _load_meet_sport(data, gm, sport):
    meets = gm.sort_meets(sport, gm.load_meets(sport))
    reg = gm.build_registry(meets)
    for meet in meets:
        c = Comp(sport, "meet", meet)
        data.comps.append(c)
        for t in c.tables:
            for r in t["rows"]:
                name = r["team"]
                if not is_university(name):
                    continue
                u = data.uni(name)
                if name in reg:
                    u["pages"].setdefault((sport, ""), f'{sport}/teams/{reg[name]["slug"]}/index.html')
                short = c.meta.get("short") or c.name
                u["entries"].append({
                    "sport": sport, "gender": t.get("gender") or "記載なし", "comp": c, "rank": r.get("rank"),
                    "inferred": False, "reference": False, "record": gm.result_cell(c.meta, r) or "記載なし",
                    "label": f'{short} {t.get("label") or ""}'.strip(),
                    "division": division_of(t.get("division"), t.get("label"), c.meta.get("label")),
                })


def _assign_slugs(data, gm):
    used = set()
    for name in sorted(data.unis):
        base = gm.team_slug(name)
        slug, n = base, 2
        while slug in used:
            slug = f"{base}-{n}"
            n += 1
        used.add(slug)
        data.unis[name]["slug"] = slug


# ---------------------------------------------------------------- 結果の一覧

def result_items(data, sport):
    """その競技の今年度の、日付のある結果。新しい順。"""
    season = SPORTS[sport]["season_year"]
    out = []
    for c in data.comps_of(sport, season):
        if c.kind == "league":
            for m in c.matches:
                if m["status"] == "played" and m.get("date") and m["home_score"] is not None:
                    out.append({"sport": sport, "comp": c, "date": m["date"], "time": m.get("time") or "", "m": m})
        else:
            d = c.meta.get("date_end") or c.meta.get("date_start")
            if d and any(t["rows"] for t in c.tables):
                out.append({"sport": sport, "comp": c, "date": d, "time": "", "m": None})
    out.sort(key=_recent_key, reverse=True)
    return out


def scheduled_items(data, today):
    out = []
    for c in data.comps:
        for m in c.matches:
            if m["status"] == "scheduled" and m.get("date") and m["date"] >= today:
                out.append({"sport": c.sport, "comp": c, "date": m["date"], "time": m.get("time") or "", "m": m})
    out.sort(key=lambda x: (x["date"], _time_key(x["time"]), x["sport"]))
    return out


def _time_key(t):
    h, _, m = (t or "").partition(":")
    return (int(h), m) if h.isdigit() else (-1, "")


def _recent_key(x):
    return (x["date"], _time_key(x["time"]))


def latest_across(data, n=8, per_sport=3):
    """全競技の新しい順に n 件。同じ競技は per_sport 件まで。"""
    pool = sorted((x for s in data.sports for x in result_items(data, s)), key=_recent_key, reverse=True)
    out, count = [], {}
    for x in pool:
        if count.get(x["sport"], 0) >= per_sport:
            continue
        count[x["sport"]] = count.get(x["sport"], 0) + 1
        out.append(x)
        if len(out) == n:
            break
    return out


def latest_dated_year(data, sport):
    years = [c.year for c in data.comps_of(sport)
             if (c.kind == "league" and any(m.get("date") and m["status"] == "played" for m in c.matches))
             or (c.kind == "meet" and (c.meta.get("date_end") or c.meta.get("date_start")))]
    return max(years) if years else None

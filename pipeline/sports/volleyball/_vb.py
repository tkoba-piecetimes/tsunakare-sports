# -*- coding: utf-8 -*-
"""大学バレーボール（関東・関西）の共通処理。PDFの読み取りと保存。

読み取るのは 星取表（順位・勝敗・セット数）、最終結果（順位の並びと勝敗の部分だけ）、
日別の試合結果（日付・対戦校・セットカウント）のみ。
最終結果PDFにある個人賞の欄、帳票、個人技術ランキングは取得も保存もしない（選手・監督・審判の氏名を扱わない）。
PDFの読み取りには PyMuPDF（import pymupdf）を使う。画像だけのPDFはOCRせず、その部は載せない。
"""
import json
import re
import sys
import time
import unicodedata
import urllib.parse
import urllib.request
from datetime import datetime, timezone, timedelta
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[2]))
from common import Fetcher, INTERVAL, UA  # noqa: E402

ROOT = Path(__file__).resolve().parents[3]
DATA = ROOT / "data" / "volleyball" / "leagues"
JST = timezone(timedelta(hours=9))


# ---------------------------------------------------------------- 取得

class PdfFetcher(Fetcher):
    """Fetcher（HTMLの取得・間隔・同一URL再取得なし）に、PDFの取得を足したもの。"""

    def __init__(self, interval: float = INTERVAL):
        super().__init__()
        self._bcache: dict[str, bytes] = {}
        self.interval = interval

    def _wait(self):
        wait = self.interval - (time.time() - self._last)
        if wait > 0:
            time.sleep(wait)
        self._last = time.time()

    def get(self, url, retries=2, encoding="utf-8"):  # HTMLも同じ間隔で
        if url in self._cache:
            return self._cache[url]
        for attempt in range(retries):
            self._wait()
            try:
                req = urllib.request.Request(_q(url), headers={"User-Agent": UA})
                with urllib.request.urlopen(req, timeout=40) as res:
                    raw = res.read()
                self.requests += 1
                text = raw.decode(encoding, errors="replace")
                self._cache[url] = text
                return text
            except Exception as e:  # noqa: BLE001
                if attempt == retries - 1:
                    raise
                print(f"[warn] fetch failed ({e}); retry", file=sys.stderr)
                time.sleep(10 * (attempt + 1))
        raise RuntimeError("unreachable")

    def get_bytes(self, url: str, retries: int = 2) -> bytes:
        if url in self._bcache:
            return self._bcache[url]
        for attempt in range(retries):
            self._wait()
            try:
                req = urllib.request.Request(_q(url), headers={"User-Agent": UA})
                with urllib.request.urlopen(req, timeout=60) as res:
                    raw = res.read()
                self.requests += 1
                self._bcache[url] = raw
                return raw
            except Exception as e:  # noqa: BLE001
                if attempt == retries - 1:
                    raise
                print(f"[warn] fetch failed ({e}); retry", file=sys.stderr)
                time.sleep(10 * (attempt + 1))
        raise RuntimeError("unreachable")


def _q(url: str) -> str:
    return urllib.parse.quote(url, safe=":/%?=&#")


def pdf_open(raw: bytes):
    import pymupdf
    return pymupdf.open(stream=raw, filetype="pdf")


def nfkc(s: str) -> str:
    return unicodedata.normalize("NFKC", s)


# ---------------------------------------------------------------- 大学名

# 星取表・日別結果の略称 → 正式名称の対応で、規則で解けないもの
ALIASES = {
    "日体大": "日本体育大学", "東女体": "東京女子体育大学", "日女体": "日本女子体育大学",
    "東京女体": "東京女子体育大学", "日本女体": "日本女子体育大学",
}
# 表記ゆれ（館/舘、鴎/鷗、學/学）を正式表記に寄せる
CHAR_FIX = str.maketrans({"館": "舘", "鴎": "鷗", "學": "学"})
# 連盟の表記と、ほかの競技（バスケ）で使っている正式表記が違うもの
OFFICIAL_FIX = {"国学院大学": "國學院大學"}


# 3部以下の星取表の見出しで省略されている名称。同じ連盟のほかの表の表記にそろえる。
# 同じ大学でも別チームとして同時に出ているもの（野田と神楽坂、帝京大学と帝京大学宇都宮、
# 日本ウェルネスと日本ウェルネス東京）は、別の名称のままにする。
HEADING_NAMES = {
    "白鷗大": "白鷗大学", "帝京宇都宮": "帝京大学宇都宮",
    "東京理科野田": "東京理科大学野田", "東京理科神楽坂": "東京理科大学神楽坂",
}


def heading_name(s: str) -> str:
    s = s.translate(CHAR_FIX)
    s = HEADING_NAMES.get(s, s)
    return OFFICIAL_FIX.get(s, s)


def canon(s: str) -> str:
    return nfkc(s).replace(" ", "").replace("　", "").translate(CHAR_FIX)


def build_short_map(full_names: list[str]) -> dict:
    """正式名称の一覧から、略称（末尾の「大」「大学」なし／あり）→正式名称 の対応を作る。"""
    m = {}
    for full in full_names:
        c = canon(full)
        base = re.sub(r"(大学校|大学|大)$", "", c)
        for k in {c, base, base + "大", base + "大学"}:
            m.setdefault(k, full)
    for k, v in ALIASES.items():
        for full in full_names:
            if canon(full) == canon(v):
                m[canon(k)] = full
    return m


def to_full(short: str, short_map: dict):
    return short_map.get(canon(short))


# ---------------------------------------------------------------- 最終結果（順位の並びだけを読む）

def parse_final(text: str) -> list[dict]:
    """最終結果PDFの文字列から、順位・大学名・勝敗・セット率だけを取る（個人賞以降は使わない）。"""
    t = nfkc(text)
    cut = t.find("個人賞")
    if cut >= 0:
        t = t[:cut]
    t = re.sub(r"\s+", "", t)
    out = []
    for m in re.finditer(r"(優勝|第(\d+)位)([^\d（()）]+?)(\d+)勝(\d+)敗(?:[（(]セット率([\d.]+)[）)])?", t):
        rank = int(m.group(2)) if m.group(2) else 1
        out.append({"rank": rank, "team": m.group(3), "wins": int(m.group(4)),
                    "losses": int(m.group(5)), "set_ratio": float(m.group(6)) if m.group(6) else None})
    return out


# ---------------------------------------------------------------- 星取表

MARKS = "○●◯◎△▲"


def _cluster(vals, tol):
    vals = sorted(vals)
    groups = []
    for v in vals:
        if groups and v - groups[-1][-1] <= tol:
            groups[-1].append(v)
        else:
            groups.append([v])
    return groups


def parse_hoshitori(raw: bytes) -> dict:
    """星取表PDF（1ページ）→ {title, header(略称のリスト or []), rows:[{label, rank, summary:[...], cells:{col:(mark,a,b)}}]}。"""
    doc = pdf_open(raw)
    page = doc[0]
    words = page.get_text("words")
    title = ""
    for w in words:
        if w[1] < 28 and len(w[4]) > 10:
            title = nfkc(w[4])
    # 見出し行の位置（「チーム名」は左端、「試合」は集計列の左端）
    tm = next((w for w in words if w[4] == "チーム名" and w[1] < 52), None)
    gm = next((w for w in words if w[4] == "試合" and w[1] < 52 and w[0] > 300), None)
    if not tm or not gm:
        raise ValueError("星取表の見出しを読めません")
    left, right = tm[0] + 12, gm[0] - 2
    # 見出しの大学名（略称）。名前が文字になっていないPDF（図形化されたもの）では空になる
    heads = [w for w in words if 38 < w[1] < 52 and left < w[0] < right]
    heads.sort(key=lambda w: w[0])
    header = [(w[4], (w[0] + w[2]) / 2) for w in heads]
    # 集計列の行
    summ = [w for w in words if w[0] >= right and w[1] > 55 and w[1] < 570]
    ygroups = _cluster([w[1] for w in summ], 4)
    rows = []
    for g in ygroups:
        lo, hi = g[0] - 4, g[-1] + 4
        ws = sorted((w for w in summ if lo <= w[1] <= hi), key=lambda w: w[0])
        vals = [w[4] for w in ws]
        if len(vals) < 9:
            continue
        rows.append({"yc": (lo + hi) / 2, "summary": vals})
    if not rows:
        raise ValueError("星取表の集計行を読めません")
    # 行の帯（上下の中点）
    ycs = [r["yc"] for r in rows]
    bounds = [-1e9] + [(a + b) / 2 for a, b in zip(ycs, ycs[1:])] + [1e9]
    # マーク（○●）の x を列に割り当てる
    marks = [w for w in words if w[4] in tuple(MARKS) and left < w[0] < right and w[1] > 55]
    xcl = _cluster([w[0] for w in marks], 6)
    colx = [sum(g) / len(g) for g in xcl]
    ncol = len(rows)
    if len(colx) != ncol:
        raise ValueError(f"列数が合いません（マークの列{len(colx)} / 行{ncol}）")
    colw = (colx[-1] - colx[0]) / max(1, ncol - 1)
    for r in rows:
        r["cells"] = {}
        r["rank"] = None
        r["label"] = ""
    # 行の左の順位の数字（行の高さの中央に出る）
    for w in words:
        if tm[0] - 25 < w[0] < tm[0] - 1 and w[4].isdigit() and w[1] > 55:
            yc = (w[1] + w[3]) / 2
            r = min(rows, key=lambda x: abs(x["yc"] - yc))
            if abs(r["yc"] - yc) < 15:
                r["rank"] = int(w[4])
    # 各マーク（○●）が行の中央に出る。セットカウントはその少し下の行にあるので、マークを基準に読む
    for mk in marks:
        my = (mk[1] + mk[3]) / 2
        i = min(range(ncol), key=lambda k: abs(rows[k]["yc"] - my))
        j = min(range(ncol), key=lambda k: abs(colx[k] - mk[0]))
        cl, cr = colx[j] - colw * 0.25, colx[j] + colw * 0.75
        nums = [w for w in words if cl <= w[0] < cr and my - 3 <= (w[1] + w[3]) / 2 <= my + 26
                and (w[4].isdigit() or w[4] == "-")]
        ymax = max((w[1] for w in nums), default=None)
        last = sorted((w for w in nums if ymax is not None and abs(w[1] - ymax) < 2), key=lambda w: w[0])
        toks = [w[4] for w in last]
        a_ = b_ = None
        digits = [t for t in toks if t.isdigit()]
        if len(digits) == 2 and len(toks) in (2, 3):  # 区切りの「-」が文字として出ない表がある
            a_, b_ = int(digits[0]), int(digits[1])
        rows[i]["cells"][j] = (mk[4], a_, b_)
    sum_head = [nfkc(w[4]) for w in sorted((w for w in words if w[1] < 52 and w[0] >= right - 2), key=lambda w: w[0])]
    return {"title": title, "header": [h[0] for h in header], "rows": rows, "sum_header": sum_head}


# ---------------------------------------------------------------- 日別の試合結果

_DIGIT = {"0": 0, "1": 1, "2": 2, "3": 3, "O": 0, "o": 0, "〇": 0, "○": 0}


def parse_daily(raw: bytes, short_set: set) -> dict:
    """日別結果PDF → {date: iso or None, matches: [(teamA, a, teamB, b), ...], pages: n}。
    チーム名（星取表で確認した略称）とその下のセットカウントの位置から対戦を組む。"""
    doc = pdf_open(raw)
    matches = []
    date = None
    notes = []
    canon_set = {canon(s): s for s in short_set}
    for page in doc:
        words = page.get_text("words")
        txt = nfkc(" ".join(w[4] for w in words))
        md = re.search(r"(\d{4})年\s*(\d{1,2})月\s*(\d{1,2})日", txt)
        if md and not date:
            date = f"{int(md.group(1)):04d}-{int(md.group(2)):02d}-{int(md.group(3)):02d}"
        teams = []
        for w in words:
            c = canon(w[4])
            if c in canon_set:
                teams.append((w, canon_set[c]))
        # 各チーム名の下にあるセットカウント
        entries = []
        for w, nm in teams:
            xc = (w[0] + w[2]) / 2
            best = None
            for v in words:
                if v is w:
                    continue
                t = nfkc(v[4]).strip()
                if t not in _DIGIT:
                    continue
                if abs((v[0] + v[2]) / 2 - xc) > 14:
                    continue
                dy = v[1] - w[3]
                if -2 < dy < 22 and (best is None or dy < best[0]):
                    best = (dy, _DIGIT[t])
            entries.append((w, nm, best[1] if best else None))
        entries.sort(key=lambda e: (round((e[0][1] + e[0][3]) / 2 / 6), e[0][0]))
        # 同じ高さの帯ごとに、左から2つずつ組にする
        yb = _cluster([(e[0][1] + e[0][3]) / 2 for e in entries], 12)
        for g in yb:
            lo, hi = g[0] - 12, g[-1] + 12
            row = sorted((e for e in entries if lo <= (e[0][1] + e[0][3]) / 2 <= hi), key=lambda e: e[0][0])
            if len(row) % 2:
                notes.append(f"組にできないチーム名があります: {[e[1] for e in row]}")
                continue
            for k in range(0, len(row), 2):
                a, b = row[k], row[k + 1]
                if a[2] is None or b[2] is None:
                    notes.append(f"セットカウントを読めません: {a[1]} {b[1]}")
                    continue
                matches.append((a[1], a[2], b[1], b[2]))
    return {"date": date, "matches": matches, "notes": notes, "pages": len(doc)}


# ---------------------------------------------------------------- 保存

# 連盟の星取表の中で、集計欄の勝敗と対戦の中身が食い違うため載せないリーグ
EXCLUDE_CODES = {"kanto-m-8a"}
# リーグのページの順位表の下に出す注記
PAGE_NOTES = {"kanto-m-1-spring": ["日本体育大学と日本大学の試合は、連盟の星取表の記載に合わせてすべて0-3で表示しています。当日の試合のスコアとは異なる場合があります。"]}


def save_league(code: str, meta: dict, matches: list[dict], standings: list[dict]) -> bool:
    """取得に成功した場合だけ保存する。順位表が空、または試合数が既存の半分未満なら既存を維持する。"""
    if code in EXCLUDE_CODES:
        print(f"[skip] {code}: 掲載対象外")
        return True
    if code in PAGE_NOTES:
        meta = {**meta, "page_notes": PAGE_NOTES[code]}
    # 連盟の表の表記（新字体）を、ほかの競技と同じ正式名称にそろえる
    for x in matches:
        for side in ("home", "away"):
            x[side] = OFFICIAL_FIX.get(x[side], x[side])
    for x in standings:
        x["team"] = OFFICIAL_FIX.get(x["team"], x["team"])
    d = DATA / code
    if not standings:
        print(f"[warn] {code}: 順位表が空のため保存しません", file=sys.stderr)
        return False
    old = d / "matches.json"
    if old.exists():
        prev = json.loads(old.read_text(encoding="utf-8"))
        if prev and len(matches) < len(prev) * 0.5:
            print(f"[warn] {code}: 試合数が半分未満({len(matches)}<{len(prev)})のため既存を維持", file=sys.stderr)
            return False
    d.mkdir(parents=True, exist_ok=True)
    teams = sorted({m["home"] for m in matches} | {m["away"] for m in matches}
                   | {s["team"] for s in standings})
    meta = dict(meta, code=code, fetched_at=datetime.now(JST).isoformat(timespec="seconds"))
    for name, obj in (("meta", meta), ("matches", matches), ("standings", standings), ("teams", teams)):
        (d / f"{name}.json").write_text(json.dumps(obj, ensure_ascii=False, indent=1), encoding="utf-8")
    return True


# ---------------------------------------------------------------- 星取表・最終結果・日別結果の突き合わせ

def parse_summary(vals: list[str], head: list[str] | None = None) -> dict:
    """星取表の右端の集計（試合・勝・負・棄権・得セ・失セ・セット率…）を読む。
    見出しの文字があれば見出しの名前で、無ければ列数（勝点の有無）で判定する。"""
    def num(x):
        try:
            return float(x) if "." in x else int(x)
        except ValueError:
            return None
    v = [num(x) for x in vals]
    if head and len(head) == len(v):
        d = dict(zip(head, v))
    elif len(v) == 13:
        d = dict(zip(["試合", "勝点", "勝点順位", "勝", "負", "棄権", "得セ", "失セ", "セット率", "セット率順位"], v))
    elif len(v) == 11:
        d = dict(zip(["試合", "勝", "負", "棄権", "得セ", "失セ", "セット率", "セット率順位"], v))
    else:
        raise ValueError(f"集計の列数が想定外です: {vals}")
    return {"games": d.get("試合"), "wins": d["勝"], "losses": d["負"], "forfeits": d.get("棄権", 0),
            "sets_won": d.get("得セ"), "sets_lost": d.get("失セ"),
            "set_ratio": d.get("セット率"), "points": d.get("勝点")}


def identify_rows(star: dict, final: list[dict], short_map: dict, warns: list[str]) -> list[str]:
    """星取表の各行がどの大学かを決める。見出しの略称（あれば）と、順位の数字・勝敗の一致で確認する。"""
    by_rank = {f["rank"]: f for f in final}
    names = []
    for i, row in enumerate(star["rows"]):
        s = parse_summary(row["summary"], star.get("sum_header"))
        cand = None
        hdr = to_full(star["header"][i], short_map) if star["header"] else None
        f = by_rank.get(row["rank"])
        if f and (f["wins"], f["losses"]) == (s["wins"], s["losses"]) and (hdr is None or canon(f["team"]) == canon(hdr)):
            cand = f["team"]
        elif hdr:
            cand = hdr
            warns.append(f"星取表の順位の数字と最終結果が合わないため、見出しの大学名を使いました: {hdr}")
        else:
            ms = [x for x in final if (x["wins"], x["losses"]) == (s["wins"], s["losses"])
                  and (x["set_ratio"] is None or abs(x["set_ratio"] - s["set_ratio"]) < 0.0006)]
            if len(ms) == 1:
                cand = ms[0]["team"]
        if not cand:
            raise ValueError(f"星取表の{i + 1}行目の大学を特定できません")
        names.append(cand)
    if len(set(names)) != len(names):
        raise ValueError("大学の特定に重複があります")
    return names


def combine(star, final: list[dict], sheets: list[dict], season_year: int, unparsed_dates: list[str]):
    """星取表（正）に日別結果を突き合わせて、順位表と試合一覧を作る。
    sheets: [{date: iso, matches: [(略称A, a, 略称B, b)]}]。戻り値は (standings, matches, warnings)。
    星取表が使えない場合（star=None）は、最終結果の勝敗と順位に日別結果の試合を合わせる。"""
    warns = []
    short_map = build_short_map([f["team"] for f in final])
    final_by_team = {canon(f["team"]): f for f in final}
    standings = []
    star_pairs = {}
    if star is None:
        names = [f["team"] for f in sorted(final, key=lambda f: f["rank"])]
        for f in sorted(final, key=lambda f: f["rank"]):
            g = f["wins"] + f["losses"]
            standings.append({
                "team": f["team"], "rank": f["rank"], "wins": f["wins"], "losses": f["losses"],
                "win_rate_official": None, "points": None, "games": g,
                "win_rate": f"{f['wins'] / g:.3f}" if g else None, "win_rate_is_computed": g > 0,
                "set_ratio": f["set_ratio"]})
    else:
        names = identify_rows(star, final, short_map, warns)
        for i, row in enumerate(star["rows"]):
            s = parse_summary(row["summary"], star.get("sum_header"))
            f = final_by_team[canon(names[i])]
            g = s["wins"] + s["losses"]
            standings.append({
                "team": names[i], "rank": f["rank"], "wins": s["wins"], "losses": s["losses"],
                "win_rate_official": None, "points": s["points"], "games": g,
                "win_rate": f"{s['wins'] / g:.3f}" if g else None,
                "win_rate_is_computed": g > 0,
                "set_ratio": s["set_ratio"], "sets_won": s["sets_won"], "sets_lost": s["sets_lost"],
                "forfeits": s["forfeits"],
            })
        # 星取表の対戦（i<j）
        for i, row in enumerate(star["rows"]):
            for j, (mk, a, b) in row["cells"].items():
                if i < j:
                    other = star["rows"][j]["cells"].get(i)
                    if a is not None and other and other[1] is not None and (other[1], other[2]) != (b, a):
                        warns.append(f"星取表の左右が一致しません: {names[i]} - {names[j]}")
                    if a is None:
                        warns.append(f"星取表のセットカウントを読めません: {names[i]} - {names[j]}")
                        continue
                    star_pairs[(i, j)] = (a, b)
    standings.sort(key=lambda x: x["rank"])
    # 日別結果
    idx = {canon(nm): k for k, nm in enumerate(names)}
    dated = {}
    for sh in sheets:
        for (sa, a, sb, b) in sh["matches"]:
            fa, fb = to_full(sa, short_map), to_full(sb, short_map)
            if not fa or not fb or canon(fa) not in idx or canon(fb) not in idx:
                warns.append(f"大学名を特定できません: {sa} / {sb}（{sh['date']}）")
                continue
            i, j = idx[canon(fa)], idx[canon(fb)]
            key = (min(i, j), max(i, j))
            sc = (a, b) if i < j else (b, a)
            if key in dated:
                warns.append(f"同じ対戦が重複しています: {names[key[0]]} - {names[key[1]]}")
                continue
            dated[key] = (sh["date"], sc, (i, j))
    matches = []
    leftover = []
    if star is None:
        star_pairs = {k: v[1] for k, v in dated.items()}
    for key, (a, b) in star_pairs.items():
        if key in dated:
            d, sc, order = dated[key]
            if sc != (a, b):
                warns.append(f"日別結果と星取表のセットカウントが違います（{d}）: {names[key[0]]} {sc[0]}-{sc[1]} {names[key[1]]} / 星取表 {a}-{b} → 星取表を採用")
            matches.append((d, key, (a, b), order))
        else:
            leftover.append(key)
    for key in dated:
        if key not in star_pairs:
            warns.append(f"日別結果にあって星取表に無い対戦: {names[key[0]]} - {names[key[1]]}")
    inferred = []
    if leftover:
        d = unparsed_dates[0] if len(unparsed_dates) == 1 else None
        for key in leftover:
            matches.append((d, key, star_pairs[key], key))
            inferred.append(key)
    out = []
    seq = {}
    for d, key, (a, b), (i, j) in sorted(matches, key=lambda m: (m[0] or "9999", m[1])):
        # 先に書かれていた方（日別結果の左側）をホーム側に置く。セットカウントは key の向き(a,b)
        if (i, j) == key:
            home, away, hs, as_ = names[key[0]], names[key[1]], a, b
        else:
            home, away, hs, as_ = names[key[1]], names[key[0]], b, a
        tag = (d or "0000-00-00").replace("-", "")
        seq[tag] = seq.get(tag, 0) + 1
        mid = f"{tag}-{seq[tag]}"
        m = {"no": mid, "date": d, "time": None, "venue": None, "home": home, "away": away,
             "quarters": [], "status": "played", "home_score": hs, "away_score": as_, "id": mid}
        if key in inferred:
            m["date_inferred"] = True
        out.append(m)
    # 星取表の集計と、試合一覧の勝敗を照合
    w = {nm: 0 for nm in names}
    l = {nm: 0 for nm in names}
    for m in out:
        win, lose = (m["home"], m["away"]) if m["home_score"] > m["away_score"] else (m["away"], m["home"])
        w[win] += 1
        l[lose] += 1
    for s in standings:
        if (w[s["team"]], l[s["team"]]) != (s["wins"], s["losses"]):
            warns.append(f"勝敗が星取表と合いません: {s['team']} 試合一覧{w[s['team']]}勝{l[s['team']]}敗 / 星取表{s['wins']}勝{s['losses']}敗")
    return standings, out, warns


# ---------------------------------------------------------------- 3部以下の星取表（見出しに大学名の正式名称が入る別の様式）

def parse_hoshitori_lower(raw: bytes) -> dict:
    """3部以下の星取表PDF（1ページ）→ {names, rows:[{rank, vals:[勝,負,得セ,失セ,セット率,得点,失点], cells:{col:(mark,a,b)}}]}。
    見出しに大学の正式名称が文字で入っている。マークは見出しの真下の列の上側に出て、
    セットカウントは行の中央の左右（マークの左約41pt、右約38pt）にある。"""
    doc = pdf_open(raw)
    page = doc[0]
    words = page.get_text("words")
    k = 842.0 / page.rect.width  # A3拡大で出力された表は、A4横の大きさにそろえて読む
    if abs(k - 1) > 0.05:
        words = [(w[0] * k, w[1] * k, w[2] * k, w[3] * k, w[4]) + tuple(w[5:]) for w in words]
    th = next((w for w in words if w[4] == "チーム" and w[0] < 80), None)
    wh = next((w for w in words if w[4] == "勝" and w[1] < th[1] + 3 and w[1] > th[1] - 3), None) if th else None
    if not th or not wh:
        raise ValueError("星取表（3部以下の様式）の見出しを読めません")
    hy = (th[1] + th[3]) / 2
    # 見出しの大学名: チーム列の右、集計列の左で、見出しと同じ高さの語
    hw = sorted((w for w in words if abs((w[1] + w[3]) / 2 - hy) < 4 and 90 < w[0] < wh[0] - 2),
                key=lambda w: w[0])
    # 長い名称は2語に分かれて出る（例: 東京理科大学 + 野田）ので、すき間が小さい語はつなぐ
    heads = []
    for w in hw:
        if heads and w[0] - heads[-1][2] < 8:
            pw = heads[-1]
            heads[-1] = (pw[0], min(pw[1], w[1]), max(pw[2], w[2]), max(pw[3], w[3]), pw[4] + w[4])
        else:
            heads.append((w[0], w[1], w[2], w[3], w[4]))
    names = [w[4] for w in heads]
    cxs = [(w[0] + w[2]) / 2 for w in heads]
    n = len(names)
    # 集計の行（勝の列の下）
    wins = [w for w in words if abs(w[0] - wh[0]) < 6 and w[1] > hy + 5 and w[4].isdigit()]
    wins.sort(key=lambda w: w[1])
    if len(wins) != n:
        raise ValueError(f"行数が合いません（見出し{n} / 行{len(wins)}）")
    rows = []
    for w in wins:
        yc = (w[1] + w[3]) / 2
        vs = sorted((x for x in words if x[0] >= wh[0] - 2 and abs((x[1] + x[3]) / 2 - yc) < 4), key=lambda x: x[0])
        rk = [x for x in words if x[0] < th[0] + 5 and abs((x[1] + x[3]) / 2 - yc) < 8 and x[4].isdigit()]
        rows.append({"yc": yc, "vals": [x[4] for x in vs], "cells": {},
                     "rank": int(rk[0][4]) if rk else None})
    marks = [w for w in words if w[4] in tuple(MARKS) and (w[1] + w[3]) / 2 > hy + 3 and w[0] < wh[0]]
    for mk in marks:
        mx, my = (mk[0] + mk[2]) / 2, (mk[1] + mk[3]) / 2
        j = min(range(n), key=lambda k: abs(cxs[k] - mx))
        below = [i for i, r in enumerate(rows) if r["yc"] > my - 2]
        if not below:
            continue
        i = below[0]
        yc = rows[i]["yc"]
        left = [x for x in words if x[4].isdigit() and abs((x[1] + x[3]) / 2 - yc) < 5
                and mx - 52 <= x[0] <= mx - 32 and x[0] < wh[0] - 6]
        right = [x for x in words if x[4].isdigit() and abs((x[1] + x[3]) / 2 - yc) < 5
                 and mx + 30 <= x[0] <= mx + 52 and x[0] < wh[0] - 6]
        a = int(left[0][4]) if len(left) == 1 else None
        b = int(right[0][4]) if len(right) == 1 else None
        rows[i]["cells"][j] = (mk[4], a, b)
    return {"names": names, "rows": rows}


def combine_lower(star: dict, season_year: int):
    """3部以下: 星取表だけから順位表と試合一覧を作る（日付は公表されていない）。"""
    warns = []
    names = star["names"]
    n = len(names)
    standings = []
    for i, r in enumerate(star["rows"]):
        v = r["vals"]
        if len(v) != 7:
            raise ValueError(f"集計の列数が想定外です: {v}")
        def num(x):
            try:
                return float(x) if "." in x else int(x)
            except ValueError:
                return None
        w_, l_, sw, sl, ratio, pf, pa = [num(x) for x in v]
        if r["rank"] is None or w_ is None or l_ is None:
            raise ValueError(f"順位または勝敗を読めません: {names[i]}")
        g = w_ + l_
        standings.append({"team": names[i], "rank": r["rank"], "wins": w_, "losses": l_,
                          "win_rate_official": None, "points": None, "games": g,
                          "win_rate": f"{w_ / g:.3f}" if g else None, "win_rate_is_computed": g > 0,
                          "set_ratio": ratio, "sets_won": sw, "sets_lost": sl})
    standings.sort(key=lambda x: x["rank"])
    if sorted(s["rank"] for s in standings) != list(range(1, n + 1)):
        warns.append("順位の数字が1から連続していません")
    matches = []
    for i, r in enumerate(star["rows"]):
        for j, (mk, a, b) in r["cells"].items():
            if i < j:
                other = star["rows"][j]["cells"].get(i)
                if a is None or b is None:
                    warns.append(f"セットカウントを読めません: {names[i]} - {names[j]}")
                    continue
                if other and other[1] is not None and (other[1], other[2]) != (b, a):
                    # 公式の表の記入ミスがある。○●の印と矛盾しない側を採用する
                    ok_a = (mk in "○◯◎" and a > b) or (mk in "●▲" and a < b)
                    ok_b = (other[0] in "○◯◎" and other[1] > other[2]) or (other[0] in "●▲" and other[1] < other[2])
                    if not ok_a and ok_b:
                        a, b = other[2], other[1]
                        warns.append(f"星取表の左右が一致しません（○●の印と合う側を採用）: {names[i]} - {names[j]}")
                    else:
                        warns.append(f"星取表の左右が一致しません: {names[i]} - {names[j]}")
                mid = f"p{i + 1}-{j + 1}"
                matches.append({"no": mid, "date": None, "time": None, "venue": None, "home": names[i],
                                "away": names[j], "quarters": [], "status": "played",
                                "home_score": a, "away_score": b, "id": mid})
    w = {nm: 0 for nm in names}
    l = {nm: 0 for nm in names}
    for m in matches:
        win, lose = (m["home"], m["away"]) if m["home_score"] > m["away_score"] else (m["away"], m["home"])
        w[win] += 1
        l[lose] += 1
    for s in standings:
        if (w[s["team"]], l[s["team"]]) != (s["wins"], s["losses"]):
            warns.append(f"勝敗が星取表の集計と合いません: {s['team']} 試合{w[s['team']]}勝{l[s['team']]}敗 / 集計{s['wins']}勝{s['losses']}敗")
    return standings, matches, warns


# ---------------------------------------------------------------- 関西大学バレーボール連盟の星取表（C1様式）

def parse_kansai_star(raw: bytes) -> dict:
    """関西の星取表PDF（文字が入っているもの）→ {title, division, names, rows:[{rank, vals, cells}]}。
    チーム名は正式名称が文字で入っている様式だけを対象にする（略称だけの表や画像だけの表は読まない）。"""
    doc = pdf_open(raw)
    words = doc[0].get_text("words")
    if not words:
        raise ValueError("文字が無い（画像だけの）PDFです")
    title = next((w[4] for w in words if "関西大学バレーボール連盟" in w[4]), "")
    m = re.search(r"(秋季|春季)リーグ戦(男子|女子)(\d)部(上位|下位)?", nfkc(title))
    if not m:
        raise ValueError("大会名を読めません（想定した様式ではありません）")
    season, sex, div, tier = m.group(1), m.group(2), int(m.group(3)), m.group(4)
    # 行: 左端の順位の数字（x<40）を基準に、同じ高さの最初の文字列をチーム名（正式名称）とする
    jun = next((w for w in words if w[4] == "順" and w[0] < 80), None)
    rx = jun[0] if jun else 10
    ranks = sorted((w for w in words if abs(w[0] - rx) < 14 and w[4].isdigit() and w[1] > 140), key=lambda w: w[1])
    rows = []
    names = []
    for rk in ranks:
        rw = sorted((w for w in words if abs(w[1] - rk[1]) < 6 and w is not rk), key=lambda w: w[0])
        nm = next((w for w in rw if not w[4].isdigit() and w[4] not in tuple(MARKS)
                   and not re.fullmatch(r"\d-\d", w[4]) and len(w[4]) >= 2), None)
        if nm is None:
            raise ValueError("チーム名を読めません")
        names.append(nm[4])
        vals = [w for w in rw if w[0] > nm[2] and w[4] not in tuple(MARKS)
                and not re.fullmatch(r"\d-\d", w[4]) and re.fullmatch(r"[\d.]+|MAX", w[4])]
        rows.append({"rank": int(rk[4]), "y": rk[1], "cells": {}, "vals": [w[4] for w in vals],
                     "marks": [w for w in rw if w[4] in tuple(MARKS)],
                     "scores": [w for w in rw if re.fullmatch(r"\d-\d", w[4])]})
    n = len(rows)
    if n < 2:
        raise ValueError("行を読めません")
    # マークの x を列に割り当てる（各列に少なくとも1つのマークがある）
    mx = _cluster([mk[0] for r in rows for mk in r["marks"]], 6)
    colx = [sum(g) / len(g) for g in mx]
    if len(colx) != n:
        raise ValueError(f"列数が合いません（マークの列{len(colx)} / 行{n}）")
    for r in rows:
        for mk in r["marks"]:
            j = min(range(n), key=lambda k: abs(colx[k] - mk[0]))
            sc = min(r["scores"], key=lambda w: abs(w[0] - (mk[0] + 25)), default=None)
            if sc is None or abs(sc[0] - (mk[0] + 25)) > 15:
                r["cells"][j] = (mk[4], None, None)
                continue
            a_, b_ = sc[4].split("-")
            r["cells"][j] = (mk[4], int(a_), int(b_))
    return {"title": nfkc(title), "season": season, "sex": sex, "div": div, "tier": tier,
            "names": names, "rows": rows}


def combine_kansai(star: dict):
    """関西の星取表から順位表と試合一覧を作る（日付は公表されていない）。"""
    warns = []
    names = star["names"]
    n = len(names)
    standings = []
    for i, r in enumerate(star["rows"]):
        v = r["vals"]
        if len(v) != 11:
            raise ValueError(f"集計の列数が想定外です: {v}")
        def num(x):
            try:
                return float(x) if "." in x else int(x)
            except ValueError:
                return None
        g, pts, w_, l_, _wr, sw, sl, ratio, pf, pa, _pr = [num(x) for x in v]
        if w_ is None or l_ is None:
            raise ValueError(f"勝敗を読めません: {names[i]}")
        standings.append({"team": names[i], "rank": r["rank"], "wins": w_, "losses": l_,
                          "win_rate_official": f"{(_wr if _wr is not None else w_ / (w_ + l_)):.3f}" if (w_ + l_) else None,
                          "points": pts, "games": w_ + l_,
                          "win_rate": f"{(_wr if _wr is not None else w_ / (w_ + l_)):.3f}" if (w_ + l_) else None,
                          "win_rate_is_computed": False, "set_ratio": ratio, "sets_won": sw, "sets_lost": sl})
    standings.sort(key=lambda x: x["rank"])
    matches = []
    for i, r in enumerate(star["rows"]):
        for j, (mk, a, b) in r["cells"].items():
            if i < j:
                other = star["rows"][j]["cells"].get(i)
                if a is None:
                    warns.append(f"セットカウントを読めません: {names[i]} - {names[j]}")
                    continue
                if other and other[1] is not None and (other[1], other[2]) != (b, a):
                    warns.append(f"星取表の左右が一致しません: {names[i]} - {names[j]}")
                mid = f"p{i + 1}-{j + 1}"
                matches.append({"no": mid, "date": None, "time": None, "venue": None, "home": names[i],
                                "away": names[j], "quarters": [], "status": "played",
                                "home_score": a, "away_score": b, "id": mid})
    w = {nm: 0 for nm in names}
    l = {nm: 0 for nm in names}
    for m in matches:
        win, lose = (m["home"], m["away"]) if m["home_score"] > m["away_score"] else (m["away"], m["home"])
        w[win] += 1
        l[lose] += 1
    for s in standings:
        if (w[s["team"]], l[s["team"]]) != (s["wins"], s["losses"]):
            warns.append(f"勝敗が星取表の集計と合いません: {s['team']} 試合{w[s['team']]}勝{l[s['team']]}敗 / 集計{s['wins']}勝{s['losses']}敗")
    return standings, matches, warns

# -*- coding: utf-8 -*-
"""関西学生ハンドボール連盟の星取表PDFの解析（PyMuPDF）。

表は行=大学、列=同じ順の大学の総当たり表。右上の三角に「自校の得点 / 前半・後半 / 相手の得点」が入る。
読み取るのは大学名・スコア・順位表の数字のみ。得点ランキングの選手名は読まない。
"""
import re

import pymupdf

STAT_NAMES = ["勝ち点", "得点", "失点", "数", "勝", "分", "敗", "差"]
NUM = re.compile(r"^[-−－]?\d+$")


def _num(s):
    return int(s.replace("−", "-").replace("－", "-"))


def _split_stat_header(w):
    """'数勝分敗' のように連結された見出しを、文字幅で按分して列に分ける。"""
    x0, x1, t = w[0], w[2], w[4]
    parts, i = [], 0
    while i < len(t):
        for n in STAT_NAMES:
            if t.startswith(n, i):
                parts.append(n)
                i += len(n)
                break
        else:
            return []
    unit = (x1 - x0) / len(t)
    out, pos = [], 0
    for n in parts:
        out.append((n, x0 + unit * (pos + len(n) / 2)))
        pos += len(n)
    return out


def _cluster(vals, tol):
    groups = []
    for v in sorted(vals):
        if groups and v - groups[-1][-1] <= tol:
            groups[-1].append(v)
        else:
            groups.append([v])
    return groups


def parse_pdf(data: bytes):
    """戻り値: ブロックのリスト。各ブロックは
    {"block": "A"/None, "teams": [...], "matches": [(i,j,a,b,halves)], "stats": {team: {...}}, "ranking": [...]}"""
    doc = pymupdf.open(stream=data, filetype="pdf")
    words = doc[0].get_text("words")
    vrules = []   # 縦罫線 (x, y0, y1)
    for dr in doc[0].get_drawings():
        for it in dr["items"]:
            if it[0] == "re":
                r = it[1]
                if r.width < 2.5 and r.height > 15:
                    vrules.append(((r.x0 + r.x1) / 2, r.y0, r.y1))
            elif it[0] == "l" and abs(it[1].x - it[2].x) < 0.5 and abs(it[1].y - it[2].y) > 15:
                vrules.append((it[1].x, min(it[1].y, it[2].y), max(it[1].y, it[2].y)))
    W = [(w[0], w[1], w[2], w[3], w[4]) for w in words]
    yc = lambda w: (w[1] + w[3]) / 2
    xc = lambda w: (w[0] + w[2]) / 2
    # 見出し行（統計列の見出しを含む行）
    heads = []
    for w in W:
        if w[4] in ("数", "数勝分敗") or (w[4].startswith("数") and len(_split_stat_header(w)) >= 2):
            heads.append(w)
    heads.sort(key=yc)
    blocks = []
    for bi, hw in enumerate(heads):
        hy = yc(hw)
        ny = yc(heads[bi + 1]) - 15 if bi + 1 < len(heads) else 1e9   # 次の表の見出し（ブロック名の行）の手前まで
        hrow = [w for w in W if abs(yc(w) - hy) < 4]
        stat_cols = []
        for w in hrow:
            if w[0] >= hw[0] - 1:
                sp = _split_stat_header(w)
                if sp:
                    stat_cols += sp
        stat_x0 = min(w[0] for w in hrow if w[0] >= hw[0] - 1)
        abbrs = sorted((w for w in hrow if w[2] < stat_x0 - 1 and not NUM.match(w[4])), key=xc)
        n = len(abbrs)
        col_x = [xc(w) for w in abbrs]
        first_left = min(w[0] for w in abbrs)
        rx = sorted({round(x, 0) for x, y0, y1 in vrules if y0 < hy < y1})
        col_b = []
        for k in range(n):
            L = max([x for x in rx if x <= abbrs[k][0] + 1] or [abbrs[k][0] - 30])
            R = min([x for x in rx if x >= abbrs[k][2] - 1] or [abbrs[k][2] + 30])
            col_b.append((L, R))
        # ブロック名（女子A など。見出し行の少し上にある）
        bname = None
        for w in W:
            if hy - 70 < yc(w) < hy - 3 and re.fullmatch(r"[男女]子[A-Z]", w[4]):
                bname = w[4][-1]
        # 行の大学名（左の列）
        names = [w for w in W if w[2] < first_left - 1 and yc(w) > hy + 5 and yc(w) < ny
                 and not NUM.match(w[4])]
        clusters = _cluster([yc(w) for w in names], 4)
        rows = []
        for cl in clusters[:n]:
            mid = sum(cl) / len(cl)
            nm = "".join(w[4] for w in sorted((w for w in names if abs(yc(w) - mid) < 5), key=xc))
            rows.append((mid, nm))
        if len(rows) != n:
            raise RuntimeError(f"行数{len(rows)}と列数{n}が合いません")
        teams = [r[1] for r in rows]
        row_y = [r[0] for r in rows]
        pitch = (row_y[-1] - row_y[0]) / (n - 1) if n > 1 else 30
        last_bottom = row_y[-1] + pitch / 2
        # セルごとの語
        cells = {}
        statw = {}
        for w in W:
            if yc(w) <= hy + 5 or yc(w) > last_bottom:
                continue
            if w[2] < first_left - 1:
                continue
            ri = min(range(n), key=lambda k: abs(row_y[k] - yc(w)))
            if abs(row_y[ri] - yc(w)) > pitch / 2 + 1:
                continue
            if w[0] >= stat_x0 - 3:
                ci = min(range(len(stat_cols)), key=lambda k: abs(stat_cols[k][1] - xc(w)))
                if NUM.match(w[4]):
                    statw.setdefault(teams[ri], {})[stat_cols[ci][0]] = _num(w[4])
            else:
                ci = next((k for k in range(n) if col_b[k][0] - 1 <= xc(w) <= col_b[k][1] + 1), None)
                if ci is None:
                    ci = min(range(n), key=lambda k: abs(col_x[k] - xc(w)))
                cells.setdefault((ri, ci), []).append(w)
        stats = {}
        for t in teams:
            s = statw.get(t, {})
            stats[t] = {"数": s.get("数", 0), "勝": s.get("勝", 0), "分": s.get("分", 0), "敗": s.get("敗", 0),
                        "得点": s.get("得点", 0), "失点": s.get("失点", 0), "差": s.get("差", 0),
                        "勝ち点": s.get("勝ち点", 0)}
        # 試合（右上の三角）
        matches = []
        for (i, j), ws in sorted(cells.items()):
            if i >= j:
                continue
            nums = [w for w in ws if re.fullmatch(r"\d+|#+", w[4])]
            sym = next((w[4] for w in ws if w[4] in ("〇", "○", "◯", "×", "△")), None)
            if not nums:
                continue
            groups = _cluster([yc(w) for w in nums + [w for w in ws if w[4] in "-–－ー"]], 2.5)
            halves, edges = [], []
            for g in groups:
                gw = sorted((w for w in ws if g[0] - 2.6 <= yc(w) <= g[-1] + 2.6
                             and (re.fullmatch(r"\d+|#+", w[4]) or w[4] in "-–－ー")), key=xc)
                toks = [w[4] for w in gw]
                if len(gw) == 3 and toks[1] in "-–－ー":
                    halves.append((toks[0], toks[2]))
                else:
                    edges += [(xc(w), w[4]) for w in gw if w[4] not in "-–－ー"]
            edges.sort()
            cx = col_x[j]
            left = [t for x, t in edges if x < (col_x[j] + 0) and abs(x - cx) > 0 and x < cx]
            # 左端の合計 = セルの左端寄り、右端の合計 = 右端寄り。セル中央（列の中心）より左/右で分ける
            left = [t for x, t in edges if x < cx]
            right = [t for x, t in edges if x >= cx]
            matches.append((i, j, left[0] if left else None, right[-1] if right else None, halves, sym))
        # 順位（表の左下の一覧。大学名のみ）
        rk = []
        for w in sorted((w for w in W if yc(w) > last_bottom + 3 and w[0] < first_left + 5
                         and not NUM.match(w[4]) and len(w[4]) >= 3), key=lambda w: (round(yc(w) / 4), xc(w))):
            cand = [k for k, t in enumerate(teams) if t.startswith(w[4]) or w[4].startswith(t)]
            if len(cand) == 1 and cand[0] not in [r[0] for r in rk]:
                rk.append((cand[0], w[4]))
        # 表の行の大学名と一覧の大学名の長い方を正式な表記にそろえる（行の名前が切れている場合がある）
        canon = {}
        for k, nm in rk:
            canon[k] = max(teams[k], nm, key=len)
        teams = [canon.get(k, t) for k, t in enumerate(teams)]
        stats = {teams[k]: v for k, v in enumerate(stats.values())}
        rk = [teams[k] for k, _ in rk]
        blocks.append({"block": bname, "teams": teams, "matches": matches, "stats": stats,
                       "ranking": rk, "raw_cells": None})
    return blocks


def build_block(b):
    """解析結果から試合・順位表を作る。ブロック内の整合（勝ち点・勝敗）を確認し、警告のリストも返す。"""
    warns = []
    teams = b["teams"]
    stats = b["stats"]
    matches = []
    # 不明な合計（## で読めないセル）を、行の得点合計から求める
    known = {}
    pending = []
    for (i, j, a, c, halves, sym) in b["matches"]:
        a_ok = a is not None and a.isdigit()
        c_ok = c is not None and c.isdigit()
        if a_ok and c_ok:
            known[(i, j)] = (int(a), int(c), halves, sym)
        elif halves and all(x.isdigit() and y.isdigit() for x, y in halves):
            known[(i, j)] = (sum(int(x) for x, _ in halves), sum(int(y) for _, y in halves), halves, sym)
        else:
            pending.append((i, j, a, c, halves, sym))
    for (i, j, a, c, halves, sym) in pending:
        # 右（相手）の合計と前半後半の合計から、自校の合計を補う
        if c is not None and c.isdigit() and not (a and a.isdigit()):
            if sum(1 for p in pending if i in (p[0], p[1])) != 1:
                warns.append(f"{teams[i]}-{teams[j]}: スコアを読み取れず除外")
                continue
            others = sum(v[0] for (ii, jj), v in known.items() if ii == i)
            tot = stats[teams[i]]["得点"]
            others_lower = sum(v[1] for (ii, jj), v in known.items() if jj == i)
            left = tot - others - others_lower
            known[(i, j)] = (left, int(c), None, sym)
            warns.append(f"{teams[i]}-{teams[j]}: 自校得点を行の得点合計から補った({left})")
        else:
            warns.append(f"{teams[i]}-{teams[j]}: スコアを読み取れず除外")
    def tally(items):
        c = {t: {"勝": 0, "分": 0, "敗": 0} for t in teams}
        for (i, j), (a, d, _h, _s) in items:
            for t, f, g in ((teams[i], a, d), (teams[j], d, a)):
                c[t]["勝" if f > g else "敗" if f < g else "分"] += 1
        return c
    exp_of = {"〇": 1, "○": 1, "◯": 1, "×": -1, "△": 0}
    conflicts = [(k, v) for k, v in known.items()
                 if exp_of.get(v[3]) is not None and exp_of[v[3]] != (v[0] > v[1]) - (v[0] < v[1])]
    base = tally([(k, v) for k, v in known.items() if (k, v) not in conflicts])
    for (i, j), (a, c, halves, sym) in conflicts:
        t = teams[i]
        off = stats[t]
        # 公式の勝敗数が「スコアの結果」と一致するならスコアを採用、「記号の結果」と一致するなら除外する
        got = (a > c) - (a < c)
        key = {1: "勝", -1: "敗", 0: "分"}
        need_score = off[key[got]] - base[t][key[got]]
        if need_score > 0:
            base[t][key[got]] += 1
            warns.append(f"{teams[i]}-{teams[j]}: 公式の○×はスコアと食い違うが、公式の勝敗数はスコア({a}-{c})どおり。スコアを採用")
        else:
            del known[(i, j)]
            warns.append(f"{teams[i]}-{teams[j]}: 公式の○×とスコア({a}-{c})が食い違い、公式の勝敗数は○×どおり。試合を除外")
    for (i, j), (a, c, halves, sym) in sorted(known.items()):
        matches.append({"i": i, "j": j, "home": teams[i], "away": teams[j], "home_score": a, "away_score": c,
                        "halves": [[int(x), int(y)] for x, y in halves] if halves else []})
    # 計算値との照合
    comp = {t: {"勝": 0, "分": 0, "敗": 0, "得点": 0, "失点": 0} for t in teams}
    for m in matches:
        a, c = m["home_score"], m["away_score"]
        for t, f, g in ((m["home"], a, c), (m["away"], c, a)):
            comp[t]["得点"] += f
            comp[t]["失点"] += g
            comp[t]["勝" if f > g else "敗" if f < g else "分"] += 1
    for t in teams:
        s = stats[t]
        for k in ("勝", "分", "敗"):
            if s[k] != comp[t][k]:
                warns.append(f"{t} {k}: 公式{s[k]} / 試合から計算{comp[t][k]}")
    return matches, warns


def make_standings(b):
    """順位表。順位は公式の一覧の並び。一覧が空の場合は勝ち点が同じ大学を同順位として並べる。"""
    teams, stats = b["teams"], b["stats"]
    rk = b["ranking"]
    official = len(rk) == len(teams)
    if official:
        order = rk
    else:
        order = sorted(teams, key=lambda t: (-stats[t]["勝ち点"], -stats[t]["差"], -stats[t]["得点"]))
    rows, prev, prank = [], None, 0
    for pos, t in enumerate(order, 1):
        s = stats[t]
        rank = pos
        if not official:
            rank = prank if prev == s["勝ち点"] else pos
            prev, prank = s["勝ち点"], rank
        rows.append({"team": t, "rank": rank, "wins": s["勝"], "draws": s["分"], "losses": s["敗"],
                     "games": s["数"] or (s["勝"] + s["分"] + s["敗"]), "points": s["勝ち点"],
                     "goals_for": s["得点"], "goals_against": s["失点"]})
    return rows, official

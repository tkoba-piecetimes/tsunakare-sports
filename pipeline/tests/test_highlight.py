import sys
import types
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
import generate_site as gs  # noqa: E402
from hub import highlight, journey, store, versus  # noqa: E402

A, B = "明治大学", "早稲田大学"
QS = [[20, 10], [10, 10], [10, 10], [10, 10]]


def match(mid, home, hs, away, as_, day, quarters=()):
    return {"id": mid, "home": home, "away": away, "home_score": hs, "away_score": as_, "date": day,
            "time": None, "venue": None, "status": "played", "quarters": list(quarters)}


def comp(code, matches):
    return store.Comp("basketball", "league", {"code": code, "matches": matches, "meta": {
        "season_year": 2026, "name": code, "label": code, "code": code, "gender": "男子"}})


class HighlightTest(unittest.TestCase):
    def found(self, m, before=()):
        cup, league = comp("inca-m", [m]), comp("リーグ", list(before))
        data = types.SimpleNamespace(unis={A: {"slug": "a", "entries": []}, B: {"slug": "b", "entries": []}})
        ix = types.SimpleNamespace(data=data, ordered=lambda c: c.matches, pairs={(A, B): [(league, x) for x in before] + [(cup, m)]})
        return highlight.fact(ix, cup, m)

    def test_revenge_needs_all_earlier_losses(self):
        m = match("9", A, 50, B, 40, "2026-12-10", QS)
        lost, won = match("1", B, 70, A, 60, "2026-09-01"), match("2", A, 70, B, 60, "2026-10-01")
        kind, text, prev = self.found(m, [lost])
        self.assertEqual((kind, prev[1]["id"]), ("雪辱", "1"))
        self.assertEqual(text, f"{A}が、リーグで前回敗れた{B}に勝利。")
        self.assertIsNone(self.found(m, [lost, won]))
        later = match("3", B, 70, A, 60, "2026-12-20")
        self.assertIsNone(self.found(m, [later]))

    def test_comeback_is_seen_from_winner(self):
        m = match("9", A, 50, B, 55, "2026-12-10", [[20, 10], [10, 10], [10, 10], [10, 25]])
        self.assertIn(f"第3クォーター終了時の10点差を、{B}が", self.found(m)[1])

    def test_bad_quarter_table_is_not_used(self):
        m = match("9", A, 80, B, 40, "2026-12-10", QS)
        self.assertIsNone(self.found(m))

    def streak(self, *scores):
        """B の連戦のあと、A が B に勝つ試合の見どころ。scores は B の得点（相手は40点）。"""
        ms = [match(str(i), B, n, "法政大学", 40, f"2026-09-{i:02}") for i, n in enumerate(scores, 1)]
        ms.append(match("9", A, 70, B, 50, "2026-09-20"))
        league = comp("kanto-m-1", ms)
        data = types.SimpleNamespace(unis={})
        ix = types.SimpleNamespace(data=data, pairs={}, ordered=lambda c: c.matches)
        return highlight.fact(ix, league, ms[-1])

    def test_stopping_a_streak(self):
        self.assertEqual(self.streak(60, 60, 60, 60)[1], f"開幕から4連勝中だった{B}に、{A}が勝利。")
        self.assertEqual(self.streak(30, 60, 60, 60, 60)[1], f"4連勝中だった{B}に、{A}が勝利。")
        self.assertIsNone(self.streak(60, 60, 60))

    def test_zero_score_breaks_streak(self):
        ms = self.streak(60, 0, 60, 60, 60)
        self.assertIsNone(ms)

    def undated(self, code, name, rows, order=None):
        ms = [match(str(i), *row, None) for i, row in enumerate(rows, 1)]
        for m in ms:
            m["time"] = None
        names = sorted({n for m in ms for n in (m["home"], m["away"])})
        wins = {n: sum((m["home"] == n) == (m["home_score"] > m["away_score"]) and n in (m["home"], m["away"])
                       for m in ms) for n in names}
        table = [{"team": n, "rank": i, "wins": wins[n]} for i, n in enumerate(order or names, 1)]
        return store.Comp("volleyball", "league", {"code": code, "matches": ms, "standings": table, "meta": {
            "season_year": 2026, "name": name, "label": name, "code": code, "gender": "男子"}})

    def index(self, *pairs):
        data = types.SimpleNamespace(unis={})
        return types.SimpleNamespace(data=data, pairs={(A, B): list(pairs)}, ordered=lambda c: c.matches)

    def test_undated_spring_loss_then_autumn_win(self):
        spring = self.undated("s", "春季1部", [(B, 3, A, 0)])
        autumn = self.undated("a", "秋季1部", [(A, 3, B, 0)])
        ix = self.index((spring, spring.matches[0]), (autumn, autumn.matches[0]))
        self.assertEqual(highlight.fact(ix, autumn, autumn.matches[0])[1], f"{A}が、春季1部で前回敗れた{B}に勝利。")
        self.assertNotEqual(highlight.fact(ix, spring, spring.matches[0])[0], "雪辱")

    def test_undated_same_season_has_no_order(self):
        league = self.undated("a", "秋季1部", [(B, 3, A, 0), (A, 3, B, 0)])
        ix = self.index(*((league, m) for m in league.matches))
        found = highlight.fact(ix, league, league.matches[1])
        self.assertNotIn("前回", found[1] if found else "")
        self.assertEqual(highlight._streak(ix, league, league.matches[1], B, True), (0, False))

    def test_table_facts(self):
        C, D = "法政大学", "東海大学"
        league = self.undated("a", "秋季1部", [(A, 3, B, 0), (A, 3, C, 0), (D, 3, A, 1), (B, 3, C, 0), (B, 3, D, 0), (C, 3, D, 0)],
                              [A, B, C, D])
        texts = [(highlight.fact(self.index(), league, m) or ("", ""))[1] for m in league.matches]
        self.assertEqual(texts[0], f"リーグ1位と2位の直接対決は、{A}が3-0で勝利。")
        self.assertEqual(texts[2], f"リーグ1位の{A}に、1つの黒星をつけたのは{D}。")

    def test_draw_has_no_highlight(self):
        self.assertIsNone(self.found(match("9", A, 50, B, 50, "2026-12-10")))


if __name__ == "__main__":
    unittest.main()

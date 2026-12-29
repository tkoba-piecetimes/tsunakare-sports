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

    def test_draw_has_no_highlight(self):
        self.assertIsNone(self.found(match("9", A, 50, B, 50, "2026-12-10")))


if __name__ == "__main__":
    unittest.main()

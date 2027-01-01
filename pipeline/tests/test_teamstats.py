# -*- coding: utf-8 -*-
import json
import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
from highschool import build as hs  # noqa: E402
from hub import teamstats as ts  # noqa: E402


def match(h, a, x, y, **kw):
    return dict({"home": h, "away": a, "home_score": x, "away_score": y, "status": "played", "quarters": []}, **kw)


class TeamStats(unittest.TestCase):
    def test_tally(self):
        t = ts.tally([match("A", "B", 3, 0), match("B", "A", 2, 1), match("A", "B", None, None, status="scheduled")])
        self.assertEqual(t["A"], {"games": 2, "gf": 4, "ga": 2, "best": 3, "clean": 1})
        self.assertEqual(t["B"], {"games": 2, "gf": 2, "ga": 4, "best": 2, "clean": 0})

    def test_disagreement_hides_comp(self):
        ms = [match("A", "B", 3, 0)]
        self.assertTrue(ts.agrees(ms, [{"team": "A", "goals_for": 3, "goals_against": 0}]))
        self.assertFalse(ts.agrees(ms, [{"team": "A", "goals_for": 4, "goals_against": 0}]))
        self.assertFalse(ts.agrees(ms, [{"team": "A", "games": 2}]))
        self.assertFalse(ts.agrees(ms, []))

    def test_forfeits_are_excluded(self):
        teams = "ABCDE"
        ms = [match(a, b, 2, 1) for i, a in enumerate(teams) for b in teams[i + 1:]]
        ms[0].update(home_score=3, away_score=0, note="不戦勝（棄権）")
        st = [{"team": t, "games": 4} for t in teams]
        rows, skipped = ts.comp_rows(ms, st)
        self.assertEqual(skipped, 1)
        self.assertEqual({r["team"]: r["games"] for r in rows}, {"A": 3, "B": 3, "C": 4, "D": 4, "E": 4})

    def test_ties_share_rank(self):
        rows = [{"team": t, "v": v} for t, v in (("A", 1.04), ("B", 1.01), ("C", 0.5))]
        self.assertEqual([n for n, _ in ts.ranked(rows, lambda r: r["v"])], [1, 1, 3])

    def test_round_half_up(self):
        self.assertEqual([ts.r1(x) for x in (61 / 4, 9 / 4, 4.24, 0, 1.05)], [15.3, 2.3, 4.2, 0, 1.1])

    def test_highschool_totals(self):
        for p in hs.DATA.glob("*.json"):
            ms = json.loads(p.read_text(encoding="utf-8"))["matches"]
            t = ts.tally(ms).values()
            total = sum(m["home_score"] + m["away_score"] for m in ms)
            self.assertEqual((sum(x["gf"] for x in t), sum(x["ga"] for x in t)), (total, total))


if __name__ == "__main__":
    unittest.main()

# -*- coding: utf-8 -*-
"""記録の集計（pipeline/hub/records.py）のテスト。実行: python -m unittest discover -s pipeline/tests"""
import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
from hub import records as r  # noqa: E402


def match(home, away, hs, as_, date="2026-09-01", **kw):
    m = {"id": f"{home}-{away}-{date}", "home": home, "away": away, "home_score": hs, "away_score": as_,
         "date": date, "time": None, "status": "played", "quarters": [], "gender": "男子"}
    m.update(kw)
    return m


class Comebacks(unittest.TestCase):
    def test_q4_comeback(self):
        m = match("A", "B", 70, 68, quarters=[[10, 20], [15, 20], [15, 18], [30, 10]])
        found, n = r.comebacks([m], "q4")
        self.assertEqual(n, 1)
        self.assertEqual(found[0][:4], (18, "A", 40, 58))

    def test_away_side_comeback_with_overtime(self):
        m = match("A", "B", 60, 65, quarters=[[20, 10], [15, 15], [15, 15], [5, 15], [5, 10]])
        found, _ = r.comebacks([m], "q4")
        self.assertEqual(found[0][:4], (10, "B", 40, 50))

    def test_no_comeback_when_winner_led_or_level(self):
        led = match("A", "B", 40, 30, quarters=[[10, 5], [10, 5], [10, 10], [10, 10]])
        level = match("A", "B", 40, 35, quarters=[[10, 10], [10, 10], [10, 10], [10, 5]])
        self.assertEqual(r.comebacks([led, level], "q4"), ([], 2))

    def test_half_comeback(self):
        m = match("A", "B", 30, 28, halves=[[10, 16], [20, 12]])
        found, _ = r.comebacks([m], "half")
        self.assertEqual(found[0][:4], (6, "A", 10, 16))

    def test_inconsistent_or_missing_data_is_excluded(self):
        bad_sum = match("A", "B", 90, 50, quarters=[[1, 2], [1, 2], [1, 2], [1, 2]])
        forfeit = match("A", "B", 20, 0, quarters=[[20, 0], [0, 0], [0, 0], [0, 0]])
        none = match("A", "B", None, None, status="scheduled")
        self.assertEqual(r.comebacks([bad_sum, forfeit, none], "q4"), ([], 0))


class Extremes(unittest.TestCase):
    def test_draw_and_null_score_are_excluded(self):
        ms = [match("A", "B", 20, 20), match("C", "D", 25, 24), match("E", "F", None, None, status="cancelled")]
        value, found, n = r.extreme(ms, r.margin, min)
        self.assertEqual((value, len(found), n), (1, 1, 1))

    def test_no_scored_match(self):
        self.assertIsNone(r.extreme([match("A", "B", None, None, status="unscored")], r.margin, min))


class Streaks(unittest.TestCase):
    def test_streak_is_broken_by_draw_and_loss(self):
        ms = [match("A", "B", 2, 1, "2026-09-01"), match("A", "C", 2, 1, "2026-09-02"),
              match("A", "D", 1, 1, "2026-09-03"), match("E", "A", 0, 1, "2026-09-04"),
              match("A", "F", 0, 1, "2026-09-05")]
        self.assertEqual(r.win_streaks(ms)[("男子", "A")], 2)

    def test_team_with_undated_match_is_excluded(self):
        ms = [match("A", "B", 2, 1), match("A", "C", 2, 1, None)]
        out = r.win_streaks(ms)
        self.assertNotIn(("男子", "A"), out)
        self.assertIn(("男子", "B"), out)

    def test_team_with_scheduled_match_keeps_played_results(self):
        ms = [match("A", "B", 2, 1), match("A", "C", None, None, "2027-01-01", status="scheduled")]
        self.assertEqual(r.win_streaks(ms, today="2026-12-31")[("男子", "A")], 1)

    def test_same_day_order(self):
        ms = [match("A", "B", 2, 1), match("A", "C", 1, 2)]
        self.assertNotIn(("男子", "A"), r.win_streaks(ms))
        timed = [match("A", "B", 1, 2, time="9:00"), match("A", "C", 2, 1, time="13:00")]
        self.assertEqual(r.win_streaks(timed)[("男子", "A")], 1)

    def test_genders_are_separate(self):
        ms = [match("A", "B", 2, 1), match("A", "B", 2, 1, "2026-09-02", gender="女子")]
        out = r.win_streaks(ms)
        self.assertEqual((out[("男子", "A")], out[("女子", "A")]), (1, 1))


class MarginalData(unittest.TestCase):
    def test_reversed_duplicate_is_removed(self):
        ms = [match("A", "B", 9, 10), match("A", "B", 10, 9), match("C", "D", 3, 1), match("C", "D", 3, 1)]
        self.assertEqual([m["home"] for m in r.drop_reversed(ms)], ["C", "C"])

    def test_pk_counts_as_win_and_overdue_match_excludes_team(self):
        pk = [match("A", "B", 1, 1, pk=[5, 4])]
        self.assertEqual(r.win_streaks(pk)[("男子", "A")], 1)
        ms = [match("A", "B", 2, 1), match("A", "C", None, None, "2026-09-05", status="scheduled")]
        self.assertNotIn(("男子", "A"), r.win_streaks(ms, today="2026-12-01"))

    def test_winner_gap_when_fewer_points_rank_higher(self):
        rows = [{"rank": 1, "team": "A", "points": 42}, {"rank": 2, "team": "B", "points": 151}]
        self.assertEqual(r.winner_gap(rows), (["A"], 42, 109))


class Standings(unittest.TestCase):
    def test_unbeaten(self):
        st = [{"team": "A", "wins": 3, "losses": 0, "draws": 0}, {"team": "B", "wins": 3, "losses": 0, "draws": 1},
              {"team": "C", "wins": 2, "losses": 0}, {"team": "D", "wins": None, "losses": None}]
        self.assertEqual([x["team"] for x in r.unbeaten(st, [])], ["A"])
        self.assertEqual(r.unbeaten(st, [match("A", "B", None, None, status="scheduled")]), [])


class Meets(unittest.TestCase):
    def test_winner_gap(self):
        rows = [{"rank": 1, "team": "A", "points": 50.5}, {"rank": 2, "team": "B", "points": 40}]
        self.assertEqual(r.winner_gap(rows), (["A"], 50.5, 10.5))
        tie = [{"rank": 1, "team": "A", "points": 5}, {"rank": 1, "team": "B", "points": 5}]
        self.assertEqual(r.winner_gap(tie), (["A", "B"], 5, 0))
        no_points = [{"rank": 1, "team": "A", "points": None}]
        self.assertEqual(r.winner_gap(no_points), (["A"], None, None))

    def test_consecutive_titles_do_not_bridge_missing_years(self):
        winners = {2022: {"A"}, 2024: {"A"}, 2025: {"A"}, 2026: {"B"}}
        self.assertEqual(r.consecutive_titles(winners), [("A", 2024, 2025)])


class Years(unittest.TestCase):
    def test_year_matches_does_not_mix_years(self):
        class Comp:
            kind, code, meta = "league", "x", {"gender": "男子"}

            def __init__(self, year, ms):
                self.year, self.matches = year, ms

        class Data:
            comps = [Comp(2024, [match("A", "B", 1, 0)]), Comp(2026, [match("C", "D", 1, 0)])]

            def comps_of(self, sport, year=None):
                return [c for c in self.comps if year is None or c.year == year]

        self.assertEqual([m["home"] for m in r.year_matches(Data(), "s", 2026)], ["C"])


if __name__ == "__main__":
    unittest.main()

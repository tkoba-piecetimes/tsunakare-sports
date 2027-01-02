# -*- coding: utf-8 -*-
"""逆転カードの得点と選定条件を検証する。"""
import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from hub.curiosity import match_story, select_group


def game(**changes):
    m = dict(status="played", home="国際武道大学", away="埼玉工業大学",
             home_score=79, away_score=77, date="2026-09-13", comp="league",
             quarters=[[16, 30], [19, 21], [15, 17], [29, 9]])
    m.update(changes)
    return m


class StoryTests(unittest.TestCase):
    def test_winner_and_periods(self):
        s = match_story(game())
        self.assertEqual((s["winner"], s["opponent"], s["gap"], s["score"]),
                         ("国際武道大学", "埼玉工業大学", 18, (79, 77)))
        away = match_story(game(home="埼玉工業大学", away="国際武道大学",
                                home_score=77, away_score=79,
                                quarters=[[30, 16], [21, 19], [17, 15], [9, 29]]))
        self.assertEqual(away["periods"], s["periods"])
        self.assertEqual(away["gap"], s["gap"])

    def test_invalid_records(self):
        for change in (dict(status="scheduled"), dict(home=""), dict(away="国際武道大学"),
                       dict(date="2026-02-30"), dict(home_score=None), dict(home_score=80),
                       dict(quarters=[[16, 30], [19, 21], [15, 17]]),
                       dict(quarters=[[79, 77], [0, 0], [0, 0], [0, 0]]),
                       dict(quarters=[[16, 30], [19, 21], [15, 17], [-1, 9]]),
                       dict(quarters=[[16, 30], [19, 21], [15, 17], [True, 9]])):
            with self.subTest(change=change):
                self.assertIsNone(match_story(game(**change)))

    def test_halves_and_missing_date(self):
        s = match_story(game(home="京都府立医科大学", away="和歌山大学", date=None,
                             home_score=33, away_score=31, quarters=None,
                             halves=[[13, 19], [20, 12]]))
        self.assertEqual((s["kind"], s["gap"], s["score"], s["date"]), ("half", 6, (33, 31), None))

    def test_selection_and_ties(self):
        row = match_story(game())
        self.assertIsNone(select_group([row] * 19, 10))
        self.assertIsNone(select_group([row] * 20, 19))
        newer = dict(row, date="2026-10-01")
        chosen = select_group([row, newer] + [dict(row, gap=0)] * 18, 10)
        self.assertEqual((chosen["date"], chosen["sample"], chosen["ties"]), ("2026-10-01", 20, 2))

    def test_non_comeback_is_in_sample(self):
        s = match_story(game(home_score=79, away_score=77,
                             quarters=[[25, 20], [20, 19], [18, 19], [16, 19]]))
        self.assertEqual(s["gap"], 0)


if __name__ == "__main__":
    unittest.main()

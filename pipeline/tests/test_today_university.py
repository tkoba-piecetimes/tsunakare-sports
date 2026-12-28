# -*- coding: utf-8 -*-
"""日本時間の今日、勝敗の見分け、大学ページの部品のテスト。"""
import sys
import unittest
from datetime import date, datetime, timezone
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
import generate_site as gs  # noqa: E402
from config import today_jst  # noqa: E402
from hub import pages, store, universities  # noqa: E402


class TodayJst(unittest.TestCase):
    def test_utc_evening_is_next_day_in_japan(self):
        self.assertEqual(today_jst(datetime(2026, 12, 27, 21, 30, tzinfo=timezone.utc)), date(2026, 12, 28))
        self.assertEqual(today_jst(datetime(2026, 12, 31, 21, 30, tzinfo=timezone.utc)), date(2027, 1, 1))

    def test_before_japan_midnight_stays(self):
        self.assertEqual(today_jst(datetime(2026, 12, 27, 14, 59, tzinfo=timezone.utc)), date(2026, 12, 27))


def data_with(*names):
    data = store.Data(gs, {})
    for n in names:
        data.uni(n)["slug"] = n.lower()
    return data


def row(data, hs, as_, pk=None, status="played"):
    comp = store.Comp("soccer", "league", {"code": "x", "meta": {"season_year": 2026, "name": "L"}})
    m = {"id": "m1", "home": "A", "away": "B", "home_score": hs, "away_score": as_, "pk": pk,
         "status": status, "date": "2026-09-01", "time": None}
    return pages.result_row(data, {"sport": "soccer", "comp": comp, "date": m["date"], "m": m}, "")


class ResultRow(unittest.TestCase):
    def test_winner_and_loser(self):
        html = row(data_with("A", "B"), 1, 3)
        self.assertIn('<span class="res-lose"><a href="universities/a/index.html">A</a></span>', html)
        self.assertIn('<span class="res-win"><span class="win-mark">勝</span><a href="universities/b/index.html">B</a>', html)

    def test_pk_decides_winner(self):
        html = row(data_with("A", "B"), 1, 1, pk=[4, 2])
        self.assertIn('<span class="res-win"><span class="win-mark">勝</span><a href="universities/a/', html)
        self.assertIn('<span class="res-lose"><a href="universities/b/', html)

    def test_draw_and_scheduled_are_plain(self):
        for html in (row(data_with("A", "B"), 2, 2), row(data_with("A", "B"), None, None, status="scheduled")):
            self.assertNotIn("res-win", html)
            self.assertNotIn("res-lose", html)


class NextMatches(unittest.TestCase):
    def test_only_scheduled_from_today_nearest_first(self):
        comp = store.Comp("soccer", "league", {"code": "x", "meta": {"season_year": 2026, "name": "L"}})
        ms = [(comp, {"status": s, "date": d, "time": None}) for s, d in
              [("scheduled", "2027-01-09"), ("scheduled", "2026-12-27"), ("played", "2027-01-01"),
               ("scheduled", None), ("scheduled", "2026-12-28"), ("scheduled", "2027-02-01"),
               ("scheduled", "2027-03-01")]]
        got = universities.next_matches({"matches": ms}, "2026-12-28")
        self.assertEqual([x["date"] for x in got], ["2026-12-28", "2027-01-09", "2027-02-01"])


if __name__ == "__main__":
    unittest.main()

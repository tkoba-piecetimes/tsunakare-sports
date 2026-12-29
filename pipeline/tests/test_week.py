# -*- coding: utf-8 -*-
"""今週の大学スポーツのテスト。"""
import json
import sys
import tempfile
import unittest
from datetime import date
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
import generate_site as gs  # noqa: E402
from config import SPORTS  # noqa: E402
from hub import store, week  # noqa: E402


def sample():
    data = store.Data(gs, {"soccer": {}})
    comp = store.Comp("soccer", "league", {"code": "x", "meta": {"season_year": SPORTS["soccer"]["season_year"], "name": "L"}})

    def m(i, day, status):
        done = status == "played"
        return {"id": i, "home": "A", "away": "B", "home_score": 1 if done else None, "away_score": 0 if done else None,
                "status": status, "date": day, "time": "11:00", "venue": "V"}
    comp.matches = [m("1", "2026-12-27", "played"), m("2", "2026-12-28", "played"), m("3", "2026-12-29", "scheduled"),
                    m("4", "2027-01-03", "scheduled"), m("5", "2027-01-04", "scheduled")]
    data.comps = [comp]
    return data


class Week(unittest.TestCase):
    def test_week_is_monday_to_sunday_across_years(self):
        for d in (date(2026, 12, 28), date(2026, 12, 31), date(2027, 1, 3)):
            self.assertEqual(week.week_of(d), (date(2026, 12, 28), date(2027, 1, 3)))

    def test_items_stay_in_week_and_past_schedule_is_hidden(self):
        ids = lambda t: [x["m"]["id"] for x in week.items_between(sample(), date(2026, 12, 28), date(2027, 1, 3), t)]
        self.assertEqual(ids(date(2026, 12, 28)), ["2", "3", "4"])
        self.assertEqual(ids(date(2026, 12, 30)), ["2", "4"])

    def test_event_without_source_is_not_listed(self):
        with tempfile.TemporaryDirectory() as d:
            base = {"name": "N", "summary": "S", "sport": "track", "start": "2027-01-02", "end": "2027-01-03"}
            Path(d, "a.json").write_text(json.dumps(base), encoding="utf-8")
            Path(d, "b.json").write_text(json.dumps(dict(base, sources=[{"label": "L", "url": "https://example.com/"}])), encoding="utf-8")
            self.assertEqual(len(week.load_events(d)), 1)

    def test_registered_events_are_all_valid(self):
        events = week.load_events()
        self.assertEqual(len(events), len(list(week.EVENTS.glob("*.json"))))
        self.assertTrue(all(e.get("checked") and e.get("venue") for e in events))
        self.assertIn("（予定）", week._when(next(e for e in events if e["slug"] == "izumo-ekiden-2027")))

    def test_coming_folds_events_beyond_limit(self):
        events = week.load_events()[:week.COMING_LIMIT + 1]
        self.assertNotIn("<details", week._coming(sample(), events[:-1]))
        html = week._coming(sample(), events)
        self.assertIn("（1件）", html)
        self.assertEqual(html.count("<li "), len(events))


if __name__ == "__main__":
    unittest.main()

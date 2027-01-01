# -*- coding: utf-8 -*-
import json
import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
from hub import individual as ind  # noqa: E402


class Individual(unittest.TestCase):
    def test_innings(self):
        self.assertEqual(ind.innings("24 2/3") * 3, 74)
        self.assertEqual(ind.innings("2/3") * 3, 2)

    def test_rank_ties(self):
        got = ind.rank([{"n": i, "v": v} for i, v in enumerate([9, 8, 8, 7, 6, 5])], lambda x: x["v"])
        self.assertEqual([r for r, *_ in got], [1, 2, 2, 4, 5])

    def test_rank_drops_crowded_last_place(self):
        got = ind.rank([{"v": v} for v in [3, 3, 2, 2, 2, 2, 2, 2]], lambda x: x["v"])
        self.assertEqual([r for r, *_ in got], [1, 1])

    def test_totals_must_match_results(self):
        ms = [{"home": "A", "away": "B", "home_score": 3, "away_score": 1, "status": "played"}]
        tot = lambda r, a: {"batting": {"試合": "1", "得点": r}, "pitching": {"失点": a}}
        self.assertEqual(ind.check_big6({"A": tot("3", "1"), "B": tot("1", "3")}, ms), [])
        self.assertEqual(len(ind.check_big6({"A": tot("4", "1"), "B": tot("1", "3")}, ms)), 1)

    def test_data_has_no_forbidden_source(self):
        """規約で無断利用を禁じている提供元の数字と、高校生の成績を入れない。"""
        for p in ind.DATA.glob("*.json"):
            text = p.read_text(encoding="utf-8")
            for w in ("omyutech", "jufa", "kcfa", "gekisaka", "高等学校", "高校"):
                self.assertNotIn(w, text)
            for c in json.loads(text)["categories"]:
                self.assertTrue(c["rows"])
                self.assertEqual(c["rows"][0]["rank"], 1)
    def test_awards_must_match_box_scores(self):
        cell = lambda *c: "<tr>" + "".join(f"<td>{x}</td>" for x in c) + "</tr>"
        box = lambda p: cell("甲大学", "60", "", "50", "乙大学") + cell("No.", "PLAYER") + cell("1", "山田 一", "●", p, "3", *["0"] * 8, "9", "1", "7", "0", "0", "40:00") + cell("No.", "PLAYER")
        totals = ind.box_totals([box("20"), box("15")])
        self.assertEqual(totals["山田 一", "甲大学"], {"PTS": 35, "3PM": 6, "REB": 18, "AST": 14})
        page = lambda pts: "".join(cell(t, "", "山田 一（甲大学）", "4年", v) for t, v in
                                   (("得点王", pts), ("3P王", "6本"), ("リバウンド王", "OF8 DF10 TOT18"), ("アシスト王", "14本")))
        self.assertEqual([a["value"] for a in ind.awards(page("35点"), totals)], ["35点", "6本", "18本", "14本"])
        with self.assertRaises(ValueError):
            ind.awards(page("36点"), totals)


if __name__ == "__main__":
    unittest.main()

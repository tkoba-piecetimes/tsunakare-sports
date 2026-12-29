import json
import sys
import tempfile
import unittest
from datetime import date
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
import generate_site as gs  # noqa: E402
from hub import journey, store, versus  # noqa: E402

A, B, C = "明治大学", "早稲田大学", "法政大学"
TODAY = date(2026, 6, 10)


def match(mid, home, hs, away, as_, day, **over):
    return {"id": mid, "home": home, "away": away, "home_score": hs, "away_score": as_, "date": day,
            "time": None, "venue": None, "status": "played" if hs is not None else "scheduled", **over}


def comp(code, sport, matches, gender="男子"):
    return store.Comp(sport, "league", {"code": code, "matches": matches, "meta": {
        "season_year": 2026, "name": code, "label": code, "gender": gender}})


class JourneyTest(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.addCleanup(setattr, gs, "SITE", gs.SITE)
        gs.SITE = Path(self.tmp.name)
        self.events = gs.SITE / "events"
        self.events.mkdir()
        self.league = comp("L1", "basketball", [
            match("1", A, 70, B, 60, "2026-05-01"),
            match("2", B, 81, A, 80, "2026-06-01"),
            match("3", A, 90, C, 50, "2026-06-02"),
            match("4", A, None, C, None, "2026-06-20"),
            match("5", B, None, C, None, "2026-06-05"),       # 過ぎた予定（結果待ち）
            match("6", A, 55, "対戦校未定", 54, "2026-06-03")])
        dup = comp("L2", "basketball", [match("9", B, 81, A, 80, "2026-06-01")])     # L1 の試合2と同じ
        women = comp("W1", "basketball", [match("1", A, 33, B, 32, "2026-05-02")], "女子")
        self.data = store.Data(gs, {"basketball": {}, "handball": {}})
        self.data.comps = [self.league, dup, women]
        for slug, name in (("meiji", A), ("waseda", B), ("hosei", C)):
            u = self.data.uni(name)
            u["slug"] = slug
            u["pages"] = {("basketball", "男子"): f"basketball/L1/teams/{slug}/index.html"}
            u["entries"] = [{"sport": "basketball", "gender": "男子", "comp": self.league, "rank": 2,
                             "inferred": False, "reference": False, "record": "2勝1敗", "label": "L1"}]
        for c in self.data.comps:
            for m in c.matches:
                for n in (m["home"], m["away"]):
                    if n in self.data.unis:
                        self.data.unis[n]["matches"].append((c, m))
        self.data.versus = {}

    def put(self, path, text):
        f = gs.SITE / path
        f.parent.mkdir(parents=True, exist_ok=True)
        f.write_text(text, encoding="utf-8")
        return f

    def run_inject(self):
        journey.inject(self.data, TODAY, self.events)

    def test_match_page(self):
        f = self.put("basketball/L1/matches/1/index.html", f"<main>{journey.MATCH_MARK}</main>")
        self.run_inject()
        h = f.read_text(encoding="utf-8")
        self.assertNotIn(journey.MATCH_MARK, h)
        pair = h.split("この2校のほかの対戦")[1].split("</section>")[0]
        self.assertEqual(pair.count("<li>"), 1)          # 自分自身・重複・女子の試合は出さない
        self.assertIn("80 - 81", pair)
        self.assertNotIn("33 - 32", h)
        self.assertIn('href="../../../../universities/meiji/index.html"', h)
        self.assertIn('href="../../../../basketball/L1/teams/waseda/index.html"', h)
        self.assertNotIn("versus/", h)

    def test_versus_link_and_undecided(self):
        self.data.versus = versus.pair_matches(self.data)
        f = self.put("basketball/L1/matches/1/index.html", journey.MATCH_MARK)
        g = self.put("basketball/L1/matches/6/index.html", journey.MATCH_MARK)
        self.run_inject()
        self.assertIn("versus/meiji-vs-waseda/index.html", f.read_text(encoding="utf-8"))
        h = g.read_text(encoding="utf-8")
        self.assertEqual(h.count('class="jr-card"'), 1)
        self.assertNotIn("この2校", h)

    def test_strip(self):
        f = self.put("basketball/L1/matches/1/index.html", journey.STRIP_MARK)
        self.run_inject()
        h = f.read_text(encoding="utf-8")
        self.assertEqual(h.count("<li>"), 6)
        self.assertEqual(h.count("aria-current"), 1)
        self.assertNotIn("matches/1/", h)                # 表示中の試合はリンクにしない
        order = [h.index(x) for x in ("5月1日", "6月1日", "6月2日", "6月20日")]
        self.assertEqual(order, sorted(order))
        self.assertIn("6月20日（土） 予定", h)

    def test_team_page_and_event(self):
        self.data.unis[B]["pages"][("handball", "女子")] = "handball/H1/teams/waseda/index.html"
        (self.events / "e.json").write_text(json.dumps({
            "slug": "e", "name": "見本大会", "sport": "basketball", "start": "2026-07-01", "summary": "見本",
            "sources": [{"label": "公式", "url": "https://example.com/"}]}, ensure_ascii=False), encoding="utf-8")
        marks = journey.REG_MARK + journey.NEXT_MARK + journey.TEAM_MARK
        a = self.put("basketball/L1/teams/meiji/index.html", marks)
        b = self.put("basketball/L1/teams/waseda/index.html", marks)
        self.run_inject()
        ha, hb = a.read_text(encoding="utf-8"), b.read_text(encoding="utf-8")
        self.assertIn("2026年6月20日", ha)
        self.assertNotIn("見本大会", ha)                  # 次の試合があるときは大会の案内を出さない
        self.assertIn("見本大会", hb)
        self.assertIn('href="../../../../handball/H1/teams/waseda/index.html"', hb)
        self.assertNotIn("<!--journey", ha + hb)
        self.assertIn('data-myteam="waseda"', hb)
        self.assertIn("直近の試合", hb)
        self.assertLess(hb.index("6月1日"), hb.index("5月1日"))
        self.assertNotIn("6月5日", hb)                    # 過ぎた予定は次の試合に出さない


if __name__ == "__main__":
    unittest.main()

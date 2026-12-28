import json
import sys
import tempfile
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
import generate_site as gs  # noqa: E402
from hub import store, teikisen, versus  # noqa: E402

A, B = "明治大学", "早稲田大学"


def match(mid, home, hs, away, as_, day="2026-05-01", **over):
    return {"id": mid, "home": home, "away": away, "home_score": hs, "away_score": as_, "date": day,
            "time": None, "status": "played", **over}


def comp(code, sport, matches, gender="男子"):
    return store.Comp(sport, "league", {"code": code, "matches": matches, "meta": {
        "season_year": 2026, "name": code, "gender": gender, "mania_url": "https://example.com/"}})


def make_data(comps):
    data = store.Data(gs, {k: {} for k in ("soccer", "basketball", "rugby", "handball")})
    data.comps = comps
    for slug, name in (("meiji", A), ("waseda", B)):
        data.uni(name)["slug"] = slug
    for c in comps:
        for m in c.matches:
            for n in (m["home"], m["away"]):
                if n in data.unis:
                    data.unis[n]["matches"].append((c, m))
    return data


def three_sports():
    return [comp("s1", "soccer", [match("1", A, 2, B, 1), match("2", B, 1, A, 1, "2026-06-01", pk=[4, 2])]),
            comp("s2", "soccer", [match("9", B, 1, A, 2)]),          # s1 の試合1と同じ試合
            comp("b1", "basketball", [match("1", B, 80, A, 70, None)]),
            comp("b2", "basketball", [match("1", B, 80, A, 70, None)]),   # 日付なし・別大会は別の試合
            comp("r1", "rugby", [match("1", A, 10, B, 10)])]


def item(**over):
    d = {"slug": "sample", "name": "見本定期戦", "kind": "multi", "universities": [A, B], "summary": "見本です。",
         "sources": [{"label": "公式", "url": "https://example.com/"}], "checked": "2026-12-28",
         "since": None, "organizer": None, "rule": None, "latest": None, "season": "6月", "sports": ["soccer"]}
    d.update(over)
    return d


class VersusTest(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.addCleanup(setattr, gs, "SITE", gs.SITE)
        gs.SITE = Path(self.tmp.name)

    def page(self, path):
        return (gs.SITE / path / "index.html").read_text(encoding="utf-8")

    def test_dedup_and_threshold(self):
        data = make_data(three_sports())
        data.teikisen = []
        versus.build(data)
        ms = data.versus[(A, B)]
        self.assertEqual(len(ms), 5)
        h = self.page("versus/meiji-vs-waseda")
        self.assertIn(f"{A} 0勝・{B} 2勝・引き分け0", h)      # バスケットボール
        self.assertIn(f"{A} 1勝・{B} 1勝・引き分け0", h)      # サッカー。2試合目は PK で早稲田
        self.assertIn("（PK 2-4）", h)                        # 見出しの順にそろえる
        self.assertNotIn("順位", h.split("<main")[1].split("</main>")[0])

    def test_two_sports_needs_teikisen(self):
        data = make_data(three_sports()[:3])
        data.teikisen = []
        self.assertEqual(versus.select_pairs(data), {})
        data.teikisen = [item()]
        self.assertEqual(list(versus.select_pairs(data)), [(A, B)])

    def test_teikisen_load_and_cards(self):
        folder = gs.SITE / "content"
        folder.mkdir()
        for name, d in (("ok", item()), ("bad", item(slug="bad", sources=[])), ("one", item(slug="one", universities=[A]))):
            (folder / f"{name}.json").write_text(json.dumps(d, ensure_ascii=False), encoding="utf-8")
        data = make_data(three_sports())
        data.teikisen = teikisen.load(folder)
        self.assertEqual([t["slug"] for t in data.teikisen], ["sample"])
        versus.build(data)
        teikisen.build(data)
        h = self.page("teikisen")
        self.assertIn('id="sample"', h)
        self.assertIn("versus/meiji-vs-waseda/index.html", h)
        self.assertNotIn("<dt>主催</dt>", h)
        self.assertIn("teikisen/index.html#sample", self.page("versus/meiji-vs-waseda"))

    def test_no_teikisen_no_page(self):
        data = make_data(three_sports())
        data.teikisen = teikisen.load(gs.SITE / "none")
        versus.build(data)
        teikisen.build(data)
        self.assertFalse((gs.SITE / "teikisen").exists())
        self.assertNotIn("teikisen/", self.page("versus"))

    def test_inject(self):
        data = make_data(three_sports())
        data.teikisen = []
        versus.build(data)
        page = gs.SITE / "universities" / "meiji" / "index.html"
        page.parent.mkdir(parents=True)
        page.write_text("<main></main>", encoding="utf-8")
        versus.inject(data)
        self.assertEqual(page.read_text(encoding="utf-8"), "<main></main>")
        page.write_text("<main><!--versus:meiji--></main>", encoding="utf-8")
        versus.inject(data)
        self.assertIn("versus/meiji-vs-waseda/index.html", page.read_text(encoding="utf-8"))
        self.assertEqual(versus.uni_links(data, "無い大学", "../../"), "")


if __name__ == "__main__":
    unittest.main()

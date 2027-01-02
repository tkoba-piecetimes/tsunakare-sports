import json
import re
import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
from highschool import build, fetch_soccer_baseball as sb, fetch_wikipedia, school_slugs  # noqa: E402

ALL = [build.Cup(json.loads(p.read_text(encoding="utf-8"))) for p in sorted(build.DATA.glob("*.json"))]
CUPS = [build.Cup(json.loads(p.read_text(encoding="utf-8"))) for p in sorted(build.DATA.glob("wintercup-2026-*.json"))]


class HighschoolTest(unittest.TestCase):
    def test_tournament_is_consistent(self):
        self.assertEqual(len(CUPS), 2)
        for c in CUPS:
            fetch_wikipedia.check(c.matches)
            self.assertEqual((len(c.matches), len(c.by_team)), (59, 60))
            results = [c.result(n) for n in c.by_team]
            self.assertEqual([results.count(x) for x in ("優勝", "準優勝", "ベスト4", "ベスト8")], [1, 1, 2, 4])
            self.assertGreaterEqual(max(c.checked.values()), len(c.matches))    # 全試合が報道と一致している

    def test_soccer_and_baseball(self):
        """勝ち抜き戦として筋が通り、全試合が報道と一致している。"""
        want = {"soccer": (47, 48, 6, 0), "baseball": (48, 49, 0, 3)}
        for c in ALL:
            if c.sport not in want:
                continue
            fetch_wikipedia.check(c.matches)
            self.assertEqual((len(c.matches), len(c.by_team), sum("pk" in m for m in c.matches), sum(m["ot"] for m in c.matches)), want[c.sport])
            self.assertEqual(max(c.checked.values()), len(c.matches))
            results = [c.result(n) for n in c.by_team]
            self.assertEqual([results.count(x) for x in ("優勝", "準優勝", "ベスト4", "ベスト8")], [1, 1, 2, 4])

    def test_pk_decides_winner(self):
        m = {"home": "尚志高等学校", "away": "神村学園高等部", "home_score": 1, "away_score": 1, "pk": [8, 9]}
        self.assertEqual(build.sides(m), ("神村学園高等部", "尚志高等学校", 1, 1))
        self.assertEqual(build.score(m), "1-1（PK 8-9）")

    def test_soccer_news_check_finds_errors(self):
        g = {"date": "2026-01-10", "round": "準決勝", "home": "尚志高等学校", "away": "神村学園高等部", "home_score": 1, "away_score": 1, "pk": [8, 9]}
        self.assertEqual(sb.compare([g], [("準決勝", "尚志", 1, "神村学園", 1, [8, 9])]), ({0}, []))
        for row in (("準決勝", "尚志", 1, "神村学園", 1, [9, 8]), ("準決勝", "尚志", 1, "神村学園", 2, None)):
            ok, ng = sb.compare([g], [row])
            self.assertEqual((ok, len(ng)), (set(), 1))

    def test_baseball_title_avoids_registered_name(self):
        """登録商標の大会名をページ名に使わない。"""
        for c in ALL:
            if c.sport == "baseball":
                for w in ("甲子園", "選手権", "夏の高校野球"):
                    self.assertNotIn(w, c.name)

    def test_no_official_source(self):
        """主催者の公式サイトから取らず、リンクもしない。"""
        for p in build.DATA.glob("*.json"):
            for host in ("japanbasketball", "jfa.jp", "jhbf.or.jp", "asahi.com"):
                self.assertNotIn(host, p.read_text(encoding="utf-8"))

    def test_no_personal_fields(self):
        for c in ALL:
            for m in c.matches:
                self.assertEqual(set(m) - {"pk", "innings"}, {"id", "date", "round", "home", "home_pref", "away", "away_pref",
                                          "home_score", "away_score", "ot"})

    def test_fact_matches_score(self):
        for c in ALL:
            for m in c.matches:
                win, lose, a, b = build.sides(m)
                kind, text = build.fact(c, m)
                self.assertIn(build.short(win), text)
                if kind == "接戦" and c.sport == "basketball":
                    self.assertTrue(text.startswith(f"{a - b}点差") and a - b <= 3)

    def test_slugs_match_readings(self):
        """スラッグは読み仮名と一致し、重ならない。大会に出た学校はすべて登録されている。"""
        import pykakasi
        kks = pykakasi.kakasi()

        def flat(text):
            text = re.sub(r"[^a-z]", "", text)
            return text.replace("daigaku", "").replace("ou", "o").replace("oo", "o").replace("uu", "u")
        for name, (yomi, slug) in school_slugs.SCHOOLS.items():
            self.assertRegex(yomi, r"^[ぁ-んー]+$")
            self.assertRegex(slug, r"^[a-z]+(-[a-z]+)*$")
            roma = "".join(x["hepburn"] for x in kks.convert(yomi.replace("ー", "")))
            self.assertEqual(flat(re.sub(r"-(aichi|okinawa|kumamoto)$", "", slug)), flat(roma).replace("wasedakeizoku", ""), name)
        slugs = [s for _, s in school_slugs.SCHOOLS.values()]
        self.assertEqual(len(slugs), len(set(slugs)))
        self.assertEqual({n for c in ALL for n in c.by_team}, set(school_slugs.SCHOOLS))
        with self.assertRaises(KeyError):
            school_slugs.slug_for("登録のない高等学校")

    def test_news_check_finds_errors(self):
        """報道とスコアが違えば食い違いとして出る。"""
        g = {"id": "r1-01", "date": "2026-12-23", "round": "1回戦", "home": "帝京長岡高等学校", "home_pref": "新潟県",
             "away": "出雲北陵高等学校", "away_pref": "島根県", "home_score": 72, "away_score": 47, "ot": False}
        row = ("2026-12-23", "帝京長岡", 72, "出雲北陵", 47, "新潟県", "島根県", False)
        self.assertEqual(fetch_wikipedia.compare_bbking([g], [row]), ({0}, []))
        ok, ng = fetch_wikipedia.compare_bbking([{**g, "away_score": 74}], [row])
        self.assertEqual((ok, len(ng)), (set(), 1))
        self.assertTrue(fetch_wikipedia.alike("福大大濠", "福岡大学附属大濠高等学校"))
        self.assertFalse(fetch_wikipedia.alike("福大若葉", "福岡大学附属大濠高等学校"))

    def test_contact_in_footer(self):
        """訂正・削除の連絡先が高校のページの下に入り、ほかのページには入らない。"""
        import generate_site as gs
        page = gs.page("highschool/", "t", "", footer_text=build.FOOTER, footer_contact=build.contact_html("highschool/"))
        self.assertIn("../contact/index.html?page=/highschool/", page.split("<footer", 1)[1])
        self.assertNotIn("?page=/highschool/", gs.page("", "t", ""))

    def test_short(self):
        for name, want in (("県立能代科学技術高等学校", "能代科学技術"), ("日本航空高等学校 石川", "日本航空石川"),
                           ("福岡大学附属大濠高等学校", "福岡大学附属大濠"), ("桐生市立商業高等学校", "桐生市立商業")):
            self.assertEqual(build.short(name), want)

    def test_home_links_follow_switch(self):
        """トップの高校への入口は、どれも SHOW_HIGHSCHOOL の切り替えに従う（残るとリンク切れで公開が止まる）。"""
        lines = (Path(__file__).resolve().parents[1] / "hub" / "home_design.py").read_text(encoding="utf-8").splitlines()
        hits = [i for i, l in enumerate(lines) if "highschool/index.html" in l]
        self.assertTrue(hits)
        for i in hits:
            self.assertIn("SHOW_HIGHSCHOOL", lines[i - 1] + lines[i])


if __name__ == "__main__":
    unittest.main()

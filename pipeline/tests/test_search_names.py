import json
import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
from search_names import MEET_SHORT, SHORT, league_name, meet_label  # noqa: E402

DATA = Path(__file__).resolve().parents[2] / "data"


class SearchNamesTest(unittest.TestCase):
    def test_league_names(self):
        for sport, name, want in [
            ("basketball", "関東男子 1部", "関東大学バスケ 男子1部"),
            ("basketball", "全国 インカレ女子", "インカレバスケ女子"),
            ("tabletennis", "関西女子 3部Aブロック", "関西大学卓球 女子3部Aブロック"),
            ("volleyball", "関東男子 春季1部", "関東大学バレー 男子 春季1部"),
            ("handball", "関東女子リーグ 2024年度春季 1部（一次リーグ）", "関東大学ハンドボール 女子1部（一次リーグ） 2024年度春季"),
            ("tennis", "王座", "大学テニス 王座"),
            ("rugby", "関西男子 Aリーグ", "関西男子 Aリーグ"),
        ]:
            self.assertEqual(league_name(sport, name), want)

    def test_meet_labels(self):
        for sport, label, want in [
            ("track", "関東インカレ2026", "関東インカレ 陸上 2026"),
            ("track", "全日本大学女子駅伝2026", "全日本大学女子駅伝2026"),
            ("golf", "関西男子秋季1部リーグ2024", "大学ゴルフ 関西男子秋季1部リーグ2024"),
            ("swimming", "関東学生選手権(25m)2026", "関東学生選手権(25m) 水泳 2026"),
            ("rowing", "全日本選手権2026", "全日本選手権2026"),
        ]:
            self.assertEqual(meet_label(sport, label), want)

    def test_every_competition_has_unique_name_with_sport(self):
        """いま載せている大会すべてで、競技名が入り、競技をまたいで名前が重ならない。"""
        seen = {}
        for sport, short in SHORT.items():
            for p in (DATA / sport / "leagues").glob("*/meta.json"):
                m = json.loads(p.read_text(encoding="utf-8"))
                n = league_name(sport, m["name"])
                self.assertIn(short, n)
                self.assertNotIn((n, m["season_year"]), seen, f"{p} と {seen.get((n, m['season_year']))}")
                seen[(n, m["season_year"])] = p
        for sport, short in {**MEET_SHORT, "golf": "ゴルフ"}.items():
            for p in (DATA / sport / "meets").glob("*/meta.json"):
                label = meet_label(sport, json.loads(p.read_text(encoding="utf-8"))["label"])
                self.assertTrue(short in label or "駅伝" in label, label)


if __name__ == "__main__":
    unittest.main()

# -*- coding: utf-8 -*-
import re
import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
import config  # noqa: E402
import generate_site as gs  # noqa: E402
from hub import contact  # noqa: E402


class Contact(unittest.TestCase):
    def test_types(self):
        """用件は2つ。非表示にしている部の紹介の掲載は選べない。"""
        html = contact.form_html()
        self.assertEqual(re.findall(r'name="type" value="(\w+)"', html), ["fix", "consult"])
        self.assertNotIn("紹介", html)

    def test_sends_to_own_api(self):
        """部活メディア7媒体の中継を使わない（同じ送信先が両方に残らないようにする）。"""
        html = contact.form_html()
        self.assertIn(f'data-api="{config.CONTACT_API}"', html)
        self.assertNotIn("mania", html + (gs.ASSETS / "contact.js").read_text(encoding="utf-8"))

    def test_every_field_has_label(self):
        html = contact.form_html()
        for i in re.findall(r'<(?:input|select|textarea)[^>]* id="([^"]+)"', html):
            self.assertIn(f'<label for="{i}"', html)

    def test_footer_entry(self):
        self.assertIn('href="../contact/index.html"', gs.page("find/", "t", "").split("<footer", 1)[1])

    def test_club_contact(self):
        """部の方への案内は、そのページを対象にした窓口へ進み、計測の名前が付く。"""
        html = gs.club_contact("rugby/kanto-taiko-a/teams/x/", "../../../../")
        self.assertIn('href="../../../../contact/index.html?page=/rugby/kanto-taiko-a/teams/x/"', html)
        self.assertIn('data-nav="club_contact"', html)


if __name__ == "__main__":
    unittest.main()

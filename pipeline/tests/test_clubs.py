import datetime
import json
import sys
import tempfile
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
import generate_clubs as gc  # noqa: E402

TODAY = datetime.date(2027, 1, 1)


def club(**over):
    data = {"consent": True, "consent_date": "2026-12-01", "consent_by_role": "主将",
            "university": "見本大学", "sport": "テニス", "gender": "女子", "as_of": "2026年12月"}
    data.update(over)
    return data


class FakeSite:
    SITE_NAME = "テスト"

    def __init__(self, root):
        self.SITE = Path(root)

    def page(self, path, title, body, **kw):
        return body

    def write_page(self, path, html):
        out = self.SITE / path / "index.html"
        out.parent.mkdir(parents=True, exist_ok=True)
        out.write_text(html, encoding="utf-8")


class ClubsTest(unittest.TestCase):
    def rejected(self, data):
        self.assertTrue(gc.validate(data, TODAY), data)

    def test_valid(self):
        self.assertEqual(gc.validate(club(), TODAY), [])
        self.assertEqual(gc.validate(club(consent_by_role="主将・主務"), TODAY), [])

    def test_consent_required(self):
        for value in (False, "true", 1, None):
            self.rejected(club(consent=value))
        data = club()
        del data["consent"]
        self.rejected(data)

    def test_date_required(self):
        for value in ("", None, "2026/12/01", "2026-13-01", "2027-02-01"):
            self.rejected(club(consent_date=value))
        data = club()
        del data["consent_date"]
        self.rejected(data)

    def test_personal_names_rejected(self):
        self.rejected(club(consent_by_role="主将 山田太郎"))
        self.rejected(club(consent_by_role="山田太郎"))
        self.rejected(club(representative_name="山田太郎"))
        self.rejected(club(**{"代表者名": "山田太郎"}))

    def test_contact_in_text_rejected(self):
        self.rejected(club(visit="someone@example.com へ"))
        self.rejected(club(visit="090-1234-5678 へ"))

    def test_only_web_urls(self):
        for url in ("javascript:alert(1)", "data:text/html,x", "ftp://example.com", "//example.com",
                    "https://", "https://user@example.com/", "https://exa mple.com/"):
            self.rejected(club(links=[url]))
        self.rejected(club(links="https://example.com/"))
        self.assertEqual(gc.validate(club(links=["http://example.com/", "https://example.com/a"]), TODAY), [])

    def test_html_escaped(self):
        data = club(university='<script>"&', message="<img src=x>", links=['https://example.com/?a="<b>'])
        html = gc.render_detail(dict(data, id="x")) + gc.render_index([dict(data, id="x")])
        self.assertNotIn("<script>", html)
        self.assertNotIn("<img", html)
        self.assertNotIn("<b>", html)
        self.assertIn("&lt;script&gt;&quot;&amp;", html)

    def test_build_skips_unconsented_and_removes_stale(self):
        with tempfile.TemporaryDirectory() as tmp:
            src, out = Path(tmp) / "src", Path(tmp) / "site"
            src.mkdir()
            for name, data in (("ok", club()), ("no-consent", club(consent=False)),
                               ("no-date", club(consent_date="")), ("named", club(captain="山田太郎"))):
                (src / f"{name}.json").write_text(json.dumps(data, ensure_ascii=False), encoding="utf-8")
            original, gc.CONTENT = gc.CONTENT, src
            try:
                stats = gc.build_all(FakeSite(out))
                made = sorted(p.name for p in (out / "clubs").iterdir() if p.is_dir())
                (src / "ok.json").unlink()
                gc.build_all(FakeSite(out))
                after = [p for p in (out / "clubs").iterdir() if p.is_dir()]
            finally:
                gc.CONTENT = original
        self.assertEqual(stats, {"clubs": 1, "rejected": 3})
        self.assertEqual(made, ["ok"])
        self.assertEqual(after, [])


if __name__ == "__main__":
    unittest.main()

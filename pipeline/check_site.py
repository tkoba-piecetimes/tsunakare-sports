# -*- coding: utf-8 -*-
"""生成物の簡易チェック: サイト内リンク切れ・禁止語。"""
import re
import sys
from pathlib import Path
from urllib.parse import urldefrag, urlparse

SITE = Path(__file__).resolve().parent.parent / "site"
BAD_WORDS = ["自動収集", "自動更新", "自動集計", "自動", "協賛", "TUNAKARE", "唯一", "だけ", "準備中"]


def main():
    broken, bad = [], []
    pages = list(SITE.rglob("*.html"))
    for f in pages:
        h = f.read_text(encoding="utf-8")
        text = re.sub(r"<script.*?</script>|<style.*?</style>", "", h, flags=re.S)
        for w in BAD_WORDS:
            if w in text:
                bad.append((str(f.relative_to(SITE)), w))
        for href in re.findall(r'(?:href|src)="([^"]+)"', h):
            u = urlparse(href)
            if u.scheme or href.startswith(("mailto:", "#")):
                continue
            t = (f.parent / urldefrag(u.path)[0]).resolve()
            if t.is_dir():
                t = t / "index.html"
            if not t.exists():
                broken.append((str(f.relative_to(SITE)), href))
    print(f"pages={len(pages)} broken_links={len(broken)} bad_words={len(bad)}")
    for b in broken[:20]:
        print("BROKEN", b)
    for b in bad[:20]:
        print("BAD", b)
    return 1 if broken or bad else 0


if __name__ == "__main__":
    sys.exit(main())

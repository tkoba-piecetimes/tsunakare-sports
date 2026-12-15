# -*- coding: utf-8 -*-
"""取得まわりの共通処理（礼儀正しい取得・同一ページの再取得防止・HTML部品）。"""
import html as htmlmod
import re
import sys
import time
import urllib.error
import urllib.request

# 一般的なブラウザ風。会社名・個人名・メールアドレスは入れない。
UA = ("Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 "
      "(KHTML, like Gecko) Chrome/124.0 Safari/537.36")
INTERVAL = 1.2  # リクエスト間隔(秒)。1秒以上


class Fetcher:
    """1回の実行の中で同じURLを二度取らない。リクエスト間は INTERVAL 秒あける。"""

    def __init__(self):
        self._cache: dict[str, str] = {}
        self._last = 0.0
        self.requests = 0

    def get(self, url: str, retries: int = 2, encoding: str = "utf-8") -> str:
        if url in self._cache:
            return self._cache[url]
        for attempt in range(retries):
            wait = INTERVAL - (time.time() - self._last)
            if wait > 0:
                time.sleep(wait)
            self._last = time.time()
            req = urllib.request.Request(url, headers={"User-Agent": UA})
            try:
                with urllib.request.urlopen(req, timeout=30) as res:
                    raw = res.read()
                self.requests += 1
                text = raw.decode(encoding, errors="replace")
                self._cache[url] = text
                return text
            except (urllib.error.URLError, TimeoutError, OSError) as e:
                if attempt == retries - 1:
                    raise
                print(f"[warn] fetch failed ({e}); retry", file=sys.stderr)
                time.sleep(10 * (attempt + 1))
        raise RuntimeError("unreachable")


def strip_tags(s: str) -> str:
    s = re.sub(r"<[^>]+>", "", s)
    return re.sub(r"\s+", " ", htmlmod.unescape(s)).strip()


def strip_comments(s: str) -> str:
    return re.sub(r"<!--.*?-->", "", s, flags=re.S)

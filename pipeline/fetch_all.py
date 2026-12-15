# -*- coding: utf-8 -*-
"""config.SPORTS に登録された競技の取得モジュールを順に実行する。"""
import importlib
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from config import SPORTS  # noqa: E402


def main():
    only = sys.argv[1:] or list(SPORTS)
    for sport in only:
        sys.path.insert(0, str(Path(__file__).resolve().parent / "sports" / sport))
        for mod in SPORTS[sport]["fetchers"]:
            print(f"=== {sport}/{mod} ===")
            importlib.import_module(mod).main()


if __name__ == "__main__":
    main()

# -*- coding: utf-8 -*-
"""config.SPORTS に登録された競技の取得モジュールを順に実行する。

1つの競技の取得で例外が出ても、ほかの競技の取得は続ける。失敗した競技は既存データのまま残し、
最後に失敗した名前をまとめて表示する（終了コードは常に0。連盟サイト1か所の変更で全体の更新を止めないため）。
"""
import importlib
import sys
import traceback
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from config import SPORTS  # noqa: E402


def main():
    only = sys.argv[1:] or list(SPORTS)
    failed = []
    for sport in only:
        sys.path.insert(0, str(Path(__file__).resolve().parent / "sports" / sport))
        for mod in SPORTS[sport]["fetchers"]:
            print(f"=== {sport}/{mod} ===")
            try:
                importlib.import_module(mod).main()
            except (Exception, SystemExit):  # noqa: BLE001  1つの取得の失敗で全体を止めない
                traceback.print_exc()
                failed.append(f"{sport}/{mod}")
    if failed:
        print("取得に失敗した競技（既存データのまま残しています）: " + ", ".join(failed))
    return 0


if __name__ == "__main__":
    sys.exit(main())

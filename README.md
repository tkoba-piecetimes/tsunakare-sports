# ツナカレ スポーツ（仮）— 大学スポーツ情報サイト（複数競技）

大学スポーツの試合結果・日程・順位表を、競技をまたいで1つのサイトにまとめる静的サイト。
現在の掲載競技は大学バスケットボール（関東男子・関東女子のリーグ戦、インカレ）。
雛形は `soccermania`（そちらは変更していない）。

## 構成

```
pipeline/
  config.py                  サイト名・URL・GA4ID・競技ごとの定義（名前・アクセント色・取得モジュール）
  common.py                  取得の共通処理（1.2秒間隔・同一URL再取得なし）
  team_slugs.py              大学名→URLスラッグ
  fetch_all.py               config.SPORTS の取得モジュールを順に実行
  generate_site.py           data/ → site/
  check_site.py              リンク切れ・禁止語の簡易チェック
  sports/basketball/
    _cms.py                  3連盟サイト共通のHTML解析・保存
    fetch_kanto_men.py       関東男子（kcbbf.jp）
    fetch_kanto_women.py     関東女子（kanjyo.com）
    fetch_intercollege.py    インカレ（jubf.jp）
data/<sport>/leagues/<code>/ meta.json matches.json standings.json teams.json
site/                        生成物
docs/sources.md              データ源・robots.txt確認・取得の作法
```

## 実行

```
python pipeline/fetch_all.py
python pipeline/generate_site.py
python pipeline/check_site.py
python -m http.server 8941 -d site
```

→ http://localhost:8941/

## 競技を足すには

1. `pipeline/config.py` の `SPORTS` に項目を追加（名前・アクセント色・fetchers・groups）
2. `pipeline/sports/<sport>/fetch_*.py` を作り、`data/<sport>/leagues/<code>/` に meta/matches/standings/teams を書く
3. `generate_site.py` は `SPORTS` を回すので、データがあればそのまま出力される

## 仮置き

- `SITE_BASE`（https://sports.tunakare.jp/）、`SITE_NAME`（ツナカレ スポーツ）は仮。`config.py` の1行で変更。
- `GA_MEASUREMENT_ID` は空（空ならGA4タグを出さない）。
- リモート・デプロイ・DNSは未設定。

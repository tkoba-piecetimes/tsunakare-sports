# ツナカレ スポーツ（仮）— 大学スポーツ情報サイト（複数競技）

大学スポーツの試合結果・日程・順位表を、競技をまたいで1つのサイトにまとめる静的サイト。
現在の掲載競技は大学バスケットボール（関東男子・関東女子のリーグ戦、インカレ。リーグ型）と、大学陸上競技（日本・関東・関西インカレの対校得点、全日本大学女子駅伝。大会型）。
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
  generate_meet.py           大会型の競技（陸上）のページ生成。generate_site.py から呼ばれる
  sports/basketball/
    _cms.py                  3連盟サイト共通のHTML解析・保存
    fetch_kanto_men.py       関東男子（kcbbf.jp）
    fetch_kanto_women.py     関東女子（kanjyo.com）
    fetch_intercollege.py    インカレ（jubf.jp）
  sports/track/
    _meet.py                 対校得点表の解析・保存
    names.py                 大学名の略称→正式名称
    fetch_nihon_ic.py        日本インカレ（iuau.jp）
    fetch_kanto_ic.py        関東インカレ（kgrr.org）
    fetch_kansai_ic.py       関西インカレ（gold.jaic.org）
    fetch_ekiden.py          全日本大学女子駅伝（iuau.jp・チーム行のみ）
data/<sport>/leagues/<code>/ meta.json matches.json standings.json teams.json      （リーグ型）
data/<sport>/meets/<code>/   meta.json tables.json teams.json                      （大会型）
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

1. `pipeline/config.py` の `SPORTS` に項目を追加（名前・アクセント色・fetchers・groups・form）。form は `league`（既定。順位表と試合）か `meet`（大会ごとの対校得点）。リーグ型の競技トップの説明文は、実際にあるグループ名から作る（`scope_text` と `sport_lead` で上書きできる）。順位表の列（分・得点・失点・勝ち点など）は standings.json の項目の有無で決まる
2. `pipeline/sports/<sport>/fetch_*.py` を作り、リーグ型は `data/<sport>/leagues/<code>/` に meta/matches/standings/teams、大会型は `data/<sport>/meets/<code>/` に meta/tables/teams を書く
3. `generate_site.py` は `SPORTS` を回し、form に応じてページを出し分ける（大会型は `generate_meet.py`）

## 陸上競技のURL

```
/track/                     競技トップ（最新年度の上位校・大会一覧）
/track/<meet-code>/         大会ページ（男子・女子・部別の対校得点表）  例: nihon-ic-2026, kanto-ic-2026, kansai-ic-2026, women-ekiden-2026
/track/teams/               掲載校一覧
/track/teams/<slug>/        大学ページ（大会別の順位と得点。末尾に就活相談の帯 utm_source=sports_track）
```

## 仮置き

- `SITE_BASE`（https://sports.tunakare.jp/）、`SITE_NAME`（ツナカレ スポーツ）は仮。`config.py` の1行で変更。
- `GA_MEASUREMENT_ID` は空（空ならGA4タグを出さない）。
- リモート・デプロイ・DNSは未設定。

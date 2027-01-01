# -*- coding: utf-8 -*-
"""大学スポーツのトップ。結果確認、大学検索、再訪の入口をまとめる。"""
from html import escape

from config import SHOW_CLUBS, SHOW_HIGHSCHOOL, SITE_NAME, today_jst
from . import pages, records, store


def build_root(data):
    upcoming = store.scheduled_items(data, today_jst().isoformat())[:4]
    latest = store.latest_across(data, n=4, per_sport=2)
    body = f"""
<div class="home-dashboard">
  <section class="home-intro" aria-labelledby="home-title">
    <div class="home-intro-copy">
      <p class="home-kicker">STUDENT SPORTS DATA</p>
      <h1 id="home-title"><span>大学・高校スポーツの</span><span>試合結果・日程・順位</span></h1>
      <p>応援する大学や高校の試合を、競技をまたいで探せます。大学は各連盟の公開情報、高校は大会の記事と報道をもとに掲載しています。</p>
    </div>
    <figure class="home-photo">
      <img src="assets/sports-rugby-hero.jpg" alt="全国大学ラグビー選手権の決勝で競り合う選手たち" width="1200" height="876" fetchpriority="high">
      <figcaption>全国大学ラグビー選手権 決勝（2022年）<br>
        <a href="https://commons.wikimedia.org/wiki/File:Teikyo_University_Rugby_Football_Club_220109a42.jpg">江戸村のとくぞう / Wikimedia Commons</a> ·
        <a href="https://creativecommons.org/licenses/by-sa/4.0/">CC BY-SA 4.0</a> · サイズ変更</figcaption>
    </figure>
    <form class="home-search" action="universities/index.html" method="get" role="search">
      <label for="home-q">大学名で探す</label>
      <div class="search-row"><input id="home-q" type="search" name="q" placeholder="例：早稲田" autocomplete="off">
      <button type="submit" class="cta">大学を検索</button></div>
      <a href="universities/index.html">大学の一覧を見る</a>
    </form>
    <div class="home-shortcuts" aria-label="すぐに探す">
      <a href="week/index.html">今週の試合</a><a href="#home-results">直近の結果</a><a href="#home-schedule">今後の予定</a>
      <a href="highschool/index.html">高校スポーツ</a>
      <a href="#home-sports">競技から探す</a><a href="my-team/index.html">マイチーム</a><a href="#home-next">ツナカレの案内</a>
    </div>
  </section>
  <div class="home-scoreboard">
    <section id="home-results" class="home-panel"><div class="home-section-head">
      <div><p class="home-kicker">RESULTS</p><h2>直近の試合結果</h2></div>
      <a href="results/index.html">すべて見る <span aria-hidden="true">→</span></a></div>
"""
    body += (pages.result_list(data, latest, "") if latest else
             '<p class="note">日付のある結果はまだありません。競技のページで確認できます。</p>')
    body += """
    </section>
    <section id="home-schedule" class="home-panel"><div class="home-section-head">
      <div><p class="home-kicker">SCHEDULE</p><h2>今後の予定</h2></div>
      <a href="week/index.html">今週の試合 <span aria-hidden="true">→</span></a></div>
"""
    body += (pages.result_list(data, upcoming, "") if upcoming else
             '<p class="note">現在、日付のある予定は掲載されていません。</p>')
    body += """
    </section>
  </div>
  <section class="home-photo-stories" aria-labelledby="photo-stories-title">
    <div class="home-section-head"><div><p class="home-kicker">PHOTO STORIES</p><h2 id="photo-stories-title">写真で見る大学スポーツ</h2></div></div>
    <div class="photo-story-grid is-single">
      <figure>
        <a class="photo-story-link" href="soccer/index.html"><img src="assets/sports-soccer.jpg" alt="" width="1200" height="663" loading="lazy">
          <span>大学サッカーの結果・順位を見る →</span></a>
        <figcaption>茨城県サッカー選手権 筑波大学対流通経済大学FC（2019年）<br>
          <a href="https://commons.wikimedia.org/wiki/File:Ibaraki_Prefecture_Football_Championship.jpg">Miyuki Meinaka / Wikimedia Commons</a> ·
          <a href="https://creativecommons.org/licenses/by-sa/4.0/">CC BY-SA 4.0</a> · サイズ変更</figcaption>
      </figure>
    </div>
  </section>
  <section id="home-sports"><div class="home-section-head">
    <div><p class="home-kicker">SPORTS</p><h2>競技から探す</h2></div>
    <a href="sports/index.html">競技一覧 <span aria-hidden="true">→</span></a></div>
"""
    body += pages.sport_cards(data, "")
    body += "</section>"
    purposes = [("find/index.html", "高校生の大学選び", "競技や地域から大学の運動部を探す。"),
                ("my-team/index.html", "マイチーム", "応援する大学を登録して結果をまとめて見る。")]
    if getattr(data, "versus", None):
        purposes.insert(0, ("versus/index.html", "大学対決", "2つの大学の対戦結果を競技ごとに見る。"))
    if getattr(data, "teikisen", None):
        purposes.insert(1, ("teikisen/index.html", "大学の定期戦", "大学どうしで続く対抗戦を知る。"))
    if SHOW_HIGHSCHOOL:
        purposes.insert(0, ("highschool/index.html", "高校スポーツ", "高校の全国大会の結果と勝ち上がりを見る。"))
    if SHOW_CLUBS:
        purposes.append(("clubs/index.html", "部の紹介", "大学の部の紹介ページを見る。"))
    body += ('<section><div class="home-section-head"><div><p class="home-kicker">EXPLORE</p>'
             '<h2>目的から探す</h2></div></div><div class="digest">' + "".join(
        f'<div class="digest-card"><h3><a href="{href}">{title} →</a></h3><p>{desc}</p></div>'
        for href, title, desc in purposes) + '</div></section>')
    picks = records.highlights(data, 3)
    if picks:
        cards = "".join(
            f'<div class="digest-card"><p class="cat-line">{data.gs.sport_tag(p["sport"])} '
            f'{p["year"]}年度</p><h3><a href="records/{p["sport"]}/index.html">{escape(p["title"])}</a></h3>'
            f'<p>{escape(p["text"])}</p></div>' for p in picks)
        body += ('<section><div class="home-section-head"><div><p class="home-kicker">RECORDS</p>'
                 '<h2>数字で見る名勝負</h2></div><a href="records/index.html">記録一覧 →</a></div>'
                 f'<div class="digest">{cards}</div><p class="note">当サイト掲載分の集計で、公式記録ではありません。</p></section>')
    articles = pages._latest_articles(3)
    if articles:
        body += ('<section><div class="home-section-head"><div><p class="home-kicker">GUIDES</p>'
                 '<h2>観戦に役立つ読みもの</h2></div><a href="articles/index.html">一覧を見る →</a></div>'
                 '<div class="digest">' + "".join(pages._article_card(a) for a in articles) + '</div></section>')
    body += """
  <section class="home-next" id="home-next"><div class="home-section-head"><div><p class="home-kicker">TSUNAKARE</p>
    <h2>部活の次の一歩を、ツナカレで</h2></div></div>
    <div class="home-cta-grid">
      <div><span class="pr-badge">PR</span><h3>学生向けの就活情報</h3>
        <p>体育会・学生団体の学生に向けた就活情報や相談はこちら。</p>
        <a class="cta" data-cta="shukatsu" data-position="home" href="https://shukatsu.tunakare.jp/?utm_source=sports_home&amp;utm_medium=referral">ツナカレ就活を見る →</a></div>
      <div><span class="pr-badge">PR</span><h3>部活と企業をつなぐツナカレ</h3>
        <p>部活動・学生団体と企業をつなぐプラットフォームです。</p>
        <a class="cta" data-cta="platform" data-position="home" href="https://tunakare.jp/?utm_source=sports_home&amp;utm_medium=referral">ツナカレを見る →</a></div>
    </div>
  </section>
</div>
""" + pages.script("", "hub.js")
    gs = data.gs
    gs.write_page("", gs.page("", f"{SITE_NAME} | 大学・高校スポーツの試合結果・日程・順位表", body,
                              desc="大学と高校のスポーツの試合結果・日程・順位表を、学校名や競技から探せます。"))

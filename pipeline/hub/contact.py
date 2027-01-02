# -*- coding: utf-8 -*-
"""お問い合わせの窓口(/contact/)。掲載内容の訂正・削除と、部の活動についての相談を受ける。

送り先は config.CONTACT_API。画面の動きは assets/contact.js。
?page=/highschool/... で開いたときは、訂正・削除に限った画面になる（API側でも同じ制限をしている）。
"""
from html import escape

from config import CONTACT_API, SPORTS

from . import pages

PATH = "contact/"
PRIVACY_URL = "https://piecetimes.jp/privacy/"
FALLBACK_URL = "https://piecetimes.jp/contact/"   # 送れなかったときに案内する、会社のフォーム
ROLES = ("部員・選手", "主将・主務・マネージャー", "監督・コーチ・スタッフ", "卒業生", "保護者",
         "大学・学校の職員", "連盟・大会の関係者", "その他")

STYLE = """
/* お問い合わせ */
.ct { max-width:640px; }
.ct fieldset { border:0; margin:0; padding:0; min-width:0; }
.ct-row { margin:1.2rem 0 0; }
.ct-row > label, .ct legend { display:block; padding:0; margin-bottom:.35rem; font-weight:700; font-size:.9rem; color:var(--navy); }
.ct-opt { margin-left:.5em; font-weight:400; font-size:.78rem; color:var(--sub); }
.ct input[type=text], .ct input[type=email], .ct select, .ct textarea { display:block; width:100%; min-height:46px; padding:.55rem .7rem;
  font:inherit; font-size:1rem; color:var(--ink); background:#fff; border:1px solid #8a99a8; border-radius:8px; }
.ct textarea { min-height:9rem; resize:vertical; }
.ct textarea:focus-visible { outline:3px solid #087ca8; outline-offset:3px; }
.ct-two { display:grid; grid-template-columns:repeat(2, minmax(0,1fr)); gap:0 1rem; }
.ct-type { display:flex; gap:.7rem; align-items:flex-start; padding:.75rem .9rem; margin-top:.5rem; background:#fff;
  border:1px solid #8a99a8; border-radius:8px; cursor:pointer; }
.ct-type:has(input:checked) { background:var(--accent-soft); border-color:var(--navy); }
.ct-type input { width:1.15rem; height:1.15rem; margin:.25rem 0 0; flex:none; accent-color:var(--navy); }
.ct-type b { display:block; font-size:.95rem; color:var(--navy); }
.ct-type small, .ct-help { display:block; color:var(--sub); font-size:.8rem; line-height:1.6; }
.ct-help { margin:.35rem 0 0; }
.ct-hp { position:absolute; left:-9999px; }
.ct-error { margin:1.2rem 0 0; padding:.7rem .9rem; background:#fff; border:1px solid var(--loss); border-radius:8px; color:var(--loss); font-size:.9rem; }
.ct-send { margin-top:1.2rem; }
.ct-send .cta { min-height:48px; padding:.6rem 2rem; background:var(--navy); color:#fff; font-size:1rem; }
.ct-send .cta:disabled { opacity:.6; cursor:default; }
.ct-done { max-width:640px; padding:1.4rem; background:var(--surface); border:1px solid var(--line); border-radius:12px; }
.ct-done:focus { outline:none; }
.ct-done h2 { margin-top:0; }
.ct [hidden], .ct-done[hidden], form.ct[hidden] { display:none; }
@media (max-width:600px) { .ct-two { grid-template-columns:minmax(0,1fr); } .ct-send .cta { width:100%; } }
"""


def form_html():
    sports = "".join(f'<option>{escape(v["name"])}</option>' for v in SPORTS.values())
    roles = "".join(f"<option>{r}</option>" for r in ROLES)
    return f"""<form class="ct" id="contact-form" data-api="{escape(CONTACT_API)}" novalidate>
<fieldset><legend>ご用件</legend>
<label class="ct-type"><input type="radio" name="type" value="fix" required><span><b>掲載内容の訂正・削除</b>
<small>スコアや大学名の誤り、お名前の削除など</small></span></label>
<label class="ct-type" id="ct-consult"><input type="radio" name="type" value="consult" required><span><b>部の活動についての相談</b>
<small>大学の部の運営や、企業・卒業生とのつながりなど</small></span></label>
</fieldset>
<div class="ct-two">
<div class="ct-row"><label for="ct-school">大学・学校・団体名</label><input type="text" id="ct-school" name="school" maxlength="100" autocomplete="organization" required></div>
<div class="ct-row"><label for="ct-sport">競技<span class="ct-opt">任意</span></label><select id="ct-sport" name="sport"><option value="">選択してください</option>{sports}<option>そのほかの競技</option></select></div>
<div class="ct-row"><label for="ct-name">お名前</label><input type="text" id="ct-name" name="name" maxlength="100" autocomplete="name" required></div>
<div class="ct-row"><label for="ct-role">お立場</label><select id="ct-role" name="role" required><option value="">選択してください</option>{roles}</select></div>
</div>
<div class="ct-row"><label for="ct-email">メールアドレス</label><input type="email" id="ct-email" name="email" maxlength="254" autocomplete="email" required></div>
<div class="ct-row"><label for="ct-page">対象のページ<span class="ct-opt">任意</span></label><input type="text" id="ct-page" name="page" maxlength="500" inputmode="url" aria-describedby="ct-page-help">
<p class="ct-help" id="ct-page-help">訂正・削除の場合は、ページのURLをご記入ください。</p></div>
<div class="ct-row"><label for="ct-message">内容</label><textarea id="ct-message" name="message" maxlength="4000" required></textarea></div>
<div class="ct-hp" aria-hidden="true"><label>空欄のままにしてください<input type="text" name="website" tabindex="-1" autocomplete="off"></label></div>
<p class="ct-help ct-row">いただいた情報は、ご連絡への返信と掲載内容の確認に使います。
<a href="{PRIVACY_URL}" rel="noopener" target="_blank">プライバシーポリシー</a></p>
<p class="ct-error" id="ct-error" role="alert" hidden></p>
<p class="ct-help" id="ct-fallback" hidden>続けて送れないときは、<a href="{FALLBACK_URL}" rel="noopener" target="_blank">運営会社のお問い合わせフォーム</a>からご連絡ください。</p>
<p class="ct-send"><button type="submit" class="cta" disabled>送信する</button></p>
</form>
<section class="ct-done" id="contact-done" tabindex="-1" hidden><h2>送信しました</h2>
<p>ご連絡ありがとうございます。内容を確認し、ご記入のメールアドレスにお返事します。</p>
<p class="jr-links"><a href="../index.html">トップに戻る</a></p></section>
<noscript><p class="note">送信にはJavaScriptを有効にしてください。</p></noscript>"""


def build(data):
    body = ("<h1>お問い合わせ</h1>"
            '<p class="lead">このサイトは各部の公式ページではありません。連盟などの公開情報をもとに編集部が作っています。'
            "掲載内容に誤りがあるときや、削除をご希望のときはお知らせください。</p>"
            + form_html() + pages.script("../", "contact.js"))
    pages.write(data, PATH, "お問い合わせ", body,
                "ツナカレスポーツのお問い合わせ。掲載内容の訂正・削除と、大学の部の活動についてのご相談を受け付けています。")

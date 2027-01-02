/* お問い合わせの窓口 */
(function () {
  'use strict';
  var form = document.getElementById('contact-form');
  if (!form) { return; }
  var box = document.getElementById('ct-error');
  var done = document.getElementById('contact-done');
  var fallback = document.getElementById('ct-fallback');
  var button = form.querySelector('button[type="submit"]');
  button.disabled = false;   /* JSが動くまでは押せないようにしておく */
  var consult = document.getElementById('ct-consult');
  var field = form.elements;
  var LABEL = { school: '大学・学校・団体名', name: 'お名前', role: 'お立場', email: 'メールアドレス', message: '内容' };

  /* このサイトのURLなら、パスを返す */
  function sitePath(value) {
    if (!value) { return ''; }
    value = value.replace(/^(https?:\/\/)?sports\.tunakare\.jp(?=\/|$)/i, 'https://sports.tunakare.jp');
    try {
      var url = new URL(value, location.origin);
      return url.origin === location.origin || url.hostname === 'sports.tunakare.jp' ? url.pathname : '';
    } catch (e) { return ''; }
  }

  /* 高校のページについての連絡は、訂正・削除に限る */
  function limit() {
    var school = /^\/highschool(\/|$)/.test(sitePath(field.page.value.trim()));
    consult.hidden = school;
    if (school) { form.querySelector('[value="fix"]').checked = true; }
  }

  /* どのページから来たかを入れておく。トップと、この窓口は入れない */
  var from = sitePath(new URLSearchParams(location.search).get('page')) || sitePath(document.referrer);
  if (from && from !== '/' && from !== '/index.html' && from.indexOf('/contact/') !== 0) {
    field.page.value = 'https://sports.tunakare.jp' + from.replace(/index\.html$/, '');
  }
  limit();
  field.page.addEventListener('input', limit);

  function fail(message, input) {
    box.textContent = message;
    box.hidden = false;
    form.querySelectorAll('[aria-invalid]').forEach(function (el) { el.removeAttribute('aria-invalid'); });
    if (input) { input.setAttribute('aria-invalid', 'true'); input.focus(); }
  }

  function check() {
    if (!field.type.value) { return ['ご用件をお選びください', form.querySelector('[name="type"]')]; }
    for (var key in LABEL) {
      if (!field[key].value.trim()) {
        return [LABEL[key] + (field[key].tagName === 'SELECT' ? 'をお選びください' : 'をご記入ください'), field[key]];
      }
    }
    if (!/^[^\s@]+@[^\s@]+\.[^\s@]+$/.test(field.email.value.trim())) { return ['メールアドレスの形をご確認ください', field.email]; }
    return null;
  }

  form.addEventListener('submit', function (event) {
    event.preventDefault();
    var bad = check();
    if (bad) { fail(bad[0], bad[1]); return; }
    box.hidden = true;
    fallback.hidden = true;
    button.disabled = true;
    button.textContent = '送信しています';
    var data = {};
    new FormData(form).forEach(function (value, key) { data[key] = value; });
    fetch(form.dataset.api, { method: 'POST', headers: { 'Content-Type': 'application/json' }, body: JSON.stringify(data) })
      .then(function (res) {
        return res.json().catch(function () { return {}; }).then(function (json) {
          if (res.ok && json.ok) { return; }
          throw { shown: res.status === 400 && json.error };
        });
      })
      .then(function () {
        form.hidden = true;
        done.hidden = false;
        done.focus();
        if (window.gtag) { window.gtag('event', 'contact_submit', { contact_type: data.type }); }
      })
      .catch(function (e) {
        fallback.hidden = !!(e && e.shown);
        fail(e && e.shown ? e.shown : '送信できませんでした。入力した内容は残っています。時間をおいて、もう一度お試しください。');
        button.disabled = false;
        button.textContent = '送信する';
      });
  });
})();

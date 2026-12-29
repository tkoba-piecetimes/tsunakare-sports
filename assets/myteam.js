/* マイチーム: 大学を最大5校、この端末に保存する */
(function () {
  'use strict';
  var KEY = 'tsunakare_sports_myteam';
  var MAX = 5;
  var SLUG = /^[a-z0-9-]+$/;

  function load() {
    try {
      var list = JSON.parse(window.localStorage.getItem(KEY) || '[]');
      if (!Array.isArray(list)) { return []; }
      return list.filter(function (s, i) {
        return typeof s === 'string' && SLUG.test(s) && list.indexOf(s) === i;
      }).slice(0, MAX);
    } catch (e) {
      return [];
    }
  }

  function save(list) {
    try {
      window.localStorage.setItem(KEY, JSON.stringify(list));
      return true;
    } catch (e) {
      return false;
    }
  }

  function available() {
    try {
      window.localStorage.setItem(KEY + '_check', '1');
      window.localStorage.removeItem(KEY + '_check');
      return true;
    } catch (e) {
      return false;
    }
  }

  var UNAVAILABLE = 'このブラウザでは保存が使えないため、マイチームを登録できません。';

  /* 大学ページの登録ボタン */
  document.querySelectorAll('[data-myteam]').forEach(function (button) {
    var slug = button.dataset.myteam;
    var status = button.parentNode.querySelector('[data-myteam-status]');
    function say(text) { if (status) { status.textContent = text; } }
    function paint() {
      var on = load().indexOf(slug) >= 0;
      var short = button.querySelector('[data-myteam-label]');
      if (short) { short.textContent = on ? '登録済み' : 'マイチーム登録'; }
      else { button.textContent = on ? 'マイチームから外す' : 'マイチームに登録する'; }
      button.setAttribute('aria-pressed', on ? 'true' : 'false');
    }
    button.hidden = false;
    if (!available()) { button.disabled = true; say(UNAVAILABLE); return; }
    button.addEventListener('click', function () {
      var list = load();
      var i = list.indexOf(slug);
      if (i >= 0) {
        list.splice(i, 1);
      } else if (list.length >= MAX) {
        say('登録できるのは' + MAX + '校までです。マイチームのページで外してください。');
        return;
      } else {
        list.push(slug);
      }
      if (!save(list)) { say(UNAVAILABLE); return; }
      paint();
      say(i >= 0 ? '外しました。' : '登録しました。');
      if (window.gtag) { window.gtag('event', i >= 0 ? 'myteam_remove' : 'myteam_add'); }
    });
    paint();
  });

  /* マイチームのページ */
  var root = document.getElementById('my-team');
  if (!root) { return; }
  var base = root.dataset.root;
  var message = document.getElementById('my-team-message');
  var search = document.getElementById('my-team-search');
  var candidates = document.getElementById('my-team-candidates');
  var container = document.getElementById('my-team-list');
  var names = {};
  var index = [];
  var turn = 0;
  root.hidden = false;

  function make(tag, text, cls) {
    var el = document.createElement(tag);
    if (text !== undefined) { el.textContent = text; }
    if (cls) { el.className = cls; }
    return el;
  }

  function link(text, href) {
    if (!href) { return make('span', text); }
    var a = make('a', text);
    if (/^https:\/\//.test(href)) { a.href = href; a.rel = 'noopener'; }
    else if (/^[a-z0-9]/.test(href) && href.indexOf(':') < 0) { a.href = base + href; }
    return a;
  }

  function table(head, rows) {
    var wrap = make('div', undefined, 'tbl');
    var t = make('table');
    var tr = make('tr');
    head.forEach(function (h) { tr.appendChild(make('th', h)); });
    t.appendChild(make('thead')).appendChild(tr);
    var body = t.appendChild(make('tbody'));
    rows.forEach(function (cells) {
      var r = make('tr');
      cells.forEach(function (c) {
        var td = make('td');
        if (typeof c === 'string') { td.textContent = c; } else { td.appendChild(c); }
        r.appendChild(td);
      });
      body.appendChild(r);
    });
    wrap.appendChild(t);
    return wrap;
  }

  function section(uni) {
    var s = make('section');
    var h = s.appendChild(make('h2'));
    h.appendChild(link(uni.name, 'universities/' + uni.slug + '/index.html'));
    if (uni.recent.length) {
      s.appendChild(make('h3', '直近の試合結果（' + uni.recentYear + '年度）'));
      s.appendChild(table(['日付', '競技', '結果', '大会'], uni.recent.map(function (r) {
        return [r.date, r.sport, link(r.text, r.href), r.comp];
      })));
    } else {
      s.appendChild(make('p', '試合日の記載がある直近の結果はありません。', 'note'));
    }
    s.appendChild(make('h3', '順位'));
    s.appendChild(table(['競技', '男女', '大会', '年度', '順位', '勝敗・得点・記録'], uni.rows.map(function (r) {
      return [r.sport, r.gender, link(r.comp, r.href), r.year + '年度', r.rank, r.record];
    })));
    var button = s.appendChild(make('p')).appendChild(make('button', '登録から外す', 'sub-button'));
    button.type = 'button';
    button.addEventListener('click', function () {
      var list = load().filter(function (x) { return x !== uni.slug; });
      if (save(list)) { render(); }
    });
    return s;
  }

  function render() {
    var mine = turn += 1;
    var list = load().filter(function (s) { return Object.prototype.hasOwnProperty.call(names, s); });
    container.textContent = '';
    message.textContent = list.length
      ? list.length + '校を登録しています（' + MAX + '校まで）。'
      : 'まだ登録がありません。大学名で探して追加してください。';
    var holders = list.map(function () { return container.appendChild(make('div')); });
    list.forEach(function (slug, i) {
      fetch(base + 'data/universities/' + slug + '.json').then(function (r) {
        if (!r.ok) { throw new Error(r.status); }
        return r.json();
      }).then(function (uni) {
        if (mine === turn) { holders[i].appendChild(section(uni)); }
      }).catch(function () {
        if (mine === turn) { holders[i].appendChild(make('p', names[slug] + 'の結果を読み込めませんでした。')); }
      });
    });
    suggest();
  }

  function suggest() {
    var q = search.value.trim();
    candidates.textContent = '';
    if (!q) { return; }
    var saved = load();
    var found = index.filter(function (u) { return u.name.indexOf(q) >= 0; }).slice(0, 10);
    if (!found.length) { candidates.appendChild(make('li', '該当する大学がありません。')); return; }
    found.forEach(function (u) {
      var li = candidates.appendChild(make('li'));
      var on = saved.indexOf(u.slug) >= 0;
      var button = li.appendChild(make('button', u.name + (on ? '（登録済み）' : 'を追加'), 'sub-button'));
      button.type = 'button';
      button.disabled = on;
      button.addEventListener('click', function () {
        var list = load().filter(function (s) { return Object.prototype.hasOwnProperty.call(names, s); });
        if (list.length >= MAX) { message.textContent = '登録できるのは' + MAX + '校までです。'; return; }
        list.push(u.slug);
        if (!save(list)) { message.textContent = UNAVAILABLE; return; }
        search.value = '';
        render();
      });
    });
  }

  if (!available()) {
    message.textContent = UNAVAILABLE;
    search.disabled = true;
    return;
  }
  fetch(base + 'data/universities.json').then(function (r) {
    if (!r.ok) { throw new Error(r.status); }
    return r.json();
  }).then(function (list) {
    index = list.filter(function (u) { return SLUG.test(u.slug); });
    index.forEach(function (u) { names[u.slug] = u.name; });
    search.addEventListener('input', suggest);
    render();
  }).catch(function () {
    message.textContent = '大学の一覧を読み込めませんでした。時間をおいて再度お試しください。';
  });
})();

/* 一覧の絞り込みと、JavaScript が使えるときの入力欄の表示 */
(function () {
  'use strict';
  document.querySelectorAll('[data-js]').forEach(function (el) { el.hidden = false; });

  function norm(s) { return (s || '').trim().toLowerCase(); }

  function setup(box, items, render) {
    var selects = box.querySelectorAll('select[data-key]');
    var text = box.querySelector('input[data-text]');
    var count = box.querySelector('[data-count]');
    function apply() {
      var shown = 0;
      var q = text ? norm(text.value) : '';
      items.forEach(function (item) {
        var ok = true;
        selects.forEach(function (sel) {
          var v = sel.value;
          if (v && (item.data[sel.dataset.key] || '').split(' ').indexOf(v) < 0) { ok = false; }
        });
        if (q && norm(item.data.name).indexOf(q) < 0) { ok = false; }
        item.match = ok;
        if (ok) { shown += 1; }
      });
      render(items);
      if (count) { count.textContent = shown + '件を表示できます'; }
    }
    selects.forEach(function (sel) { sel.addEventListener('change', apply); });
    if (text) {
      var q = new URLSearchParams(window.location.search).get('q');
      if (q) { text.value = q; }
      text.addEventListener('input', apply);
    }
    box.hidden = false;
    apply();
  }

  function hideUnmatched(items) {
    items.forEach(function (item) { item.el.hidden = !item.match; });
    /* 日付の見出しは、その日に表示する試合があるときに出す */
    document.querySelectorAll('[data-day]').forEach(function (head) {
      var row = head.nextElementSibling;
      while (row && row.hidden && !row.hasAttribute('data-day')) { row = row.nextElementSibling; }
      head.hidden = !row || row.hasAttribute('data-day');
      var link = document.querySelector('#days a[href="#' + head.id + '"]');
      if (link) { link.parentNode.hidden = head.hidden; }
    });
  }

  /* 大学選びの表を JSON から作る場合。1行: [slug, 競技, 地域, 男女, 部, 表示する7項目] */
  function fromJson(box, table) {
    var limit = 200;
    var more = document.querySelector('[data-more="' + table.id + '"]');
    var body = table.tBodies[0];
    var current = [];
    function draw() {
      var frag = document.createDocumentFragment();
      var matched = current.filter(function (i) { return i.match; });
      matched.slice(0, limit).forEach(function (item) {
        var tr = document.createElement('tr');
        item.row.slice(5).forEach(function (value, n) {
          var td = document.createElement('td');
          if (n === 0 && /^[a-z0-9-]+$/.test(item.row[0])) {
            var a = document.createElement('a');
            a.href = '../universities/' + item.row[0] + '/index.html';
            a.textContent = value;
            td.appendChild(a);
          } else {
            td.textContent = value;
          }
          tr.appendChild(td);
        });
        frag.appendChild(tr);
      });
      body.textContent = '';
      body.appendChild(frag);
      if (more) { more.hidden = matched.length <= limit; }
    }
    if (more) { more.addEventListener('click', function () { limit += 200; draw(); }); }
    fetch(table.dataset.src).then(function (r) {
      if (!r.ok) { throw new Error(r.status); }
      return r.json();
    }).then(function (rows) {
      var items = rows.map(function (row) {
        return { row: row, data: { sport: row[1], region: row[2], gender: row[3], div: row[4] } };
      });
      setup(box, items, function (list) { current = list; limit = 200; draw(); });
    }).catch(function () {
      var p = document.createElement('p');
      p.textContent = '一覧を読み込めませんでした。時間をおいて再度お試しください。';
      table.parentNode.appendChild(p);
    });
  }

  document.querySelectorAll('[data-filter]').forEach(function (box) {
    var target = document.getElementById(box.dataset.filter);
    if (!target) { return; }
    if (target.dataset.src) { fromJson(box, target); return; }
    var els = target.tagName === 'TABLE' ? target.tBodies[0].rows : target.querySelectorAll(':scope > :not([data-day])');
    var items = Array.prototype.map.call(els, function (el) {
      var d = el.dataset;
      return { el: el, data: { sport: d.sport, sports: d.sports, region: d.region, gender: d.gender, div: d.div, name: d.name } };
    });
    setup(box, items, hideUnmatched);
  });

  // 記録の内訳を開いた操作と、競技別の記録への遷移を集計する。
  var revealed = new WeakSet();
  document.addEventListener('toggle', function (event) {
    var el = event.target;
    if (!el.matches || !el.matches('details.curiosity-answer') || !el.open || revealed.has(el)) { return; }
    revealed.add(el);
    if (window.gtag) {
      window.gtag('event', 'curiosity_reveal', {sport: el.dataset.sport, position: el.dataset.position});
    }
  }, true);
  document.addEventListener('click', function (event) {
    var link = event.target.closest && event.target.closest('[data-curiosity-link]');
    if (link && window.gtag) {
      window.gtag('event', 'curiosity_detail', {sport: link.dataset.sport, position: link.dataset.position});
    }
  });
})();

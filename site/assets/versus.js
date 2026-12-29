/* 大学対決の入口: 1校目を選ぶと、対戦ページのある相手に2校目の候補を絞る */
(function () {
  'use strict';
  var box = document.getElementById('vs-picker');
  if (!box || !window.fetch) { return; }
  var first = box.querySelector('[data-vs="a"]');
  var second = box.querySelector('[data-vs="b"]');
  var go = box.querySelector('[data-vs="go"]');

  fetch(box.getAttribute('data-src')).then(function (res) {
    if (!res.ok) { throw new Error('versus'); }
    return res.json();
  }).then(function (data) {
    var partners = {};
    data.p.forEach(function (p) {
      (partners[p[0]] = partners[p[0]] || []).push(p[1]);
      (partners[p[1]] = partners[p[1]] || []).push(p[0]);
    });
    function fill(select, slugs) {
      while (select.options.length > 1) { select.remove(1); }
      slugs.slice().sort().forEach(function (slug) {
        select.add(new Option(data.u[slug], slug));
      });
    }
    fill(first, Object.keys(partners));
    first.addEventListener('change', function () {
      fill(second, partners[first.value] || []);
      second.value = '';
      second.disabled = !first.value;
      go.disabled = true;
    });
    second.addEventListener('change', function () { go.disabled = !second.value; });
    go.addEventListener('click', function () {
      if (!first.value || !second.value) { return; }
      var pair = [first.value, second.value].sort();
      window.location.href = pair[0] + '-vs-' + pair[1] + '/index.html';
    });
    box.hidden = false;
  }).catch(function () { box.hidden = true; });
})();

/* 入口の計測と、横に並ぶ一覧の初期位置 */
(function () {
  'use strict';
  /* 現在地が見える位置まで横に送る */
  document.querySelectorAll('.pill-row, .match-strip').forEach(function (row) {
    var now = row.querySelector('[aria-current]');
    if (now) {
      row.scrollLeft += now.getBoundingClientRect().left - row.getBoundingClientRect().left
        - (row.clientWidth - now.offsetWidth) / 2;
    }
  });

  /* 置き場所ごとの表示と押された回数。例: nav_match_strip_view / nav_match_strip_click */
  function send(place, what) {
    if (window.gtag) { window.gtag('event', 'nav_' + place + '_' + what); }
  }
  document.addEventListener('click', function (event) {
    var hit = event.target.closest && event.target.closest('a, button');
    var box = hit && hit.closest('[data-nav]');
    if (box) { send(box.dataset.nav, 'click'); }
  });
  if (!('IntersectionObserver' in window)) { return; }
  var seen = {};
  var io = new IntersectionObserver(function (entries) {
    entries.forEach(function (en) {
      if (!en.isIntersecting) { return; }
      io.unobserve(en.target);
      var place = en.target.dataset.nav;
      if (!seen[place]) { seen[place] = true; send(place, 'view'); }
    });
  }, { threshold: 0.3 });
  document.querySelectorAll('[data-nav]').forEach(function (el) { io.observe(el); });
})();

/* Палитра поиска в стиле Т-Инвестиций: название, тикер, цена, %, тип, ★ избранное. */
(function () {
  var box = document.getElementById('palette');
  var q = document.getElementById('pq');
  var res = document.getElementById('pr');
  var filt = document.getElementById('pf');
  if (!box || !q) return;

  var TABS = [['all', 'Все'], ['stock', 'Акции'], ['currency', 'Валюта'],
              ['futures', 'Фьючерсы'], ['index', 'Индексы'], ['crypto', 'Крипта'],
              ['fav', '★ Избранное']];
  var FAV_KEY = 'tp_fav', REC_KEY = 'tp_recent';
  var fav = JSON.parse(localStorage.getItem(FAV_KEY) || '[]');
  var recent = JSON.parse(localStorage.getItem(REC_KEY) || '[]');
  var market = 'all', items = [], all = [], sel = 0, timer = null;

  function label(m) {
    return {stock: 'акция', currency: 'валюта', futures: 'фьючерс',
            index: 'индекс', crypto: 'крипта'}[m] || m;
  }
  function save() {
    localStorage.setItem(FAV_KEY, JSON.stringify(fav));
    localStorage.setItem(REC_KEY, JSON.stringify(recent.slice(0, 12)));
  }
  function open() { box.style.display = 'flex'; q.value = ''; q.focus(); load(''); }
  function close() { box.style.display = 'none'; }

  function load(text) {
    clearTimeout(timer);
    timer = setTimeout(function () {
      var url = text ? ('/api/search?q=' + encodeURIComponent(text)) : '/api/instruments';
      fetch(url).then(function (r) { return r.json(); }).then(function (rows) {
        if (text) { items = rows || []; }
        else { all = (rows || []).slice(); items = all.slice(); }
        draw();
      }).catch(function () { items = []; draw(); });
    }, text ? 160 : 0);
  }

  function uniq(list) {
    var seen = {}, out = [];
    list.forEach(function (it) {
      if (!seen[it.symbol]) { seen[it.symbol] = 1; out.push(it); }
    });
    return out;
  }

  function rows() {
    var src = q.value.trim() ? items : all;
    if (!q.value.trim() && recent.length && market !== 'fav') {
      var rec = uniq(recent.map(function (s) {
        return src.filter(function (x) { return x.symbol === s; })[0];
      }).filter(Boolean));
      if (rec.length) return rec.slice(0, 20);
    }
    if (market === 'fav') {
      return uniq(src.filter(function (it) { return fav.indexOf(it.symbol) >= 0; }));
    }
    if (market !== 'all') {
      src = src.filter(function (it) { return it.market === market; });
    }
    return src.slice(0, 25);
  }

  function draw() {
    var list = rows();
    if (!list.length) {
      res.innerHTML = '<div style="padding:10px;color:oklch(62% .01 250)">' +
        (q.value ? 'ничего не найдено' : 'начните вводить тикер или название') + '</div>';
      return;
    }
    res.innerHTML = list.map(function (it, i) {
      var star = fav.indexOf(it.symbol) >= 0 ? '★' : '☆';
      var price = it.price != null
        ? '<span style="margin-left:auto;text-align:right"><span style="font-size:10px;color:oklch(60% .01 250)">1 шт: </span><b>' + (+it.price).toFixed(2) + ' ₽' +
          '</b> <span style="color:' + ((it.change || 0) >= 0
            ? 'oklch(75% .13 150)' : 'oklch(70% .15 25)') + '">' +
          (it.change >= 0 ? '+' : '') + (it.change || 0).toFixed(2) + '%</span></span>'
        : '';
      return '<div data-i="' + i + '" class="prow" style="display:flex;gap:10px;align-items:center;' +
        'padding:8px 10px;border-radius:8px;cursor:pointer;' +
        (i === sel ? 'background:oklch(28% .01 250)' : '') + '">' +
        '<span style="width:18px;color:oklch(70% .12 60)" data-star="' + it.symbol + '">' + star + '</span>' +
        '<span><b>' + it.symbol + '</b><br><span style="font-size:11.5px;color:oklch(65% .01 250)">' +
        (it.name || '') + '</span></span>' + price +
        '<span class="pill" style="font-size:10px;margin-left:10px">' + label(it.market) + '</span></div>';
    }).join('');
    res.querySelectorAll('.prow').forEach(function (el) {
      el.onclick = function (e) {
        if (e.target.dataset.star) { toggleFav(e.target.dataset.star); return; }
        go(list[+el.dataset.i]);
      };
    });
  }

  function toggleFav(symbol) {
    var i = fav.indexOf(symbol);
    if (i >= 0) fav.splice(i, 1); else fav.push(symbol);
    save(); draw();
  }

  function go(it) {
    if (!it) return;
    recent = [it.symbol].concat(recent.filter(function (s) { return s !== it.symbol; }));
    save();
    location = '/chart?t=' + encodeURIComponent(it.symbol) + '&tf=1';
  }

  filt.innerHTML = TABS.map(function (t, i) {
    return '<button data-m="' + t[0] + '" class="pill' + (i ? '' : ' ok') + '">' + t[1] + '</button>';
  }).join('');
  filt.querySelectorAll('button').forEach(function (b) {
    b.onclick = function () {
      market = b.dataset.m;
      filt.querySelectorAll('button').forEach(function (x) { x.classList.remove('ok'); });
      b.classList.add('ok'); draw();
    };
  });

  q.oninput = function () { load(q.value.trim()); };
  q.onkeydown = function (e) {
    var list = rows();
    if (e.key === 'ArrowDown') { e.preventDefault(); sel = Math.min(sel + 1, list.length - 1); draw(); }
    else if (e.key === 'ArrowUp') { e.preventDefault(); sel = Math.max(sel - 1, 0); draw(); }
    else if (e.key === 'Enter') { e.preventDefault(); go(list[sel]); }
    else if (e.key === 'Escape') { close(); }
  };
  document.addEventListener('keydown', function (e) {
    if (e.ctrlKey && e.key.toLowerCase() === 'k') { e.preventDefault(); open(); }
    else if (e.key === 'Escape' && box.style.display === 'flex') { close(); }
  });
  box.onclick = function (e) { if (e.target === box) close(); };
  window.openPalette = open;

  if (location.hash === '#search') {
    fetch('/api/instruments').then(function (r) { return r.json(); }).then(function (rows) {
      all = rows || []; open();
    });
  }
})();

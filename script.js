/* Brisbanised · client script.
   Progressive enhancement over generated HTML: curtain, reveal, theme, menu, site search, filters,
   sortable tables, bucket list, maps, events, contents index, live widgets (time, weather, idea of the day). */
(function () {
  'use strict';
  var D = document, lang = (D.documentElement.lang || 'en').slice(0, 2), B = window.BNE || {items: [], events: [], ui: {}, search: {}};
  var $ = function (s, r) { return (r || D).querySelector(s); }, $$ = function (s, r) { return Array.prototype.slice.call((r || D).querySelectorAll(s)); };
  var T = function (o) { return o ? (typeof o === 'string' ? o : (o[lang] || o.en || '')) : ''; };
  var L = function (k) { return T(((B.ui || {}).labels || {})[k]); };
  var rel = D.body.getAttribute('data-rel') || '';
  /* dates are 'YYYY-MM-DD' strings in Brisbane time (UTC+10 all year: Queensland has no daylight saving) */
  var LOC = lang === 'pt' ? 'pt-BR' : 'en-AU';
  var bneToday = function () { return new Intl.DateTimeFormat('en-CA', {timeZone: 'Australia/Brisbane', year: 'numeric', month: '2-digit', day: '2-digit'}).format(new Date()); };
  var addDays = function (iso, n) { var d = new Date(iso + 'T00:00:00Z'); d.setUTCDate(d.getUTCDate() + n); return d.toISOString().slice(0, 10); };
  var fmtDate = function (iso, o) { return new Date(iso + 'T00:00:00Z').toLocaleDateString(LOC, o); };
  var store = {
    get: function (k) { try { return localStorage.getItem(k); } catch (e) { return null; } },
    set: function (k, v) { try { localStorage.setItem(k, v); } catch (e) {} }
  };
  var norm = function (s) { return String(s || '').toLowerCase().normalize('NFD').replace(/[̀-ͯ]/g, ''); };
  var esc = function (s) { return String(s == null ? '' : s).replace(/[&<>"]/g, function (c) { return {'&': '&amp;', '<': '&lt;', '>': '&gt;', '"': '&quot;'}[c]; }); };
  var press = function (el, on) { el.classList.toggle('on', on); el.setAttribute('aria-pressed', on ? 'true' : 'false'); };
  var download = function (url, name) { var a = D.createElement('a'); a.href = url; a.download = name; D.body.appendChild(a); a.click(); a.remove(); };
  var reduce = window.matchMedia('(prefers-reduced-motion: reduce)').matches;
  var COLORS = {places: '#2A5AEA', parks: '#8FFF9D', beaches: '#74C2FC', lookouts: '#7c5ce6', museums: '#FF8841', art: '#c2410c', entertainment: '#1b2e6a', dining: '#e05a1f', shopping: '#FFD85B', sport: '#0a8f6a', skate: '#0e7490', dogs: '#d6336c'};

  /* entrance: the river curtain plays once per visit */
  var curtain = $('.curtain');
  if (curtain) setTimeout(function () { curtain.hidden = true; }, D.documentElement.classList.contains('seen') || reduce ? 0 : 1700);

  /* reveal on scroll (decoration only: content shows anyway after 3 s) */
  $$('.card, .tl, .art-sec, .site-group, .month, .pillar, .num, .tile, .dyk, .type-tile, .wg, .pi, .live-tile').forEach(function (el) { if (!el.closest('table')) el.classList.add('rv'); });
  var rvs = $$('.rv');
  var showAll = function () { rvs.forEach(function (e) { e.classList.add('in'); }); };
  if (reduce) showAll();
  else {
    D.documentElement.classList.add('js');
    var pending = rvs.slice();
    var check = function () { var h = window.innerHeight * 0.94; pending = pending.filter(function (e) { if (e.getBoundingClientRect().top < h) { e.classList.add('in'); return false; } return true; }); };
    requestAnimationFrame(function () { requestAnimationFrame(check); });
    var tick = false;
    var onScroll = function () { if (!tick) { tick = true; requestAnimationFrame(function () { tick = false; check(); }); } };
    window.addEventListener('scroll', onScroll, {passive: true});
    window.addEventListener('resize', check);
    setTimeout(function () {  /* everything shows now: stop measuring on every scroll */
      showAll(); pending = [];
      window.removeEventListener('scroll', onScroll); window.removeEventListener('resize', check);
    }, 3000);
  }

  /* theme */
  var tb = $('#themeBtn');
  if (tb) tb.addEventListener('click', function () {
    var cur = D.documentElement.getAttribute('data-theme');
    var dark = cur === 'dark';
    var next = dark ? 'light' : 'dark';
    D.documentElement.setAttribute('data-theme', next); store.set('bne-theme', next);
  });

  /* menu: dropdowns on desktop, one panel on phones */
  var mb = $('#menuBtn'), nav = $('#nav'), groups = $$('[data-group]');
  var desktop = window.matchMedia('(min-width: 1101px)');
  var closeGroups = function (except) { groups.forEach(function (g) { if (g !== except) { g.classList.remove('open'); $('.ngt', g).setAttribute('aria-expanded', 'false'); } }); };
  groups.forEach(function (g) {
    var btn = $('.ngt', g), timer;
    btn.addEventListener('click', function (e) { e.stopPropagation(); var o = !g.classList.contains('open'); closeGroups(g); g.classList.toggle('open', o); btn.setAttribute('aria-expanded', o); });
    g.addEventListener('mouseenter', function () { if (!desktop.matches) return; clearTimeout(timer); closeGroups(g); g.classList.add('open'); btn.setAttribute('aria-expanded', 'true'); });
    g.addEventListener('mouseleave', function () { if (!desktop.matches) return; timer = setTimeout(function () { g.classList.remove('open'); btn.setAttribute('aria-expanded', 'false'); }, 160); });
  });
  if (mb && nav) mb.addEventListener('click', function (e) { e.stopPropagation(); var o = nav.classList.toggle('open'); mb.setAttribute('aria-expanded', o); });
  D.addEventListener('click', function (e) {
    if (!e.target.closest('[data-group]')) closeGroups();
    if (nav && mb && !nav.contains(e.target) && !mb.contains(e.target)) { nav.classList.remove('open'); mb.setAttribute('aria-expanded', 'false'); }
    if (!e.target.closest('[data-ss]')) closeSearch(false);
  });
  D.addEventListener('keydown', function (e) { if (e.key === 'Escape') { closeGroups(); if (nav) nav.classList.remove('open'); closeSearch(true); } });
  $$('a.lang[data-lang]').forEach(function (a) { a.addEventListener('click', function () { store.set('bne-lang', a.getAttribute('data-lang')); }); });

  /* site search */
  var ss = $('[data-ss]'), ssIn = $('[data-ss-input]'), ssRes = $('[data-ss-res]'), ssBtn = $('[data-ss-open]');
  var index = null;  /* built on the first search, not on every page load */
  var getIndex = function () { return index || (index = ((B.search || {})[lang] || []).map(function (r) { return {n: r[0], k: r[1], u: r[2], x: r[3], nn: norm(r[0]), nx: norm(r[3])}; })); };
  var hits = [], hi = -1;
  function closeSearch(blur) { if (!ss) return; ssRes.hidden = true; ss.classList.remove('open'); if (ssBtn) ssBtn.setAttribute('aria-expanded', 'false'); if (blur && ssIn) ssIn.blur(); }
  function renderHits() {
    if (!hits.length) { ssRes.innerHTML = '<li class="ss-none">' + esc(L('no_match')) + '</li>'; ssRes.hidden = false; return; }
    ssRes.innerHTML = hits.map(function (h, i) { return '<li role="option"' + (i === hi ? ' class="on" aria-selected="true"' : '') + '><a href="' + rel + h.u + '"><b>' + esc(h.n) + '</b><span>' + esc(h.k) + '</span></a></li>'; }).join('');
    ssRes.hidden = false;
  }
  function search(q) {
    q = norm(q).trim();
    if (q.length < 2) { ssRes.hidden = true; hits = []; return; }
    var words = q.split(/\s+/);
    hits = getIndex().map(function (r) {
      var s = 0;
      if (r.nn === q) s = 100; else if (r.nn.indexOf(q) === 0) s = 80; else if ((' ' + r.nn).indexOf(' ' + q) > -1) s = 60; else if (r.nn.indexOf(q) > -1) s = 40;
      else if (words.every(function (w) { return r.nn.indexOf(w) > -1 || r.nx.indexOf(w) > -1; })) s = 20;
      return {r: r, s: s - r.n.length / 200};
    }).filter(function (x) { return x.s > 0; }).sort(function (a, b) { return b.s - a.s; }).slice(0, 9).map(function (x) { return x.r; });
    hi = -1; renderHits();
  }
  if (ss && ssIn) {
    ssIn.addEventListener('input', function () { search(ssIn.value); });
    ssIn.addEventListener('focus', function () { ss.classList.add('focus'); if (ssIn.value) search(ssIn.value); });
    ssIn.addEventListener('blur', function () { ss.classList.remove('focus'); });
    ssIn.addEventListener('keydown', function (e) {
      if (e.key === 'ArrowDown' || e.key === 'ArrowUp') { if (!hits.length) return; e.preventDefault(); hi = (hi + (e.key === 'ArrowDown' ? 1 : -1) + hits.length) % hits.length; renderHits(); }
      else if (e.key === 'Enter') { var h = hits[hi > -1 ? hi : 0]; if (h) { e.preventDefault(); location.href = rel + h.u; } }
    });
    if (ssBtn) ssBtn.addEventListener('click', function (e) { e.stopPropagation(); var o = !ss.classList.contains('open'); ss.classList.toggle('open', o); ssBtn.setAttribute('aria-expanded', o); if (o) setTimeout(function () { ssIn.focus(); }, 30); });
    D.addEventListener('keydown', function (e) { if (e.key === '/' && !/input|textarea/i.test((D.activeElement || {}).tagName || '')) { e.preventDefault(); ss.classList.add('open'); ssIn.focus(); } });
  }

  /* filters: chips groups (data-key) + text search over [data-cards] children */
  /* each [data-fscope] block filters its own list; pages with a single list need no wrapper */
  var scopes = $$('[data-fscope]');
  if (!scopes.length && $('[data-filters]')) scopes = [D];
  scopes.forEach(function (scope) {
    var filters = $('[data-filters]', scope);
    if (!filters) return;
    var box = $('[data-cards]', scope), cards = box ? $$('.card', box) : [], state = {}, q = '', count = $('[data-count]', scope), empty = $('[data-empty]', scope);
    var names = cards.map(function (c) { return norm(c.getAttribute('data-name')); });  /* once, not on every keystroke */
    var letters = $$('.az-letter').map(function (sec) { return {sec: sec, lis: $$('li.card', sec)}; });
    var apply = function () {
      var n = 0;
      cards.forEach(function (c, i) {
        var ok = Object.keys(state).every(function (k) { return !state[k] || (' ' + c.getAttribute('data-' + k) + ' ').indexOf(' ' + state[k] + ' ') > -1; }) && (!q || names[i].indexOf(q) > -1);
        c.hidden = !ok; if (ok) n++;
      });
      if (count) count.textContent = n;
      if (empty) empty.hidden = n > 0;
      letters.forEach(function (l) { l.sec.hidden = !l.lis.some(function (li) { return !li.hidden; }); });
    };
    var pick = function (btn) {
      var g = btn.closest('[data-key]'), k = g.getAttribute('data-key');
      state[k] = btn.getAttribute('data-val');
      $$('button', g).forEach(function (x) { x.classList.toggle('on', x === btn); });
      var det = btn.closest('details'); if (det && state[k]) det.open = true;
      apply();
    };
    $$('[data-key] button', filters).forEach(function (b) { b.addEventListener('click', function () { pick(b); }); });
    var inp = $('[data-search]', filters);
    if (inp) inp.addEventListener('input', function () { q = norm(inp.value.trim()); apply(); });
    var fromHash = function () {
      var h = decodeURIComponent(location.hash.slice(1));
      if (!h) return;
      var b = $('[data-key] button[data-val="' + h.replace(/"/g, '') + '"]', filters);
      if (b) { pick(b); var t = $('#all') || filters; setTimeout(function () { t.scrollIntoView({behavior: reduce ? 'auto' : 'smooth'}); }, 60); }
    };
    var qp = new URLSearchParams(location.search).get('q');
    if (qp && inp) { inp.value = qp; q = norm(qp); apply(); }
    fromHash();
    window.addEventListener('hashchange', fromHash);
    $$('[data-jump-type]', scope).forEach(function (a) { a.addEventListener('click', function (e) { e.preventDefault(); history.replaceState(null, '', '#' + a.getAttribute('data-jump-type')); fromHash(); }); });
  });

  /* blog: newest or oldest first (data-n = publication order); the first card is always the big one */
  var blog = $('[data-blog]');
  if (blog) {
    var bcards = $$('.card', blog), bbtns = $$('[data-bsort]');
    var bsort = function (dir, save) {
      bcards.sort(function (a, b) { var x = +a.getAttribute('data-n'), y = +b.getAttribute('data-n'); return dir === 'old' ? x - y : y - x; });
      bcards.forEach(function (c, i) { c.classList.toggle('feature', i === 0); blog.appendChild(c); });
      bbtns.forEach(function (x) { press(x, x.getAttribute('data-bsort') === dir); });
      if (save) store.set('bne-blog-sort', dir);
    };
    bbtns.forEach(function (b) { b.addEventListener('click', function () { bsort(b.getAttribute('data-bsort'), true); }); });
    if (store.get('bne-blog-sort') === 'old') bsort('old');
  }

  /* a table header can only follow the page when its wrapper does not scroll sideways:
     mark the wrappers whose table fits, so narrow screens keep the header in place only when they must */
  (function () {
    var ws = $$('.tbl-wrap'); if (!ws.length) return;
    function fit() { ws.forEach(function (w) { w.classList.remove('fits'); if (w.scrollWidth <= w.clientWidth + 1) w.classList.add('fits'); }); }
    fit(); window.addEventListener('resize', fit); window.addEventListener('load', fit);
  })();

  /* sortable tables */
  var coll = new Intl.Collator(lang, {numeric: true, sensitivity: 'base'});  /* one collator: localeCompare with options builds one per call */
  $$('table.sortable').forEach(function (tbl) {
    var body = tbl.tBodies[0];
    $$('th button[data-sort]', tbl).forEach(function (btn) {
      btn.addEventListener('click', function () {
        var i = +btn.getAttribute('data-sort'), num = btn.hasAttribute('data-num'), dir = btn.getAttribute('data-dir') === 'asc' ? 'desc' : 'asc';
        $$('th button', tbl).forEach(function (x) { x.removeAttribute('data-dir'); });
        btn.setAttribute('data-dir', dir);
        var multi = tbl.classList.contains('multi');
        var cell = function (r) { return (multi ? r.rows[0] : r).cells[i]; };
        var rows = Array.prototype.slice.call(multi ? tbl.tBodies : body.rows).map(function (r) { return {r: r, v: cell(r).getAttribute('data-v') || ''}; });
        rows.sort(function (a, b) {
          var x = a.v, y = b.v;
          if (num && (!+x || !+y)) return (+y ? 1 : 0) - (+x ? 1 : 0); /* unknown values always last */
          var r = num ? (+x - +y) : coll.compare(x, y);
          return dir === 'asc' ? r : -r;
        });
        rows.forEach(function (o) { (multi ? tbl : body).appendChild(o.r); });
      });
    });
  });

  /* expandable rows (People page): click a row to read more; a #slug link opens that row */
  var setRow = function (tb, open) {
    var det = tb.querySelector('.p-detail'), btn = tb.querySelector('.p-name');
    if (!det) return;
    det.hidden = !open; tb.classList.toggle('open', open);
    if (btn) btn.setAttribute('aria-expanded', open ? 'true' : 'false');
  };
  $$('table.people-t tbody.person').forEach(function (tb) {
    var row = tb.querySelector('.p-row');
    row.addEventListener('click', function (e) {
      if (e.target.closest('a')) return;
      setRow(tb, !tb.classList.contains('open'));
    });
  });
  var openFromHash = function () {
    var id = decodeURIComponent(location.hash.slice(1));
    if (!id) return;
    var tb = document.getElementById(id);
    if (tb && tb.classList.contains('person')) {
      tb.hidden = false; setRow(tb, true);
      setTimeout(function () { tb.scrollIntoView({behavior: reduce ? 'auto' : 'smooth', block: 'center'}); }, 80);
    }
  };
  openFromHash();
  window.addEventListener('hashchange', openFromHash);

  /* bucket list generator: pick a list, then print it (or save a PDF) or download it as an image */
  var blg = $('[data-bl]');
  if (blg) {
    var blSheets = $$('[data-bl-sheet]', blg), blBtns = $$('[data-bl-list]', blg);
    var blCur = function () { return blSheets.filter(function (s) { return !s.hidden; })[0] || blSheets[0]; };
    var blPick = function (k, quiet) {
      if (!blSheets.some(function (s) { return s.getAttribute('data-bl-sheet') === k; })) return;
      blSheets.forEach(function (s) { s.hidden = s.getAttribute('data-bl-sheet') !== k; });
      blBtns.forEach(function (b) { press(b, b.getAttribute('data-bl-list') === k); });
      if (!quiet && history.replaceState) history.replaceState(null, '', '#' + k);
    };
    blBtns.forEach(function (b) { b.addEventListener('click', function () { blPick(b.getAttribute('data-bl-list')); }); });
    if (location.hash.length > 1) blPick(location.hash.slice(1), true);
    var blPrint = $('[data-bl-print]', blg); if (blPrint) blPrint.addEventListener('click', function () { window.print(); });

    var blDraw = function (sheet) {
      var W = 1240, M = 76, cols = +sheet.getAttribute('data-cols') || 3, gap = 40, cw = (W - 2 * M - gap * (cols - 1)) / cols;
      var NAVY = '#1b2e6a', BLUE = '#2A5AEA', MUTED = '#5b6685', LINE = '#d5dbea';
      var FT = '"Basteleur", Georgia, serif', FB = '"Questrial", Arial, sans-serif';
      var c = D.createElement('canvas'), x = c.getContext('2d');
      var wrap = function (text, font, max) {
        x.font = font; var words = String(text).split(/\s+/), lines = [], cur = '';
        words.forEach(function (w) { var t = cur ? cur + ' ' + w : w; if (x.measureText(t).width > max && cur) { lines.push(cur); cur = w; } else cur = t; });
        if (cur) lines.push(cur); return lines;
      };
      var FI = '400 23px ' + FB, FS = '400 17px ' + FB, FH = '700 26px ' + FT, tw = cw - 44;
      /* blocks: group headings and items, with their heights */
      var blocks = [];
      $$('.bl-group', sheet).forEach(function (g) {
        blocks.push({h: 1, t: $('h4', g).textContent, ht: 58});
        $$('li', g).forEach(function (li) {
          var b = $('b', li).textContent, sm = $('small', li), lines = wrap(b, FI, tw), sub = sm ? wrap(sm.textContent, FS, tw) : [];
          blocks.push({lines: lines, sub: sub, ht: lines.length * 28 + sub.length * 21 + 14});
        });
      });
      var total = blocks.reduce(function (a, b) { return a + b.ht; }, 0), target = total / cols, colsArr = [[]], hgt = [0];
      blocks.forEach(function (b, i) {
        var k = colsArr.length - 1, nextH = b.h && blocks[i + 1] ? blocks[i + 1].ht : 0;
        if (k < cols - 1 && hgt[k] > 0 && hgt[k] + b.ht + nextH > target + 30) { colsArr.push([]); hgt.push(0); k++; }
        colsArr[k].push(b); hgt[k] += b.ht;
      });
      var head = 330, foot = 96, H = Math.max(1754, head + Math.max.apply(null, hgt) + foot + 30);
      c.width = W; c.height = H;
      x.fillStyle = '#fff'; x.fillRect(0, 0, W, H);
      x.textBaseline = 'alphabetic';
      /* brand: river mark and wordmark */
      var mark = $('.bl-brand path', sheet), vb = [530, 257, 460, 478], mh = 46, sc = mh / vb[3];
      if (mark && window.Path2D) {
        x.save(); x.translate(M, 62); x.scale(sc, sc); x.translate(-vb[0], -vb[1]);
        var pth = new Path2D(mark.getAttribute('d')); x.fillStyle = BLUE; x.strokeStyle = BLUE; x.lineWidth = 20; x.lineJoin = 'round'; x.fill(pth); x.stroke(pth); x.restore();
      }
      x.font = '700 38px ' + FT; x.fillStyle = NAVY; var bx = M + vb[2] * sc + 14; x.fillText('brisban', bx, 98);
      var bw = x.measureText('brisban').width; x.fillStyle = BLUE; x.fillText('ised', bx + bw, 98);
      /* title */
      x.fillStyle = BLUE; x.font = '400 22px ' + FB; x.fillText($('.bl-kicker', sheet).textContent.toUpperCase(), M, 162);
      x.fillStyle = NAVY; x.font = '700 60px ' + FT; x.fillText($('h3', sheet).textContent, M, 224);
      x.fillStyle = MUTED; x.font = '400 24px ' + FB; x.fillText($('.bl-count', sheet).textContent, M, 262);
      /* name and date lines, right */
      var fl = $$('.bl-fill span', sheet), fx = W - M - 360;
      x.font = '400 20px ' + FB; x.fillStyle = MUTED; x.strokeStyle = NAVY; x.lineWidth = 1.5;
      fl.forEach(function (sp, i) { var y = 96 + i * 52; x.fillText(sp.textContent, fx, y); var lw = x.measureText(sp.textContent).width + 12; x.beginPath(); x.moveTo(fx + lw, y + 3); x.lineTo(W - M, y + 3); x.stroke(); });
      x.fillStyle = NAVY; x.fillRect(M, 290, W - 2 * M, 3);
      /* columns */
      colsArr.forEach(function (col, k) {
        var cx = M + k * (cw + gap), y = head;
        col.forEach(function (b) {
          if (b.h) {
            x.fillStyle = BLUE; x.font = FH; x.fillText(b.t, cx, y + 34);
            x.fillStyle = LINE; x.fillRect(cx, y + 46, cw, 2);
          } else {
            x.strokeStyle = NAVY; x.lineWidth = 2.5; x.lineJoin = 'round';
            if (x.roundRect) { x.beginPath(); x.roundRect(cx + 1, y + 4, 26, 26, 5); x.stroke(); } else x.strokeRect(cx + 1, y + 4, 26, 26);
            x.fillStyle = NAVY; x.font = FI; b.lines.forEach(function (ln, i) { x.fillText(ln, cx + 44, y + 25 + i * 28); });
            x.fillStyle = MUTED; x.font = FS; b.sub.forEach(function (ln, i) { x.fillText(ln, cx + 44, y + 25 + b.lines.length * 28 - 6 + i * 21); });
          }
          y += b.ht;
        });
      });
      /* footer */
      x.fillStyle = LINE; x.fillRect(M, H - foot, W - 2 * M, 2);
      var ft = $$('.bl-foot span', sheet); x.font = '700 24px ' + FT; x.fillStyle = BLUE; x.fillText(ft[0].textContent, M, H - foot + 46);
      x.font = '400 20px ' + FB; x.fillStyle = MUTED; var fw = x.measureText(ft[1].textContent).width; x.fillText(ft[1].textContent, W - M - fw, H - foot + 46);
      return c;
    };
    var blImg = $('[data-bl-image]', blg);
    if (blImg) blImg.addEventListener('click', function () {
      var sheet = blCur(), go = function () {
        var c = blDraw(sheet), name = 'brisbane-bucket-list-' + sheet.getAttribute('data-bl-sheet') + (lang === 'pt' ? '-pt' : '') + '.png';
        var save = function (url) { download(url, name); };
        if (c.toBlob) c.toBlob(function (bl) { var url = URL.createObjectURL(bl); save(url); setTimeout(function () { URL.revokeObjectURL(url); }, 4000); }, 'image/png');
        else save(c.toDataURL('image/png'));
      };
      if (D.fonts && D.fonts.load) Promise.all([D.fonts.load('700 40px "Basteleur"'), D.fonts.load('400 20px "Questrial"')]).then(go, go); else go();
    });
  }

  /* maps */
  var whenLeaflet = function (fn) { if (window.L && window.L.map) fn(); else window.addEventListener('load', function () { if (window.L && window.L.map) fn(); }); };
  var tiles = function (map) { window.L.tileLayer('https://tile.openstreetmap.org/{z}/{x}/{y}.png', {maxZoom: 19, attribution: '&copy; <a href="https://www.openstreetmap.org/copyright">OpenStreetMap</a>'}).addTo(map); };
  var pin = function (sec) { return window.L.divIcon({className: '', html: '<div class="pin" style="background:' + (COLORS[sec] || '#2A5AEA') + '"></div>', iconSize: [26, 26], iconAnchor: [13, 26], popupAnchor: [0, -24]}); };
  var popup = function (it) {
    var typ = T(((B.ui || {}).types || {})[it.t]) || it.t;
    return (it.img ? '<img class="pop-img" src="' + rel + it.img + '" alt="" loading="lazy"/>' : '') + '<span class="pop-t">' + esc(typ) + ' · ' + esc(it.sub) + '</span><a class="pop-n" href="' + rel + it.u[lang] + '">' + esc(T(it.n)) + '</a><p class="pop-s">' + esc(T(it.sum)) + '</p>';
  };
  var mini = $('#minimap');
  if (mini) whenLeaflet(function () {
    var la = +mini.getAttribute('data-lat'), lo = +mini.getAttribute('data-lng');
    var map = window.L.map(mini, {scrollWheelZoom: false}).setView([la, lo], 15); tiles(map);
    /* links out: Google Maps (open + directions on place pages) and Apple Maps, from the pin and a corner button */
    var ll = la + ',' + lo, nm = mini.getAttribute('data-name') || '', ext = ' target="_blank" rel="noopener"';
    var gOpen = 'https://www.google.com/maps/search/?api=1&query=' + ll;
    var gDir = 'https://www.google.com/maps/dir/?api=1&destination=' + ll;
    var aOpen = 'https://maps.apple.com/?ll=' + ll + '&q=' + encodeURIComponent(nm);
    window.L.marker([la, lo], {icon: pin(D.body.getAttribute('data-page')), title: nm}).addTo(map)
      .bindPopup('<span class="pop-n">' + esc(nm) + '</span><p class="pop-go">'
        + (mini.hasAttribute('data-dir') ? '<a href="' + gDir + '"' + ext + '>' + esc(L('map_directions')) + ' ↗</a>' : '')
        + '<a href="' + gOpen + '"' + ext + '>' + esc(L('map_open_google')) + ' ↗</a>'
        + '<a href="' + aOpen + '"' + ext + '>' + esc(L('map_open_apple')) + ' ↗</a></p>', {autoPanPaddingTopLeft: [10, 10], autoPanPaddingBottomRight: [10, 10]});
    map.on('popupopen', function () { mini.classList.add('pop-open'); });
    map.on('popupclose', function () { mini.classList.remove('pop-open'); });
    var Go = window.L.Control.extend({options: {position: 'topright'}, onAdd: function () {
      var a = D.createElement('a'); a.className = 'map-go'; a.href = gOpen; a.target = '_blank'; a.rel = 'noopener';
      a.textContent = L('map_open_google') + ' ↗'; window.L.DomEvent.disableClickPropagation(a); return a;
    }});
    new Go().addTo(map);
  });
  /* itinerary maps: numbered stops, walking lines (solid) and ferry or bus legs (dashed) */
  $$('[data-tour-map]').forEach(function (el) {
    whenLeaflet(function () {
      var d = JSON.parse(el.getAttribute('data-tour-map')), map = window.L.map(el, {scrollWheelZoom: false}); tiles(map);
      d.l.forEach(function (ln, i) { window.L.polyline(ln, {color: '#2A5AEA', weight: 4, opacity: .85, dashArray: d.d[i] ? '6 9' : null}).addTo(map); });
      d.p.forEach(function (p, i) {
        var ic = window.L.divIcon({className: '', html: '<div class="tour-pin">' + (i + 1) + '</div>', iconSize: [28, 28], iconAnchor: [14, 14], popupAnchor: [0, -12]});
        window.L.marker([p[0], p[1]], {icon: ic, title: p[2]}).addTo(map).bindPopup('<span class="pop-n">' + (i + 1) + '. ' + esc(p[2]) + '</span>')
          .on('click', function () { var s = D.getElementById('s' + (i + 1)); if (s && window.innerWidth > 900) s.scrollIntoView({behavior: reduce ? 'auto' : 'smooth', block: 'center'}); });
      });
      map.fitBounds(d.p.map(function (p) { return [p[0], p[1]]; }).concat([].concat.apply([], d.l)), {padding: [26, 26], maxZoom: 16});
    });
  });
  $$('[data-map-section]').forEach(function (el) {
    whenLeaflet(function () {
      var sec = el.getAttribute('data-map-section'), map = window.L.map(el, {scrollWheelZoom: false}); tiles(map);
      var pts = [];
      B.items.filter(function (it) { return it.s === sec || (it.a && it.a.indexOf(sec) > -1); }).forEach(function (it) { window.L.marker([it.lat, it.lng], {icon: pin(sec), title: T(it.n)}).addTo(map).bindPopup(popup(it)); pts.push([it.lat, it.lng]); });
      if (pts.length) map.fitBounds(pts, {padding: [30, 30], maxZoom: 13}); else map.setView([-27.47, 153.03], 10);
    });
  });
  var big = $('#map');
  if (big) whenLeaflet(function () {
    var map = window.L.map(big).setView([-27.47, 153.03], 11); tiles(map);
    var on = {}, groupsM = {}, markers = {};
    Object.keys(COLORS).forEach(function (k) { on[k] = true; });
    var cluster = window.L.markerClusterGroup ? window.L.markerClusterGroup({maxClusterRadius: 40, iconCreateFunction: function (c) { return window.L.divIcon({html: '<div class="cluster" style="width:34px;height:34px">' + c.getChildCount() + '</div>', className: '', iconSize: [34, 34]}); }}) : window.L.layerGroup();
    B.items.forEach(function (it) { var mk = window.L.marker([it.lat, it.lng], {icon: pin(it.s), title: T(it.n)}).bindPopup(popup(it)); (groupsM[it.s] = groupsM[it.s] || []).push(mk); markers[it.slug] = mk; });
    var refresh = function () { cluster.clearLayers(); Object.keys(groupsM).forEach(function (s) { if (on[s]) groupsM[s].forEach(function (mk) { cluster.addLayer(mk); }); }); };
    refresh(); map.addLayer(cluster);
    $$('.map-chips button').forEach(function (b) { b.addEventListener('click', function () { var s = b.getAttribute('data-section'); on[s] = !on[s]; b.classList.toggle('on', on[s]); refresh(); }); });
    var h = location.hash.slice(1);
    if (h && markers[h]) { var mk = markers[h]; map.setView(mk.getLatLng(), 16); setTimeout(function () { if (cluster.zoomToShowLayer) cluster.zoomToShowLayer(mk, function () { mk.openPopup(); }); else mk.openPopup(); }, 300); }
    else if (h && on.hasOwnProperty(h)) { Object.keys(on).forEach(function (s) { on[s] = s === h; }); $$('.map-chips button').forEach(function (b) { b.classList.toggle('on', b.getAttribute('data-section') === h); }); refresh(); }
  });

  /* kerbside collection (bins page): live Brisbane City Council feed, saved copy as fallback */
  var kerb = $('[data-kerb]');
  if (kerb && window.BNE_KERB) (function () {
    var K = window.BNE_KERB, KL = K.L, ROWS = K.rows, SOURCE = 'snap', kmap, klayer;
    var KC = {now: '#FF8841', soon: '#FFD85B', later: '#74C2FC', past: '#c9cfdb'};
    var between = function (a, b) { return Math.round((new Date(b + 'T00:00:00Z') - new Date(a + 'T00:00:00Z')) / 86400000); };
    var fmt = function (iso, o) { return fmtDate(iso, o || {weekday: 'short', day: 'numeric', month: 'long', timeZone: 'UTC'}); };
    var short = function (iso) { return fmt(iso, {day: 'numeric', month: 'short', timeZone: 'UTC'}); };
    var title = function (s) { return s.toLowerCase().replace(/\b\w/g, function (c) { return c.toUpperCase(); }).replace(/\bMc(\w)/, function (m, c) { return 'Mc' + c.toUpperCase(); }); };
    var status = function (r, t) {
      if (t > addDays(r.collection, 6)) return 'past';
      if (t >= r.items_out) return 'now';
      return between(t, r.items_out) <= 28 ? 'soon' : 'later';
    };
    var weeks = function () {
      var w = {};
      ROWS.forEach(function (r) { (w[r.week] = w[r.week] || {week: r.week, items_out: r.items_out, collection: r.collection, subs: []}).subs.push(r.suburb); });
      return Object.keys(w).map(function (k) { return w[k]; }).sort(function (a, b) { return a.items_out.localeCompare(b.items_out); });
    };
    var q = $('[data-kerb-q]', kerb), res = $('[data-kerb-res]', kerb);
    var pick = function (name) { q.value = title(name); show(name); res.scrollIntoView({behavior: reduce ? 'auto' : 'smooth', block: 'center'}); };
    var subLink = function (name) { return K.subs[name] ? '<a class="btn small ghost" href="' + K.subs[name] + '">' + esc(KL.suburb_page) + ' →</a>' : ''; };
    var ics = function (r) {
      var dt = function (iso) { return iso.replace(/-/g, ''); }, nm = title(r.suburb);
      var body = ['BEGIN:VCALENDAR', 'VERSION:2.0', 'PRODID:-//Brisbanised//Kerbside//EN', 'CALSCALE:GREGORIAN', 'BEGIN:VEVENT',
        'UID:kerbside-' + dt(r.collection) + '-' + nm.replace(/\W/g, '') + '@brisbanised', 'DTSTAMP:' + new Date().toISOString().replace(/[-:]/g, '').slice(0, 15) + 'Z',
        'DTSTART;VALUE=DATE:' + dt(r.items_out), 'DTEND;VALUE=DATE:' + dt(addDays(r.collection, 5)), 'SUMMARY:Kerbside collection: ' + nm,
        'DESCRIPTION:Items out from ' + r.items_out + '. Collection week starts ' + r.collection + '. Dates can change: check brisbane.qld.gov.au', 'END:VEVENT', 'END:VCALENDAR'].join('\r\n');
      download(URL.createObjectURL(new Blob([body], {type: 'text/calendar'})), 'kerbside-' + nm.toLowerCase().replace(/\W+/g, '-') + '.ics');
    };
    var show = function (val) {
      var key = String(val || '').trim().toUpperCase();
      if (!key) { res.hidden = true; return; }
      var r = ROWS.filter(function (x) { return x.suburb === key; })[0];
      if (!r) {
        var part = ROWS.filter(function (x) { return x.suburb.indexOf(key) === 0; });
        if (part.length === 1) return show(part[0].suburb);
        if (key.length > 3) { res.innerHTML = '<p class="small">' + esc(KL.not_found) + '</p>'; res.hidden = false; }
        return;
      }
      var t = bneToday(), st = status(r, t), dd = between(t, r.items_out);
      var when = dd === 0 ? KL.today : dd === 1 ? KL.tomorrow : KL.in_days.replace('{d}', dd);
      res.innerHTML = '<p class="kr-name">' + esc(title(r.suburb)) + '</p><span class="kr-st" style="background:' + KC[st] + '">' + esc(KL['st_' + st]) + '</span>'
        + '<p class="kr-rows">' + esc(KL.out) + ': <b>' + esc(fmt(r.items_out)) + '</b>' + (st === 'soon' || st === 'later' ? ' (' + esc(when) + ')' : '')
        + '<br>' + esc(KL.col) + ': <b>' + esc(fmt(r.collection)) + '</b> · ' + esc(KL.week) + ' ' + r.week + '</p>'
        + '<p class="kr-act">' + (st !== 'past' ? '<button type="button" class="btn small" data-ics>' + esc(KL.ics) + '</button>' : '') + subLink(r.suburb) + '</p>';
      res.hidden = false;
      var b = $('[data-ics]', res); if (b) b.addEventListener('click', function () { ics(r); });
      if (kmap && r.lat) kmap.setView([r.lat, r.lng], 13);
    };
    var renderNow = function () {
      var t = bneToday(), ws = weeks(), i = -1;
      ws.forEach(function (w, j) { if (i < 0 && status(w, t) === 'now') i = j; });
      var isNow = i >= 0;
      if (!isNow) ws.forEach(function (w, j) { if (i < 0 && w.items_out > t) i = j; });
      var el = function (k) { return $('[data-kn="' + k + '"]', kerb); };
      if (i < 0) { el('k').textContent = ''; el('t').textContent = KL.none_left; el('d').textContent = ''; el('s').innerHTML = ''; el('n').textContent = ''; return; }
      var w = ws[i], nx = ws[i + 1];
      el('k').textContent = isNow ? KL.now : KL.next;
      el('t').textContent = KL.week + ' ' + w.week;
      el('d').innerHTML = esc(KL.out_on) + ' <b>' + esc(fmt(w.items_out)) + '</b><br>' + esc(KL.col_from) + ' <b>' + esc(fmt(w.collection)) + '</b>';
      el('s').innerHTML = w.subs.map(function (x) { return '<button type="button" data-sub="' + esc(x) + '">' + esc(title(x)) + '</button>'; }).join('');
      $$('[data-sub]', el('s')).forEach(function (b) { b.addEventListener('click', function () { pick(b.getAttribute('data-sub')); }); });
      el('n').textContent = nx ? KL.following + ' ' + nx.subs.map(title).join(', ') + ' (' + short(nx.items_out) + ')' : '';
    };
    var renderMonths = function () {
      var t = bneToday(), by = {};
      weeks().forEach(function (w) { var m = w.items_out.slice(0, 7); (by[m] = by[m] || []).push(w); });
      $('[data-kerb-months]', kerb).innerHTML = Object.keys(by).sort().map(function (m) {
        var label = fmtDate(m + '-15', {month: 'long', year: 'numeric', timeZone: 'UTC'});
        return '<div class="k-month"><h4>' + esc(label) + '</h4>' + by[m].map(function (w) {
          var st = status(w, t);
          return '<div class="k-wk k-' + st + '"><p class="k-wh"><b>' + esc(KL.week) + ' ' + w.week + '</b><span>' + esc(KL.wk_out) + ' ' + esc(short(w.items_out)) + ' · ' + esc(KL.wk_col) + ' ' + esc(short(w.collection)) + '</span></p>'
            + '<p class="k-subs">' + w.subs.map(function (x) { return K.subs[x] ? '<a href="' + K.subs[x] + '">' + esc(title(x)) + '</a>' : '<span>' + esc(title(x)) + '</span>'; }).join('') + '</p></div>';
        }).join('') + '</div>';
      }).join('');
    };
    var renderMap = function () {
      var el = $('[data-kerb-map]', kerb);
      whenLeaflet(function () {
        if (!kmap) { kmap = window.L.map(el, {scrollWheelZoom: false}).setView([-27.47, 153.02], 10); tiles(kmap); klayer = window.L.layerGroup().addTo(kmap); }
        klayer.clearLayers();
        var t = bneToday(), order = {past: 0, later: 1, soon: 2, now: 3};
        ROWS.filter(function (r) { return r.lat; }).sort(function (a, b) { return order[status(a, t)] - order[status(b, t)]; }).forEach(function (r) {
          var st = status(r, t);
          window.L.circleMarker([r.lat, r.lng], {radius: st === 'now' ? 10 : st === 'soon' ? 8 : 6, color: '#1b2e6a', weight: 1, fillColor: KC[st], fillOpacity: .95})
            .bindPopup('<span class="pop-t">' + esc(KL['st_' + st]) + ' · ' + esc(KL.week) + ' ' + r.week + '</span>'
              + (K.subs[r.suburb] ? '<a class="pop-n" href="' + K.subs[r.suburb] + '">' + esc(title(r.suburb)) + '</a>' : '<b class="pop-n">' + esc(title(r.suburb)) + '</b>')
              + '<p class="pop-s">' + esc(KL.out) + ': ' + esc(fmt(r.items_out)) + '<br>' + esc(KL.col) + ': ' + esc(fmt(r.collection)) + '</p>')
            .addTo(klayer);
        });
      });
    };
    var renderAll = function () {
      if (!ROWS.length) return;
      renderNow(); renderMonths(); renderMap();
      $('#kerb-list').innerHTML = ROWS.map(function (r) { return r.suburb; }).filter(function (v, i, a) { return a.indexOf(v) === i; }).sort().map(function (x) { return '<option value="' + esc(title(x)) + '">'; }).join('');
      var badge = $('[data-kerb-badge]', kerb);
      badge.classList.toggle('snap', SOURCE !== 'live');
      $('span', badge).textContent = SOURCE === 'live' ? KL.live : KL.snap + ' ' + fmt(K.snapshot, {day: 'numeric', month: 'long', year: 'numeric', timeZone: 'UTC'});
      if (q.value) show(q.value);
    };
    q.addEventListener('input', function () { show(q.value); });
    renderAll();
    if (K.api && window.fetch) (function () {
      var rows = [], sel = 'select=week,suburb,date_of_collection,items_out_on_footpath,geo_point_2d&order_by=week,suburb&limit=100';
      var page = function (off) {
        return fetch(K.api + '?' + sel + '&offset=' + off).then(function (r) { if (!r.ok) throw new Error(r.status); return r.json(); }).then(function (j) {
          rows = rows.concat(j.results.map(function (x) { var g = x.geo_point_2d || {}; return {week: x.week, suburb: x.suburb, collection: x.date_of_collection, items_out: x.items_out_on_footpath, lat: g.lat, lng: g.lon}; }));
          return off + 100 < j.total_count && off < 1900 ? page(off + 100) : rows;
        });
      };
      page(0).then(function (r) { if (r.length) { ROWS = r; SOURCE = 'live'; renderAll(); } }).catch(function () {});
    })();
  })();

  /* city calendar (page + "coming up" widget): holidays, school holidays, special days, dated events, kerbside weeks */
  (function () {
    var C = B.cal;
    if (!C) return;
    var page = $('[data-cal]'), mini = $$('[data-cal-mini]'), next = $('[data-next]');
    if (!page && !mini.length && !next) return;
    var iso = function (d) { return d.toISOString().slice(0, 10); };
    var fmt = function (s, o) { return fmtDate(s, o || {weekday: 'short', day: 'numeric', month: 'short', timeZone: 'UTC'}); };
    var range = function (a, b) { return a === b ? fmt(a) : fmt(a, {day: 'numeric', month: 'short', timeZone: 'UTC'}) + ' – ' + fmt(b, {day: 'numeric', month: 'short', timeZone: 'UTC'}); };
    var href = function (u) { return u ? rel + u[lang] : ''; };
    /* every dated thing as one list: {c, s, e, t, n, u, x} */
    var ALL = (C.entries || []).map(function (e) { return {c: e.c, s: e.s, e: e.e, t: T(e.t), n: T(e.n), u: href(e.u), x: e.x}; });
    (C.kerb || []).forEach(function (w) {
      ALL.push({c: 'kerb', s: w.o, e: w.o, t: L('cal_kerb_t').replace('{w}', w.w), n: w.subs.join(', '), u: href(C.kerb_u), k: w});
    });
    var cmp = function (x, y) { return x < y ? -1 : x > y ? 1 : 0; };  /* ISO dates and plain ASCII keys: no locale needed */
    ALL.sort(function (a, b) { return cmp(a.s, b.s) || cmp(a.c, b.c); });
    var on = function (it, d) { return it.s <= d && it.e >= d; };
    var PRI = {holiday: 0, special: 1, event: 2, city: 3, kerb: 4, school: 5};
    var item = function (it, withDate) {
      var t = esc(it.t) + (it.x ? ' <small>(' + esc(L('cal_expected')) + ')</small>' : '');
      return '<li class="ci c-' + it.c + '"><i class="cal-dot c-' + it.c + '"></i><div>' + (withDate ? '<span class="ci-d">' + esc(range(it.s, it.e)) + '</span>' : '')
        + (it.u ? '<a href="' + it.u + '">' + t + '</a>' : '<b>' + t + '</b>') + (it.n ? '<span class="ci-n">' + esc(it.n) + '</span>' : '') + '</div></li>';
    };

    /* strip: the next thing on (today counts), holidays and events, not kerbside weeks */
    if (next) {
      var t1 = bneToday(), nx1 = ALL.filter(function (it) { return it.c !== 'kerb' && it.c !== 'school' && it.e >= t1; })[0];
      /* short range: "4–24 Dec", "28 Nov – 3 Dec" */
      var dm = function (s) { return [+s.slice(8, 10), fmtDate(s, {month: 'short', timeZone: 'UTC'})]; };
      var shortRange = function (s, e) {
        var a = dm(s), b = dm(e);
        if (s === e) return a[0] + ' ' + a[1];
        return s.slice(0, 7) === e.slice(0, 7) ? a[0] + '–' + b[0] + ' ' + b[1] : a[0] + ' ' + a[1] + ' – ' + b[0] + ' ' + b[1];
      };
      if (nx1) next.title = range(nx1.s, nx1.e) + ' · ' + nx1.t;
      if (nx1) next.innerHTML = '<span class="hs-d">' + esc(shortRange(nx1.s, nx1.e)) + '</span>' + (nx1.u ? '<a href="' + nx1.u + '">' + esc(nx1.t) + '</a>' : '<span>' + esc(nx1.t) + '</span>');
      else next.closest('.hs').hidden = true;
    }

    /* widget: what is on today and the next few things */
    mini.forEach(function (ul) {
      var t = bneToday(), lim = addDays(t, 45), out = [];
      var kw = (C.kerb || []).filter(function (w) { return t >= w.o && t <= addDays(w.c, 4); })[0];
      if (kw) out.push({c: 'kerb', s: kw.o, e: addDays(kw.c, 4), t: L('cal_kerb_now'), n: kw.subs.join(', '), u: href(C.kerb_u)});
      ALL.filter(function (it) { return it.c !== 'kerb' && it.e >= t && it.s <= lim; }).slice(0, 4 - out.length).forEach(function (it) { out.push(it); });
      if (!out.length) { var nx = ALL.filter(function (it) { return it.c !== 'kerb' && it.s > t; })[0]; if (nx) out.push(nx); }
      ul.innerHTML = out.length ? out.map(function (it) { return item(it, true); }).join('') : '<li class="wg-sub">' + esc(L('cal_nothing')) + '</li>';
    });
    if (!page) return;

    var cats = {}; $$('[data-cat]', page).forEach(function (b) { cats[b.getAttribute('data-cat')] = true; });
    var t0 = bneToday(), cur = t0.slice(0, 7);
    var h = location.hash.slice(1); if (/^\d{4}-\d{2}$/.test(h)) cur = h;
    var minM = [t0.slice(0, 7)].concat(ALL.map(function (it) { return it.s.slice(0, 7); })).sort()[0];
    var maxM = ALL.map(function (it) { return it.e.slice(0, 7); }).concat([t0.slice(0, 7)]).sort().pop();
    var sel = null;
    var shown = function () { return ALL.filter(function (it) { return cats[it.c]; }); };
    var monthAdd = function (m, n) { var d = new Date(m + '-01T00:00:00Z'); d.setUTCMonth(d.getUTCMonth() + n); return iso(d).slice(0, 7); };
    var dayBox = $('[data-cal-day]', page);
    var showDay = function (d) {
      sel = d;
      var list = shown().filter(function (it) { return on(it, d); });
      dayBox.innerHTML = '<h3>' + esc(fmt(d, {weekday: 'long', day: 'numeric', month: 'long', year: 'numeric', timeZone: 'UTC'})) + '</h3>'
        + (list.length ? '<ul class="cal-agenda">' + list.map(function (it) { return item(it, it.s !== it.e); }).join('') + '</ul>' : '<p class="small">' + esc(L('cal_nothing')) + '</p>');
      dayBox.hidden = false;
      $$('.cal-cell', page).forEach(function (c) { c.classList.toggle('sel', c.getAttribute('data-d') === d); });
    };
    var render = function () {
      var list = shown();
      var first = cur + '-01', d0 = new Date(first + 'T00:00:00Z'), lead = (d0.getUTCDay() + 6) % 7;
      var days = new Date(Date.UTC(d0.getUTCFullYear(), d0.getUTCMonth() + 1, 0)).getUTCDate();
      $('[data-cal-title]', page).textContent = fmtDate(first, {month: 'long', year: 'numeric', timeZone: 'UTC'});
      $('[data-cal-prev]', page).disabled = cur <= minM;
      $('[data-cal-next]', page).disabled = cur >= maxM;
      var html = L('cal_wd').split(' ').map(function (w) { return '<span class="cal-wd">' + esc(w) + '</span>'; }).join('');
      for (var i = 0; i < lead; i++) html += '<span class="cal-cell empty"></span>';
      for (var dd = 1; dd <= days; dd++) {
        var d = cur + '-' + (dd < 10 ? '0' : '') + dd, its = list.filter(function (it) { return on(it, d); }).sort(function (a, b) { return PRI[a.c] - PRI[b.c]; });
        var marks = its.slice(0, 3).map(function (it) { return '<span class="cm c-' + it.c + '">' + esc(it.t) + '</span>'; }).join('') + (its.length > 3 ? '<span class="cm more">+' + (its.length - 3) + '</span>' : '');
        html += '<button type="button" class="cal-cell' + (d === t0 ? ' today' : '') + (d < t0 ? ' past' : '') + (its.some(function (it) { return it.c === 'holiday'; }) ? ' hol' : '') + '" data-d="' + d + '">'
          + '<b>' + dd + '</b>' + marks + '</button>';
      }
      var grid = $('[data-cal-grid]', page); grid.innerHTML = html;
      $$('.cal-cell[data-d]', grid).forEach(function (c) { c.addEventListener('click', function () { showDay(c.getAttribute('data-d')); }); });
      /* the month as a list */
      var last = cur + '-' + days;
      var inM = list.filter(function (it) { return it.s <= last && it.e >= first; });
      $('[data-cal-mh]', page).textContent = $('[data-cal-title]', page).textContent;
      $('[data-cal-agenda]', page).innerHTML = inM.length ? inM.map(function (it) { return item(it, true); }).join('') : '<li class="small">' + esc(L('cal_nothing')) + '</li>';
      /* festivals that happen this month but have no confirmed date yet */
      var m = +cur.slice(5, 7), dated = {};
      (C.entries || []).forEach(function (e) { if (e.u && e.s.slice(0, 7) <= cur && e.e.slice(0, 7) >= cur) dated[e.u.en] = 1; });
      var fest = cats.event ? B.events.filter(function (e) { return (e.m || []).indexOf(m) > -1 && !dated[e.u.en]; }) : [];
      $('[data-cal-fest]', page).innerHTML = fest.length ? '<h4>' + esc(L('cal_month_fest')) + '</h4><ul class="cal-fest">' + fest.map(function (e) {
        return '<li><a href="' + rel + e.u[lang] + '">' + esc(T(e.n)) + '</a><span class="ci-n">' + esc(T(e.w)) + '</span></li>'; }).join('') + '</ul>' : '';
      if (sel && sel.slice(0, 7) === cur) showDay(sel); else dayBox.hidden = true;
    };
    $('[data-cal-prev]', page).addEventListener('click', function () { cur = monthAdd(cur, -1); history.replaceState(null, '', '#' + cur); render(); });
    $('[data-cal-next]', page).addEventListener('click', function () { cur = monthAdd(cur, 1); history.replaceState(null, '', '#' + cur); render(); });
    $('[data-cal-today]', page).addEventListener('click', function () { cur = t0.slice(0, 7); history.replaceState(null, '', location.pathname); render(); showDay(t0); });
    $$('[data-cat]', page).forEach(function (b) { b.addEventListener('click', function () {
      var c = b.getAttribute('data-cat'); cats[c] = !cats[c]; press(b, cats[c]); render(); }); });
    render();
    if (cur === t0.slice(0, 7)) showDay(t0);
  })();

  /* events: this month, and "coming up" on the home page */
  var now = new Date(), month = now.getMonth() + 1;
  var curM = $('.events .month[data-month="' + month + '"]');
  if (curM) { curM.classList.add('now'); $('h2', curM).setAttribute('data-now', L('this_month')); }
  var coming = $('[data-coming]');
  if (coming && B.events.length) {
    var out = [], mm = +bneToday().slice(5, 7);
    B.events.forEach(function (e) { if (e.m.indexOf(mm) > -1 && out.length < 4) out.push({e: e, m: mm}); });
    coming.innerHTML = out.map(function (o) {
      return '<article class="card event rv in"><a href="' + rel + o.e.u[lang] + '"><div class="card-body"><div class="card-top"><span class="typ">' + esc(B.ui.months[lang][o.m - 1]) + '</span><span class="yr">' + esc(T(o.e.k)) + '</span></div><h3>' + esc(T(o.e.n)) + '</h3><p class="when">' + esc(T(o.e.w)) + '</p><p class="sum">' + esc(T(o.e.sum)) + '</p></div></a></article>';
    }).join('');
    if (!out.length) coming.closest('section').hidden = true;
  }

  /* contents index: highlight the section being read */
  var toc = $('[data-toc]');
  if (toc) {
    var links = $$('a', toc), map = {};
    links.forEach(function (a) { var el = D.getElementById(a.getAttribute('href').slice(1)); if (el) map[el.id] = a; });
    var targets = Object.keys(map).map(function (id) { return D.getElementById(id); });
    var spy = function () {
      var y = window.innerHeight * 0.28, cur = null;
      targets.forEach(function (el) { if (el.getBoundingClientRect().top - y <= 0) cur = el; });
      links.forEach(function (a) { a.classList.remove('on'); });
      if (cur) { var a = map[cur.id]; a.classList.add('on'); var r = a.getBoundingClientRect(), nr = toc.getBoundingClientRect(); if (r.top < nr.top || r.bottom > nr.bottom) toc.scrollTop += r.top - nr.top - nr.height / 3; }
    };
    var sp = false;
    window.addEventListener('scroll', function () { if (!sp) { sp = true; requestAnimationFrame(function () { sp = false; spy(); }); } }, {passive: true});
    spy();
  }

  /* widgets: Brisbane time */
  var clocks = $$('[data-clock]'), clockDates = $$('[data-clock-date]'), clockDays = $$('[data-clock-day]');
  if (clocks.length) {
    var paintClock = function () {
      var d = new Date();
      var t = d.toLocaleTimeString(LOC, {timeZone: 'Australia/Brisbane', hour: '2-digit', minute: '2-digit'});
      var dt = d.toLocaleDateString(LOC, {timeZone: 'Australia/Brisbane', weekday: 'long', day: 'numeric', month: 'long'});
      clocks.forEach(function (c) { c.textContent = t; });
      clockDates.forEach(function (c) { c.textContent = dt + ' · AEST (UTC+10)'; });
      var dd = d.toLocaleDateString(LOC, {timeZone: 'Australia/Brisbane', weekday: 'short', day: 'numeric', month: 'short'});
      clockDays.forEach(function (c) { c.textContent = dd; });
    };
    paintClock(); setInterval(paintClock, 15000);
  }

  /* widgets: idea of the day (same idea for everyone on the same Brisbane day) */
  var ideas = $$('[data-idea]');
  if (ideas.length) {
    var pool = B.items.filter(function (it) { return it.b; });
    if (pool.length) {
      var day = Math.floor((Date.now() + 10 * 3600e3) / 86400e3);
      var it = pool[day % pool.length];
      ideas.forEach(function (el) {
        el.innerHTML = (it.img ? '<img src="' + rel + it.img + '" alt="" loading="lazy"/>' : '') + '<p class="wg-idea-t">' + esc(T(it.b)) + '</p><a class="wg-link" href="' + rel + it.u[lang] + '">' + esc(T(it.n)) + ' →</a>';
      });
    }
  }

  /* widgets: live weather from Open-Meteo (no key), cached 15 minutes */
  var WMO = {
    0: ['☀️', 'Clear sky', 'Céu limpo'], 1: ['🌤️', 'Mainly clear', 'Predomínio de sol'], 2: ['⛅', 'Partly cloudy', 'Parcialmente nublado'], 3: ['☁️', 'Overcast', 'Nublado'],
    45: ['🌫️', 'Fog', 'Neblina'], 48: ['🌫️', 'Fog', 'Neblina'], 51: ['🌦️', 'Light drizzle', 'Garoa fraca'], 53: ['🌦️', 'Drizzle', 'Garoa'], 55: ['🌧️', 'Heavy drizzle', 'Garoa forte'],
    61: ['🌦️', 'Light rain', 'Chuva fraca'], 63: ['🌧️', 'Rain', 'Chuva'], 65: ['🌧️', 'Heavy rain', 'Chuva forte'], 80: ['🌦️', 'Showers', 'Pancadas de chuva'], 81: ['🌧️', 'Showers', 'Pancadas de chuva'],
    82: ['⛈️', 'Violent showers', 'Pancadas fortes'], 95: ['⛈️', 'Thunderstorm', 'Tempestade'], 96: ['⛈️', 'Storm with hail', 'Tempestade com granizo'], 99: ['⛈️', 'Storm with hail', 'Tempestade com granizo']
  };
  var wmo = function (c) { var w = WMO[c] || WMO[Math.floor(c / 10) * 10] || ['🌡️', '', '']; return {i: w[0], t: lang === 'pt' ? w[2] : w[1]}; };
  var wxEls = $$('[data-wx]');
  if (wxEls.length) {
    var URL_WX = 'https://api.open-meteo.com/v1/forecast?latitude=-27.4698&longitude=153.0251&current=temperature_2m,apparent_temperature,relative_humidity_2m,weather_code,wind_speed_10m&daily=weather_code,temperature_2m_max,temperature_2m_min,precipitation_probability_max,uv_index_max&timezone=Australia%2FBrisbane&forecast_days=7';
    var paintWx = function (d) {
      var c = d.current || {}, w = wmo(c.weather_code), dd = d.daily || {};
      var uv0 = dd.uv_index_max ? Math.round(dd.uv_index_max[0]) : null;
      var miniHtml = '<p class="wx-now"><span class="wx-i">' + w.i + '</span><b>' + Math.round(c.temperature_2m) + '°</b></p><p class="wg-sub">' + esc(w.t) + ' · ' + esc(L('feels')) + ' ' + Math.round(c.apparent_temperature) + '°' + (uv0 != null ? ' · ' + esc(L('uv')) + ' ' + uv0 : '') + '</p>';
      var days = (dd.time || []).map(function (t, i) {
        var dw = new Date(t + 'T12:00:00+10:00').toLocaleDateString(LOC, {weekday: 'short', timeZone: 'Australia/Brisbane'}), ww = wmo(dd.weather_code[i]);
        return '<li><span class="wx-d">' + esc(dw) + '</span><span class="wx-i">' + ww.i + '</span><b>' + Math.round(dd.temperature_2m_max[i]) + '°</b><span class="wx-lo">' + Math.round(dd.temperature_2m_min[i]) + '°</span><span class="wx-p">' + (dd.precipitation_probability_max[i] != null ? dd.precipitation_probability_max[i] + '%' : '') + '</span><span class="wx-uv">' + esc(L('uv')) + ' ' + Math.round(dd.uv_index_max[i]) + '</span></li>';
      }).join('');
      wxEls.forEach(function (el) {
        if (el.getAttribute('data-wx') === 'full') {
          el.innerHTML = '<div class="wx-full-now"><p class="wg-h">' + esc(L('weather_now')) + '</p>' + miniHtml + '<p class="wg-sub">' + esc(L('humidity')) + ' ' + c.relative_humidity_2m + '% · ' + esc(L('wind')) + ' ' + Math.round(c.wind_speed_10m) + ' km/h</p></div><div class="wx-week"><p class="wg-h">' + esc(L('forecast')) + '</p><ol>' + days + '</ol></div>';
        } else if (el.getAttribute('data-wx') === 'head') {
          el.title = w.t;
          el.innerHTML = '<span class="wx-i" aria-hidden="true">' + w.i + '</span><b>' + Math.round(c.temperature_2m) + '°</b>'
            + (dd.temperature_2m_max ? '<span class="hs-mx">↑' + Math.round(dd.temperature_2m_max[0]) + '°</span><span class="hs-mn">↓' + Math.round(dd.temperature_2m_min[0]) + '°</span>' : '');
        } else el.innerHTML = miniHtml;
      });
    };
    var cached = null;
    try { cached = JSON.parse(sessionStorage.getItem('bne-wx') || 'null'); } catch (e) {}
    if (cached && Date.now() - cached.t < 15 * 60e3) paintWx(cached.d);
    else fetch(URL_WX).then(function (r) { return r.json(); }).then(function (d) { try { sessionStorage.setItem('bne-wx', JSON.stringify({t: Date.now(), d: d})); } catch (e) {} paintWx(d); })
      .catch(function () { wxEls.forEach(function (el) { el.innerHTML = el.getAttribute('data-wx') === 'head' ? '–' : '<p class="wg-sub">' + esc(L('weather_off')) + '</p>'; }); });
  }

  /* strip: Australian dollar in US dollars (ECB reference rate via Frankfurter, working days only), kept for an hour */
  var fx = $('[data-fx]');
  if (fx) {
    var paintFx = function (j) {
      var ds = Object.keys(j.rates || {}).sort();
      if (!ds.length) return;
      var a = j.rates[ds[ds.length - 1]].USD, b = ds.length > 1 ? j.rates[ds[ds.length - 2]].USD : a, ch = $('[data-fx-c]', fx);
      $('[data-fx-v]', fx).textContent = 'US$ ' + a.toLocaleString(LOC, {minimumFractionDigits: 4, maximumFractionDigits: 4});
      ch.textContent = a > b ? '▲' : a < b ? '▼' : '';
      ch.className = a > b ? 'up' : a < b ? 'down' : '';
      fx.title = L('fx_name') + ' · ' + L('fx_src') + ', ' + fmtDate(ds[ds.length - 1], {day: 'numeric', month: 'short', year: 'numeric', timeZone: 'UTC'});
      fx.hidden = false;
    };
    var fxc = null;
    try { fxc = JSON.parse(sessionStorage.getItem('bne-fx') || 'null'); } catch (e) {}
    if (fxc && Date.now() - fxc.t < 60 * 60e3) paintFx(fxc.d);
    else fetch('https://api.frankfurter.dev/v1/' + addDays(bneToday(), -10) + '..?base=AUD&symbols=USD').then(function (r) { if (!r.ok) throw new Error(r.status); return r.json(); })
      .then(function (d) { try { sessionStorage.setItem('bne-fx', JSON.stringify({t: Date.now(), d: d})); } catch (e) {} paintFx(d); }).catch(function () {});
  }

  /* ---------- page tools: listen (speech synthesis) and share ---------- */
  (function () {
    var bar = $('[data-tools]');
    if (!bar) return;
    var lab = function (k) { return bar.getAttribute('data-l-' + k) || ''; };
    var shareBtn = $('[data-share]', bar);
    if (shareBtn) shareBtn.addEventListener('click', function () {
      var url = location.href.split('#')[0], title = D.title;
      var done = function () { var sp = $('span', shareBtn), t = sp.textContent; sp.textContent = lab('copied'); setTimeout(function () { sp.textContent = t; }, 1800); };
      if (navigator.share) navigator.share({title: title, url: url}).catch(function () {});
      else if (navigator.clipboard) navigator.clipboard.writeText(url).then(done, function () {});
    });
    var synth = window.speechSynthesis, listen = $('[data-listen]', bar), stop = $('[data-stop]', bar);
    if (!synth || !listen || typeof SpeechSynthesisUtterance === 'undefined') return;
    var SEL = '.page-head h1, .page-head .lede, .detail-main .body p, .detail-main .facts h2, .detail-main .facts li, .post-intro p, .pi h2, .pi p, ' +
              '.art-sec h2, .art-sec p, .art-sec li, .sub-about p, .tl-b h3, .tl-b p, .wrap.article p';
    var textOf = function () {
      var seen = [], out = [];
      $$(SEL).forEach(function (el) {
        if (el.closest('.sources, .src-d, .widgets, .page-tools, figure, nav')) return;
        if (seen.some(function (s) { return s.contains(el); })) return;
        seen.push(el);
        var t = (el.innerText || el.textContent || '').replace(/\s+/g, ' ').trim();
        if (t) out.push(t);
      });
      return out;
    };
    var parts = textOf();
    if (parts.join(' ').length < 280) return;  // lists and short pages: nothing worth reading aloud
    listen.hidden = false;
    var voiceLang = LOC;
    var pickVoice = function () {  // Brazilian Portuguese on PT pages (never a European Portuguese voice unless nothing else exists)
      var vs = synth.getVoices(), want = voiceLang.toLowerCase().replace('_', '-');
      var exact = vs.filter(function (v) { return v.lang.toLowerCase().replace('_', '-') === want; });
      if (lang === 'pt') {
        var br = exact.concat(vs.filter(function (v) { return /brasil|brazil/i.test(v.name); }));
        var best = br.filter(function (v) { return /google|natural|online/i.test(v.name); })[0] || br[0];
        if (best) return best;
        return vs.filter(function (v) { return v.lang.toLowerCase().indexOf('pt') === 0; })[0] || null;
      }
      var good = exact.filter(function (v) { return /google|natural|online/i.test(v.name); })[0];
      return good || exact[0] || vs.filter(function (v) { return v.lang.toLowerCase().indexOf('en') === 0; })[0] || null;
    };
    var voicesReady = function (cb) {  // Chrome loads voices asynchronously
      if (synth.getVoices().length) return cb();
      var done = false, go = function () { if (!done) { done = true; cb(); } };
      synth.addEventListener ? synth.addEventListener('voiceschanged', go, {once: true}) : (synth.onvoiceschanged = go);
      setTimeout(go, 1200);
    };
    var chunks = function () {  // short utterances: some browsers stop long ones after ~15 s
      var out = [];
      parts.forEach(function (p) {
        (p.match(/[^.!?…]+[.!?…]*["')\]]*\s*/g) || [p]).forEach(function (sn) {
          sn = sn.trim();
          if (!sn) return;
          if (out.length && (out[out.length - 1] + ' ' + sn).length < 220 && !/[.!?…]$/.test(out[out.length - 1])) out[out.length - 1] += ' ' + sn;
          else out.push(sn);
        });
      });
      return out;
    };
    var state = 'idle', label = $('span', listen);
    var set = function (st) {
      state = st;
      label.textContent = lab(st === 'playing' ? 'pause' : st === 'paused' ? 'resume' : 'listen');
      listen.classList.toggle('on', st !== 'idle');
      stop.hidden = st === 'idle';
    };
    var note = null;
    var start = function () {
      synth.cancel();
      var list = chunks(), v = pickVoice();
      if (lang === 'pt' && !(v && /^pt/i.test(v.lang))) {  // no Portuguese voice here: never read Portuguese with an English voice
        if (!note) { note = D.createElement('p'); note.className = 'tool-note'; note.setAttribute('role', 'status'); note.textContent = lab('novoice'); bar.appendChild(note); }
        note.hidden = false;
        return;
      }
      list.forEach(function (c, i) {
        var u = new SpeechSynthesisUtterance(c);
        u.lang = voiceLang; if (v) u.voice = v; u.rate = 1;
        if (i === list.length - 1) u.onend = function () { set('idle'); };
        u.onerror = function (e) { if (e.error !== 'interrupted' && e.error !== 'canceled') set('idle'); };
        synth.speak(u);
      });
      set('playing');
    };
    listen.addEventListener('click', function () {
      if (state === 'idle') voicesReady(start);
      else if (state === 'playing') { synth.pause(); set('paused'); }
      else { synth.resume(); set('playing'); }
    });
    stop.addEventListener('click', function () { synth.cancel(); set('idle'); });
    window.addEventListener('pagehide', function () { synth.cancel(); });
  })();
})();

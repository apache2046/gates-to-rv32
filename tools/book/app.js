/* SystemVerilog × RV32：页面行为。主题、目录、复制、自测、放大、波形光标、搜索、学习进度、交互部件。
   没有外部依赖，file:// 打开也能用。部件写在 src/widgets/<名字>.js：
     LAB_WIDGETS.名字 = function (el, args) { ... };   el 是空的容器，args 是书稿里写的参数；LAB.h 用来造节点。 */
(function () {
  'use strict';
  var root = document.documentElement, LAB = window.LAB = window.LAB || {};
  var store = {
    get: function (k, d) { try { var v = localStorage.getItem('svrv.' + k); return v === null ? d : v; } catch (e) { return d; } },
    set: function (k, v) { try { localStorage.setItem('svrv.' + k, v); } catch (e) { /* 私密模式下不保存 */ } }
  };
  LAB.store = store;
  var kept = true;                                    /* 浏览器让不让这一页存东西 */
  try { localStorage.setItem('svrv.try', '1'); localStorage.removeItem('svrv.try'); } catch (e) { kept = false; }
  function $(s, el) { return (el || document).querySelector(s); }
  function $$(s, el) { return Array.prototype.slice.call((el || document).querySelectorAll(s)); }
  LAB.$ = $; LAB.$$ = $$;
  /* LAB.h('div', {class: 'x', onclick: fn, text: '…'}, [子节点或字符串]) */
  LAB.h = function (tag, attrs, kids) {
    var svg = /^(svg|g|path|rect|circle|line|text|polyline|polygon|tspan)$/.test(tag);
    var el = svg ? document.createElementNS('http://www.w3.org/2000/svg', tag) : document.createElement(tag), k;
    for (k in attrs || {}) {
      if (k.slice(0, 2) === 'on') el.addEventListener(k.slice(2), attrs[k]);
      else if (k === 'text') el.textContent = attrs[k];
      else if (attrs[k] !== null && attrs[k] !== undefined) el.setAttribute(k, attrs[k]);
    }
    (kids || []).forEach(function (c) { if (c) el.appendChild(typeof c === 'string' ? document.createTextNode(c) : c); });
    return el;
  };
  var h = LAB.h;
  function setOf(key) { var o = {}; store.get(key, '').split(',').forEach(function (k) { if (k) o[k] = 1; }); return o; }
  LAB.done = setOf('done');

  function ready() {
    var page = document.body.getAttribute('data-page'), base = document.body.getAttribute('data-base') || '';

    /* 主题 */
    $('#theme-btn').addEventListener('click', function () {
      var t = root.getAttribute('data-theme') === 'dark' ? 'light' : 'dark';
      root.setAttribute('data-theme', t); store.set('theme', t);
    });
    $('#menu-btn').addEventListener('click', function () { document.body.classList.toggle('nav-open'); });

    /* 复制 */
    $$('.copy').forEach(function (b) {
      b.addEventListener('click', function () {
        var text = b.getAttribute('data-copy');
        if (text === null) {
          var pre = $('pre', b.closest('.code')).cloneNode(true);
          $$('.ln,.cm', pre).forEach(function (n) { n.remove(); });
          text = pre.textContent;
        }
        var old = b.textContent, done = function () { b.textContent = '已复制'; setTimeout(function () { b.textContent = old; }, 1200); };
        if (navigator.clipboard && navigator.clipboard.writeText) navigator.clipboard.writeText(text).then(done, fallback); else fallback();
        function fallback() { var ta = h('textarea'); ta.value = text; document.body.appendChild(ta); ta.select(); try { document.execCommand('copy'); } catch (e) { /* 忽略 */ } ta.remove(); done(); }
      });
    });

    /* 自测：选择题与填空题 */
    $$('.q').forEach(function (q) {
      $$('input[type=radio]', q).forEach(function (inp) {
        inp.addEventListener('change', function () {
          $$('label', q).forEach(function (l) { l.classList.remove('sel'); });
          inp.parentNode.classList.add('sel');
          q.classList.toggle('right', inp.value === '1'); q.classList.toggle('wrong', inp.value !== '1');
        });
      });
      var box = $('.fill', q);
      if (!box) return;
      var inp = $('input', box), norm = function (s) { return s.toLowerCase().replace(/[\s,，_]/g, '').replace(/[。．]$/, ''); };
      function judge() {
        if (!inp.value.trim()) return;
        var ok = inp.getAttribute('data-a').split('|').some(function (a) { return norm(a) === norm(inp.value); });
        q.classList.add('f'); q.classList.toggle('right', ok); q.classList.toggle('wrong', !ok);
      }
      $('button', box).addEventListener('click', judge);
      inp.addEventListener('keydown', function (e) { if (e.key === 'Enter') judge(); });
      inp.addEventListener('input', function () { q.classList.remove('right', 'wrong', 'told'); });
      $('.give', box).addEventListener('click', function () { q.classList.add('f', 'wrong', 'told'); q.classList.remove('right'); });
    });

    /* 复习卡片、学完自查 */
    $$('.card').forEach(function (c) { c.addEventListener('click', function () { c.classList.toggle('turn'); }); });
    var checks = setOf('check');
    $$('.selfcheck input').forEach(function (i) {
      var k = i.getAttribute('data-k'); i.checked = !!checks[k];
      i.addEventListener('change', function () { if (i.checked) checks[k] = 1; else delete checks[k]; store.set('check', Object.keys(checks).join(',')); });
    });

    /* 图放大 */
    var lb = h('div', { class: 'lightbox' }); document.body.appendChild(lb);
    lb.addEventListener('click', function () { lb.classList.remove('on'); lb.innerHTML = ''; });
    $$('.fig.zoomable .art').forEach(function (art) {
      art.addEventListener('click', function () {
        var g = $('svg,img', art); if (!g) return;
        var wrap = h('div', { class: art.parentNode.className.replace(/zoomable|wide|\bfig\b/g, '') }), c = g.cloneNode(true);
        if (c.tagName === 'svg') { c.removeAttribute('width'); c.removeAttribute('height'); } else c.removeAttribute('style');
        wrap.appendChild(c); lb.innerHTML = ''; lb.appendChild(wrap); lb.classList.add('on');
      });
    });

    /* 悬停提示：任何带 data-tip 的元素（数据图、术语） */
    var tip = h('div', { class: 'tipbox' }); document.body.appendChild(tip);
    function showTip(el, x, y) {
      tip.textContent = el.getAttribute('data-tip'); tip.style.display = 'block';
      var w = tip.offsetWidth, hh = tip.offsetHeight;
      tip.style.left = Math.max(6, Math.min(x - w / 2, innerWidth - w - 6)) + 'px';
      tip.style.top = (y - hh - 14 < 60 ? y + 20 : y - hh - 14) + 'px';
    }
    function hideTip() { tip.style.display = 'none'; }
    LAB.tip = showTip; LAB.untip = hideTip;
    document.addEventListener('mousemove', function (e) { var t = e.target.closest && e.target.closest('[data-tip]'); if (t) showTip(t, e.clientX, e.clientY); else if (tip.style.display === 'block') hideTip(); });
    document.addEventListener('focusin', function (e) { var t = e.target.closest('[data-tip]'); if (t) { var r = t.getBoundingClientRect(); showTip(t, r.left + r.width / 2, r.top); } });
    document.addEventListener('focusout', hideTip);

    /* 波形光标：鼠标放在波形上，显示那一刻每一行的值 */
    var wb = h('div', { class: 'wavebox' }); document.body.appendChild(wb);
    $$('.fig.wave[data-wave]').forEach(function (f) {
      var d, svg = $('svg', f), cur;
      svg.addEventListener('mousemove', function (e) {
        d = d || JSON.parse(f.getAttribute('data-wave'));
        var r = svg.getBoundingClientRect(), x = (e.clientX - r.left) * d.W / r.width;
        if (x < d.g || x > d.g + d.w) return leave();
        if (!cur) { cur = h('line', { class: 'w-cur', y1: d.t, y2: d.e }); svg.appendChild(cur); }
        cur.setAttribute('x1', x); cur.setAttribute('x2', x); cur.style.display = '';
        var t = d.a + (x - d.g) / d.w * (d.b - d.a), rows = d.r.map(function (row) {
          var v = ''; for (var i = 0; i < row.s.length && row.s[i][0] <= x + 0.05; i++) v = row.s[i][1];
          return '<tr><td>' + esc(row.n) + '</td><td>' + esc(v) + '</td></tr>';
        }).join('');
        wb.innerHTML = (d.u ? '<b>' + (Math.round(t * 10) / 10) + ' ' + d.u + '</b>' : '') + '<table>' + rows + '</table>';
        wb.style.display = 'block';
        wb.style.left = (e.clientX + 18 + wb.offsetWidth > innerWidth ? e.clientX - 18 - wb.offsetWidth : e.clientX + 18) + 'px';
        wb.style.top = Math.max(60, Math.min(e.clientY - wb.offsetHeight / 2, innerHeight - wb.offsetHeight - 8)) + 'px';
      });
      function leave() { wb.style.display = 'none'; if (cur) cur.style.display = 'none'; }
      svg.addEventListener('mouseleave', leave);
    });

    /* 阅读进度、本页目录高亮、侧栏定位 */
    var bar = $('.readbar'), links = $$('.rail a'), heads = links.map(function (a) { return document.getElementById(a.getAttribute('href').slice(1)); });
    function onScroll() {
      var max = root.scrollHeight - root.clientHeight, cur = -1;
      bar.style.width = (max > 0 ? root.scrollTop / max * 100 : 0) + '%';
      for (var i = 0; i < heads.length; i++) if (heads[i] && heads[i].getBoundingClientRect().top < 130) cur = i;
      links.forEach(function (a, i) { a.classList.toggle('on', i === cur); });
    }
    addEventListener('scroll', onScroll, { passive: true }); onScroll();
    var on = $('.side a.ch.on'), side = $('.side');
    if (on) side.scrollTop = Math.max(0, on.offsetTop - side.clientHeight / 2);

    /* 学习进度：网页里手动标记的，加上 tools/grade.py 写进 progress.js 的练习结果 */
    LAB.paint = function () {
      var P = window.LAB_PROGRESS || {};
      $$('[data-ch]').forEach(function (el) { el.classList.toggle('done', !!LAB.done[el.getAttribute('data-ch')]); });
      $$('[data-part]').forEach(function (el) {
        var all = $$('.ch:not(.off)', el.closest('details')), n = all.filter(function (a) { return LAB.done[a.getAttribute('data-ch')]; }).length;
        el.textContent = n ? n + '/' + all.length : '';
      });
      var btn = $('.done-btn');
      if (btn) { var d = !!LAB.done[btn.getAttribute('data-id')]; btn.setAttribute('aria-pressed', d ? 'true' : 'false'); $('span', btn).textContent = d ? '已学完' : '标记为已学完'; }
      $$('.st[data-ex]').forEach(function (s) { var r = P[s.getAttribute('data-ex')]; s.className = 'st' + (r === 'ok' ? ' ok' : ''); s.textContent = r === 'ok' ? '已通过' : r === 'bad' ? '还没通过' : '未做'; });
      document.dispatchEvent(new Event('lab-progress'));
    };
    var db = $('.done-btn');
    if (db) db.addEventListener('click', function () {
      var id = db.getAttribute('data-id');
      if (LAB.done[id]) delete LAB.done[id]; else LAB.done[id] = 1;
      store.set('done', Object.keys(LAB.done).join(',')); LAB.paint();
    });
    LAB.paint(); addEventListener('load', LAB.paint);
    if (db) store.set('last', page);                  /* 首页的“接着看”：只记章和项目，查一下附录、翻几张卡片不算 */
    if (!kept) $('.page').insertBefore(h('p', { class: 'nostore' }, ['这个浏览器不让本地的网页保存东西，学习进度、自查的勾和卡片换一页就没有了。', h('a', { href: base + 'guide.html#keep', text: '怎么办' })]), $('.page').firstChild);

    /* 全文搜索：第一次打开时才载入索引 */
    var finder = h('div', { class: 'finder' }, [h('div', { class: 'panel' }, [h('input', { type: 'text', placeholder: '搜概念、信号名、命令、报错信息……', spellcheck: 'false' }), h('div', { class: 'hits' })])]);
    document.body.appendChild(finder);
    var fin = $('input', finder), hits = $('.hits', finder), sel = 0, timer;
    function openFind() { finder.classList.add('on'); fin.focus(); fin.select(); if (!window.LAB_SEARCH) { hits.innerHTML = '<div class="none">正在载入索引……</div>'; var s = h('script', { src: base + 'search.js' }); s.onload = search; s.onerror = function () { hits.innerHTML = '<div class="none">没有找到 book/search.js</div>'; }; document.body.appendChild(s); } }
    function closeFind() { finder.classList.remove('on'); }
    function esc(s) { return String(s).replace(/&/g, '&amp;').replace(/</g, '&lt;').replace(/>/g, '&gt;'); }
    function search() {
      var words = fin.value.trim().toLowerCase().split(/\s+/).filter(Boolean), out = [];
      if (!words.length) { hits.innerHTML = '<div class="none">输入一个或几个词。空格隔开表示都要出现。</div>'; return; }
      (window.LAB_SEARCH || []).forEach(function (p, pi) {
        p.s.forEach(function (sec) {
          var title = (p.n + ' ' + p.t + ' ' + sec[1]).toLowerCase(), body = sec[2].toLowerCase(), score = 0;
          for (var i = 0; i < words.length; i++) { var inT = title.indexOf(words[i]) >= 0, at = body.indexOf(words[i]); if (!inT && at < 0) return; score += (inT ? 60 : 0) + (at >= 0 ? 10 + Math.min(12, body.split(words[i]).length) : 0); }
          out.push([score - pi * 0.01, p, sec]);
        });
      });
      out.sort(function (a, b) { return b[0] - a[0]; }); sel = 0;
      if (!out.length) { hits.innerHTML = '<div class="none">没有找到。换个说法，或者试试英文名。</div>'; return; }
      hits.innerHTML = out.slice(0, 40).map(function (r, i) {
        var p = r[1], s = r[2], at = Math.max(0, s[2].toLowerCase().indexOf(words[0]) - 28), txt = (at ? '…' : '') + s[2].slice(at, at + 120) + '…';
        words.forEach(function (w) { txt = mark(txt, w); });
        return '<a href="' + base + p.f + (s[0] ? '#' + s[0] : '') + '"' + (i ? '' : ' class="cur"') + '><small>' + esc((p.n ? p.n + '　' : '') + p.t) + '</small><b>' + esc(s[1] || '开头') + '</b><p>' + esc(txt).replace(/\u0001/g, '<mark>').replace(/\u0002/g, '</mark>') + '</p></a>';
      }).join('');
    }
    function mark(t, w) { var out = '', low = t.toLowerCase(), i = 0, j; while ((j = low.indexOf(w, i)) >= 0) { out += t.slice(i, j) + '\u0001' + t.slice(j, j + w.length) + '\u0002'; i = j + w.length; } return out + t.slice(i); }
    fin.addEventListener('input', function () { clearTimeout(timer); timer = setTimeout(search, 90); });
    finder.addEventListener('mousedown', function (e) { if (e.target === finder) closeFind(); });
    $('#find-btn').addEventListener('click', openFind);
    document.addEventListener('keydown', function (e) {
      var typing = /^(INPUT|TEXTAREA|SELECT)$/.test(e.target.tagName) || e.target.isContentEditable;
      if (e.key === 'Escape') { closeFind(); lb.click(); }
      else if (finder.classList.contains('on')) {
        var as = $$('a', hits);
        if ((e.key === 'ArrowDown' || e.key === 'ArrowUp') && as.length) { e.preventDefault(); as[sel] && as[sel].classList.remove('cur'); sel = (sel + (e.key === 'ArrowDown' ? 1 : as.length - 1)) % as.length; as[sel].classList.add('cur'); as[sel].scrollIntoView({ block: 'nearest' }); }
        else if (e.key === 'Enter' && as[sel]) location.href = as[sel].href;
      }
      else if (!typing && !e.metaKey && !e.ctrlKey && !e.altKey) {
        if (e.key === '/') { e.preventDefault(); openFind(); }
        else if (e.key === 'n' || e.key === 'p') { var a = $('.pager a[rel=' + (e.key === 'n' ? 'next' : 'prev') + ']'); if (a) location.href = a.href; }
      }
    });

    /* 交互部件 */
    var W = window.LAB_WIDGETS || {};
    $$('.s3[data-w]').forEach(function (el) {                     // 三维图：框里已经有图片，部件只往下添按钮
      try { W[el.getAttribute('data-w')](el, JSON.parse(el.getAttribute('data-args'))); } catch (e) { /* 没有按钮也能看图 */ }
    });
    $$('.widget[data-w]').forEach(function (el) {
      var fn = W[el.getAttribute('data-w')], box = $('.w-body', el), args = {};
      if (!fn) return;
      try { args = JSON.parse(el.getAttribute('data-args') || '{}'); } catch (e) { /* 用默认参数 */ }
      box.innerHTML = '';
      try { fn(box, args); } catch (e) { box.textContent = '部件加载失败：' + e.message; }
    });
  }
  if (document.readyState === 'loading') document.addEventListener('DOMContentLoaded', ready); else ready();
})();

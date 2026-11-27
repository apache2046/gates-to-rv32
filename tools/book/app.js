/* SystemVerilog × RV32 实验室 — 页面行为：主题、目录、复制、自测、放大、学习进度。 */
(function () {
  'use strict';
  var root = document.documentElement;
  var store = {
    get: function (k, d) { try { var v = localStorage.getItem('svlab.' + k); return v === null ? d : v; } catch (e) { return d; } },
    set: function (k, v) { try { localStorage.setItem('svlab.' + k, v); } catch (e) { /* 私密模式下不保存 */ } }
  };
  function $(sel, el) { return (el || document).querySelector(sel); }
  function $$(sel, el) { return Array.prototype.slice.call((el || document).querySelectorAll(sel)); }
  /* 交互部件共用的小工具：h('div', {class: 'x', onclick: fn}, [子节点或字符串]) */
  window.SVLAB_H = function h(tag, attrs, kids) {
    var el = document.createElement(tag), k;
    for (k in attrs || {}) {
      if (k.slice(0, 2) === 'on') el.addEventListener(k.slice(2), attrs[k]);
      else if (k === 'text') el.textContent = attrs[k];
      else el.setAttribute(k, attrs[k]);
    }
    (kids || []).forEach(function (c) { el.appendChild(typeof c === 'string' ? document.createTextNode(c) : c); });
    return el;
  };

  /* 主题 */
  function applyTheme(t) { root.setAttribute('data-theme', t); }
  var saved = store.get('theme', '');
  applyTheme(saved || (window.matchMedia && matchMedia('(prefers-color-scheme: dark)').matches ? 'dark' : 'light'));
  document.addEventListener('DOMContentLoaded', function () {
    var tb = $('#theme-btn');
    if (tb) tb.addEventListener('click', function () {
      var t = root.getAttribute('data-theme') === 'dark' ? 'light' : 'dark';
      applyTheme(t); store.set('theme', t);
    });
    var mb = $('#menu-btn');
    if (mb) mb.addEventListener('click', function () { document.body.classList.toggle('nav-open'); });
    $$('.side a').forEach(function (a) { a.addEventListener('click', function () { document.body.classList.remove('nav-open'); }); });

    /* 复制 */
    $$('.copy').forEach(function (b) {
      b.addEventListener('click', function () {
        var text = b.getAttribute('data-copy');
        if (text === null) {
          var pre = b.closest('.code').querySelector('pre').cloneNode(true);
          $$('.ln', pre).forEach(function (n) { n.remove(); });
          text = pre.textContent;
        }
        var done = function () { var old = b.textContent; b.textContent = '已复制'; setTimeout(function () { b.textContent = old; }, 1200); };
        if (navigator.clipboard && navigator.clipboard.writeText) navigator.clipboard.writeText(text).then(done, done);
        else { var ta = document.createElement('textarea'); ta.value = text; document.body.appendChild(ta); ta.select(); try { document.execCommand('copy'); } catch (e) {} ta.remove(); done(); }
      });
    });

    /* 自测 */
    $$('.q').forEach(function (q) {
      $$('input', q).forEach(function (inp) {
        inp.addEventListener('change', function () {
          $$('label', q).forEach(function (l) { l.classList.remove('sel'); });
          inp.parentNode.classList.add('sel');
          q.classList.toggle('right', inp.value === '1');
          q.classList.toggle('wrong', inp.value !== '1');
        });
      });
    });

    /* 图放大 */
    var lb = document.createElement('div');
    lb.className = 'lightbox';
    document.body.appendChild(lb);
    lb.addEventListener('click', function () { lb.classList.remove('on'); lb.innerHTML = ''; });
    document.addEventListener('keydown', function (e) { if (e.key === 'Escape') lb.click(); });
    $$('.fig.zoomable .art').forEach(function (art) {
      art.addEventListener('click', function () {
        var svg = $('svg', art);
        if (!svg) return;
        var wrap = document.createElement('div');
        wrap.className = art.parentNode.className.replace('zoomable', '').replace('wide', '');
        wrap.style.cssText = 'border:0;background:none;padding:0;margin:0';
        var c = svg.cloneNode(true);
        c.removeAttribute('width'); c.removeAttribute('height');
        wrap.appendChild(c); lb.innerHTML = ''; lb.appendChild(wrap); lb.classList.add('on');
      });
    });

    /* 数据图上的悬停提示：任何带 data-tip 的图形 */
    var tip = document.createElement('div');
    tip.className = 'tipbox';
    document.body.appendChild(tip);
    function showTip(el, x, y) {
      tip.textContent = el.getAttribute('data-tip');
      tip.style.display = 'block';
      var w = tip.offsetWidth;
      tip.style.left = Math.max(6, Math.min(x - w / 2, window.innerWidth - w - 6)) + 'px';
      tip.style.top = Math.max(6, y - 36) + 'px';
    }
    $$('[data-tip]').forEach(function (el) {
      el.addEventListener('mousemove', function (e) { showTip(el, e.clientX, e.clientY); });
      el.addEventListener('mouseleave', function () { tip.style.display = 'none'; });
      el.addEventListener('focus', function () { var r = el.getBoundingClientRect(); showTip(el, r.left + r.width / 2, r.top); });
      el.addEventListener('blur', function () { tip.style.display = 'none'; });
    });

    /* 阅读进度 + 目录高亮 */
    var bar = $('.readbar');
    var secLinks = $$('.side .secs a');
    var heads = secLinks.map(function (a) { return document.getElementById(a.getAttribute('href').slice(1)); });
    function onScroll() {
      var h = document.documentElement;
      var max = h.scrollHeight - h.clientHeight;
      if (bar) bar.style.width = (max > 0 ? (h.scrollTop / max) * 100 : 0) + '%';
      var cur = -1;
      for (var i = 0; i < heads.length; i++) if (heads[i] && heads[i].getBoundingClientRect().top < 120) cur = i;
      secLinks.forEach(function (a, i) { a.classList.toggle('on', i === cur); });
    }
    window.addEventListener('scroll', onScroll, { passive: true });
    onScroll();
    var on = $('.side a.ch.on');
    if (on && on.scrollIntoView) on.scrollIntoView({ block: 'center' });

    /* 学习进度 */
    var doneSet = {};
    store.get('done', '').split(',').forEach(function (k) { if (k) doneSet[k] = 1; });
    function paintDone() {
      $$('[data-ch]').forEach(function (el) { el.classList.toggle('done', !!doneSet[el.getAttribute('data-ch')]); });
      var btn = $('.done-btn');
      if (btn) {
        var d = !!doneSet[btn.getAttribute('data-id')];
        btn.setAttribute('aria-pressed', d ? 'true' : 'false');
        $('span', btn).textContent = d ? '本章已完成' : '标记本章已完成';
      }
      var cnt = $('#done-count');
      if (cnt) cnt.textContent = Object.keys(doneSet).length;
    }
    var db = $('.done-btn');
    if (db) db.addEventListener('click', function () {
      var id = db.getAttribute('data-id');
      if (doneSet[id]) delete doneSet[id]; else doneSet[id] = 1;
      store.set('done', Object.keys(doneSet).join(','));
      paintDone();
    });
    paintDone();

    /* 交互部件 */
    var W = window.SVLAB_WIDGETS || {};
    $$('.widget[data-w]').forEach(function (el) {
      var fn = W[el.getAttribute('data-w')];
      if (!fn) return;
      var args = {};
      try { args = JSON.parse(el.getAttribute('data-args') || '{}'); } catch (e) {}
      try { fn($('.w-body', el), args); } catch (e) { $('.w-body', el).textContent = '部件加载失败：' + e.message; }
    });
  });
})();

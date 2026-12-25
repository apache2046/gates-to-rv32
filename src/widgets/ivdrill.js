/* 每天五题：从页面上的题目（details.iv）里抽，答完标“答得上”或“不熟”，不熟的以后多抽。
   当天的五题由日期决定，刷新不会变；点“换五题”才换。记录存在浏览器里：
     svrv.iv      {题号: [1 不熟 | 2 答得上, 最后一次作答的日序号]}
     svrv.iv.day  {d: 日序号, r: 今天第几轮, g: 范围, h: 只抽高频, q: [题号…], done: {题号: 1 | 2}} */
(function () {
  'use strict';
  var SIZE = 5;

  /* 可重复的随机数（mulberry32）：同一个种子总是给出同一串 0 – 1 之间的数 */
  function rng(seed) {
    var s = seed >>> 0;
    return function () {
      s = (s + 0x6D2B79F5) >>> 0;
      var t = Math.imul(s ^ (s >>> 15), 1 | s);
      t = (t + Math.imul(t ^ (t >>> 7), 61 | t)) ^ t;
      return ((t ^ (t >>> 14)) >>> 0) / 4294967296;
    };
  }
  /* 每道题的份量：不熟 4，没答过 2，答得上 1；答得上而且是最近 7 天里答的，0.25 */
  function weight(rec, today) { return !rec ? 2 : rec[0] === 1 ? 4 : today - rec[1] < 7 ? 0.25 : 1; }
  /* 从 pool（题号数组）里按份量抽 n 道，不重复 */
  function pick(pool, state, today, seed, n) {
    var left = pool.slice(), out = [], rand = rng(seed);
    while (left.length && out.length < n) {
      var ws = left.map(function (q) { return weight(state[q], today); }), sum = ws.reduce(function (a, b) { return a + b; }, 0), x = rand() * sum, k = 0;
      while (k < left.length - 1 && x >= ws[k]) { x -= ws[k]; k++; }
      out.push(left.splice(k, 1)[0]);
    }
    return out;
  }

  function ivdrill(el) {
    var h = LAB.h, all = {}, groups = [], today = Math.floor((Date.now() - new Date().getTimezoneOffset() * 60000) / 86400000);
    LAB.$$('details.iv').forEach(function (d) {
      var n = +d.getAttribute('data-n'), g = d.getAttribute('data-g');
      if (!groups.some(function (x) { return x[0] === g; })) {
        var head = document.getElementById('g-' + g.toLowerCase());
        groups.push([g, head ? head.lastElementChild.textContent : g]);
      }
      all[n] = { n: n, g: g, hot: !!LAB.$('.hot', d), el: d, q: LAB.$('summary .t', d).innerHTML };
    });
    var ids = Object.keys(all).map(Number);
    function read(key) { try { return JSON.parse(LAB.store.get(key, '{}')) || {}; } catch (e) { return {}; } }
    var st = read('iv'), day = read('iv.day'), at = 0, shown = false;
    function save() { LAB.store.set('iv', JSON.stringify(st)); LAB.store.set('iv.day', JSON.stringify(day)); }
    function pool() {
      return ids.filter(function (q) { var x = all[q]; return (!day.g || (day.g === 'weak' ? st[q] && st[q][0] === 1 : x.g === day.g)) && (!day.h || x.hot); });
    }
    function draw(round) {
      day = { d: today, r: round, g: day.g || '', h: day.h ? 1 : 0, done: {} };
      day.q = pick(pool(), st, today, today * 131 + round * 7919 + (day.g ? day.g.charCodeAt(0) : 0) + (day.h ? 1000003 : 0), SIZE);
      at = 0; shown = false; save(); paint();
    }
    function next() { for (var k = 1; k <= day.q.length; k++) { var i = (at + k) % day.q.length; if (!day.done[day.q[i]]) { at = i; shown = false; return; } } at = day.q.length; }
    function rate(v) { var q = day.q[at]; st[q] = [v, today]; day.done[q] = v; save(); next(); paint(); face.focus({ preventScroll: true }); }

    var sel = h('select', { 'aria-label': '抽题范围', onchange: function () { day.g = sel.value; draw(day.r + 1); } });
    var hot = h('input', { type: 'checkbox', onchange: function () { day.h = hot.checked ? 1 : 0; draw(day.r + 1); } });
    var dots = h('div', { class: 'dots' }), face = h('div', { class: 'face', tabindex: '0' }), acts = h('div', { class: 'acts' }), foot = h('p', { class: 'hint' });
    var again = h('button', { class: 'b', type: 'button', text: '换五题', onclick: function () { draw(day.r + 1); } });
    var clear = h('button', { class: 'b', type: 'button', text: '清空记录', onclick: function () { if (confirm('清空全部题目的“答得上 / 不熟”记录？')) { st = {}; draw(1); } } });
    var box = h('div', { class: 'ivd' }, [
      h('div', { class: 'wrow' }, [h('label', {}, ['范围', sel]), h('label', { class: 'ck' }, [hot, '只抽高频']), again]),
      dots, face, acts, h('div', { class: 'wrow' }, [foot, clear])]);
    foot.style.marginRight = 'auto';
    el.appendChild(box);

    function options() {
      sel.innerHTML = '';
      var weak = ids.filter(function (q) { return st[q] && st[q][0] === 1; }).length;
      [['', '全部 ' + ids.length + ' 题']].concat(groups.map(function (g) { return g; }), [['weak', '只练不熟的（' + weak + '）']]).forEach(function (o) {
        var x = h('option', { value: o[0], text: o[1] }); if (o[0] === (day.g || '')) x.selected = true; sel.appendChild(x);
      });
      hot.checked = !!day.h;
    }
    function paint() {
      options();
      var good = 0, weak = 0;
      ids.forEach(function (q) { var s = st[q] ? st[q][0] : 0; all[q].el.classList.toggle('weak', s === 1); all[q].el.classList.toggle('good', s === 2); good += s === 2; weak += s === 1; });
      foot.textContent = '一共 ' + ids.length + ' 题：答得上 ' + good + '，不熟 ' + weak + '，还没抽到 ' + (ids.length - good - weak) + '。记录只存在这个浏览器里。';
      dots.innerHTML = ''; face.innerHTML = ''; acts.innerHTML = '';
      day.q.forEach(function (q, i) {
        dots.appendChild(h('button', { type: 'button', class: (day.done[q] === 2 ? 'good' : day.done[q] === 1 ? 'weak' : '') + (i === at ? ' cur' : ''), 'aria-label': '第 ' + (i + 1) + ' 题',
          text: day.done[q] === 2 ? '✓' : String(i + 1), onclick: function () { at = i; shown = !!day.done[q]; paint(); } }));
      });
      if (!day.q.length) { face.appendChild(h('p', { class: 'ask', text: '这个范围里现在没有题。' })); return; }
      if (at >= day.q.length) return summary();
      var it = all[day.q[at]], body = LAB.$('.in', it.el);
      face.appendChild(h('p', { class: 'from', text: '第 ' + it.n + ' 题 · ' + it.g + ' 组' + (it.hot ? ' · 高频' : '') }));
      var q = h('p', { class: 'ask' }); q.innerHTML = it.q; face.appendChild(q);
      if (shown) {
        var a = h('div', { class: 'a' }); a.innerHTML = body.innerHTML; face.appendChild(a);
        LAB.$$('[id]', a).forEach(function (x) { x.removeAttribute('id'); });
        acts.appendChild(h('button', { class: 'b no', type: 'button', text: '不熟，以后多抽（1）', onclick: function () { rate(1); } }));
        acts.appendChild(h('button', { class: 'b yes', type: 'button', text: '答得上（2）', onclick: function () { rate(2); } }));
      } else {
        acts.appendChild(h('button', { class: 'b primary', type: 'button', text: '写好了，看要点（空格）', onclick: show }));
        acts.appendChild(h('span', { class: 'hint', text: '先在纸上写，或者大声说一遍。' }));
      }
    }
    function show() { shown = true; paint(); }
    function summary() {
      var list = h('ul', { class: 'sum' }), n = 0;
      day.q.forEach(function (q) {
        var ok = day.done[q] === 2, a = h('a', { href: '#q-' + q }); n += ok;
        a.innerHTML = all[q].q;
        a.addEventListener('click', function () { all[q].el.open = true; });
        list.appendChild(h('li', {}, [h('b', { text: ok ? '✓ ' : '● ' }), a]));
      });
      face.appendChild(h('p', { class: 'ask', text: '这一轮答得上 ' + n + ' 题，不熟 ' + (day.q.length - n) + ' 题。' }));
      face.appendChild(list);
      acts.appendChild(h('button', { class: 'b primary', type: 'button', text: '再来五题', onclick: function () { draw(day.r + 1); } }));
      acts.appendChild(h('span', { class: 'hint', text: '不熟的，回到讲它的那一章再读一遍，明天多半还会见到它。' }));
    }
    /* 键盘：焦点在部件里时，空格看要点，1 / 2 打分 */
    box.addEventListener('keydown', function (e) {
      if (e.target !== face || at >= day.q.length) return;
      if (e.key === ' ' && !shown) { e.preventDefault(); show(); face.focus(); }
      else if (shown && (e.key === '1' || e.key === '2')) rate(+e.key);
    });

    var valid = day.d === today && Array.isArray(day.q) && day.q.length && day.q.every(function (q) { return all[q]; });
    if (!valid) draw(1);
    else { at = -1; next(); paint(); }
  }
  ivdrill.pick = pick;                       /* 给测试用 */
  ivdrill.weight = weight;
  LAB_WIDGETS.ivdrill = ivdrill;
})();

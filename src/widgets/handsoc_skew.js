// 七组触发器，各自几时收到时钟：拖一拖，看 setup 剩多少，hold 要补几个单元。算法和 asic/hand/soc/skew.py 的 judge 一样（widget_check.py 对过）。
// 数据 asic/hand/soc/data/skew.json：手工核里每两组触发器之间最长、最短的路，skew.py export 从摆好的版图里量出来的。
(function () {
  'use strict';
  var HOLD = [[0.052, 3], [0.105, 6], [0.135, 7], [0.34, 8], [9, 16]], T = 20, K = 2.75, SETUP = 0.40, GUARD = 0.22, KEEP = 0.10, SITE = 1.2512;
  function judge(d, s) {
    var w = null, into = {}, outof = {}, need = {}, cells = 0, sites = 0, by = {};
    function one(v, a, b) { if (!w || v < w[0]) w = [v, a, b]; if (into[b] === undefined || v < into[b]) into[b] = v; if (outof[a] === undefined || v < outof[a]) outof[a] = v; }
    Object.keys(d.max).forEach(function (k) { var p = k.split('>'); one(T + K * (s[p[1]] - s[p[0]]) - d.max[k] - SETUP, p[0], p[1]); });
    Object.keys(d.io).forEach(function (k) { var p = k.split('>'); one(d.io[k] + K * (p[0] === 'in' ? s[p[1]] - d.at[p[1]] : d.at[p[0]] - s[p[0]]), p[0], p[1]); });
    Object.keys(d.min).forEach(function (k) {
      var p = k.split('>');
      d.min[k].forEach(function (v) {
        var x = s[p[0]] - s[p[1]] + v - GUARD - d.half[p[0]] - d.half[p[1]], i = 0;
        if (x < KEEP) { while (KEEP - x > HOLD[i][0]) i++; cells++; sites += HOLD[i][1]; by[k] = (by[k] || 0) + 1; need[p[1]] = (need[p[1]] || 0) + 1; }
      });
    });
    return { setup: w[0], worst: [w[1], w[2]], cells: cells, area: sites * SITE, by: by, need: need, into: into, outof: outof, strobe: d.strobe + s.memwb - d.at.memwb };
  }
  window.LAB_WIDGETS = window.LAB_WIDGETS || {};
  window.LAB_WIDGETS.handsoc_skew = function (el) {
    var h = LAB.h, d = JSON.parse(document.getElementById('handsoc-skew').textContent), s = {}, rows = {}, LO = 0.35, HI = 1.1;
    var sign = function (v, n) { return (v < 0 ? '−' : '+') + Math.abs(v).toFixed(n); };
    function set(t) { d.order.forEach(function (g) { s[g] = t[g]; rows[g].r.value = t[g]; }); paint(); }
    var all = function (v) { var t = {}; d.order.forEach(function (g) { t[g] = v; }); return t; };
    var btn = function (t, f) { return h('button', { type: 'button', class: 'b', text: t, onclick: f }); };
    el.appendChild(h('div', { class: 'wrow' }, [btn('大家同时到', function () { set(all(0.55)); }), btn('版图里做到的', function () { set(d.at); }), btn('迎着数据走', function () { set({ pc: 0.67, ifid: 0.95, idex: 0.76, exmem: 0.59, memwb: 0.65, csr: 0.62, valid: 0.66 }); })]));
    var body = h('tbody', {});
    d.order.forEach(function (g) {
      var r = h('input', { type: 'range', min: LO, max: HI, step: 0.01, value: d.at[g], 'aria-label': d.name[g] + ' 的时钟几时到', style: 'width:100%;min-width:9em' });
      r.addEventListener('input', function () { s[g] = +r.value; paint(); });
      rows[g] = { r: r, at: h('td', { class: 'num' }), su: h('td', { class: 'num' }), ho: h('td', { class: 'num' }) };
      body.appendChild(h('tr', {}, [h('td', { text: d.name[g] + ' ' + d.count[g] + ' 个', style: 'white-space:nowrap' }), h('td', { style: 'width:38%' }, [r]), rows[g].at, rows[g].su, rows[g].ho]));
      s[g] = d.at[g];
    });
    el.appendChild(h('div', { class: 'tbl' }, [h('table', {}, [h('thead', {}, [h('tr', {}, ['触发器', '时钟早到 ← → 晚到', '几时到，ns', '数据进来，setup 剩', '进来的路，hold 要补'].map(function (t) { return h('th', { text: t }); }))]), body])]));
    var out = h('div', { class: 'readouts' }), note = h('div', { class: 'wnote', 'aria-live': 'polite', style: 'min-height:3.4em' });
    el.appendChild(out); el.appendChild(note);
    function paint() {
      var q = judge(d, s), book = judge(d, d.at);
      d.order.forEach(function (g) {
        var r = rows[g];
        r.at.textContent = s[g].toFixed(2);
        r.su.textContent = q.into[g] === undefined ? '—' : sign(q.into[g], 1);
        r.su.style.color = q.into[g] < 0 ? 'var(--hot)' : '';
        r.ho.textContent = (q.need[g] || 0) + ' 个';
      });
      out.textContent = '';
      [['setup 最少剩，最慢的 corner', sign(q.setup, 2) + ' ns', q.setup < 0], ['hold 要补，最快的 corner', q.cells + ' 个', false], ['补的单元占', Math.round(q.area) + ' µm²', false], ['寄存器堆的写脉冲还剩', sign(q.strobe, 2) + ' ns', q.strobe < 0]].forEach(function (x) {
        out.appendChild(h('div', { class: 'readout' }, [h('small', { text: x[0] }), h('b', { text: x[1], style: x[2] ? 'color:var(--hot)' : '' })]));
      });
      var top = Object.keys(q.by).sort(function (a, b) { return q.by[b] - q.by[a]; })[0], p = top ? top.split('>') : null;
      note.textContent = q.strobe < 0 ? 'MEM/WB 的时钟太早：写脉冲还没有关掉，写进寄存器堆的数据就换成了下一条指令的。补缓冲器救不了，要推着 32 根数据线一起晚。'
        : q.setup < 0 ? '来不及：最慢的一条路从' + d.name[q.worst[0]] + '到' + d.name[q.worst[1]] + '。让前面的早一点，或者让后面的晚一点。'
          : (q.area < book.area - 60 && q.setup > 2 ? '比版图里的省 ' + Math.round(book.area - q.area) + ' µm²。在这个只看一个 corner 的模型里是这样，做出来却没有省到，原因在下面。' : '最紧的 setup：' + d.name[q.worst[0]] + ' → ' + d.name[q.worst[1]] + '。') + (p ? '补得最多的是 ' + d.name[p[0]] + ' → ' + d.name[p[1]] + '，' + q.by[top] + ' 个。' : '');
    }
    paint();
  };
  window.LAB_WIDGETS.handsoc_skew.judge = judge;
})();

/* 握手操场：自己当上游和下游，中间可以换六种接法。
   计算都在 model 里，和 labs/stream 里的 halfbuf、hsreg、skid、regslice、fifo 逐周期对过。 */
window.LAB_WIDGETS.hsplay = function (el) {
  'use strict';
  var h = LAB.h, M = window.LAB_WIDGETS.hsplay.model;
  var kind = 'hsreg', s, up, want, rdy, next, got, hist, cyc;
  function reset() { s = M.init(); up = null; want = 1; rdy = 1; next = 1; got = []; hist = []; cyc = 0; take(); }
  function hex(v) { return v === null || v === undefined ? '' : (v < 16 ? '0' : '') + v.toString(16); }
  /* 上游手里空着、又想送，就拿出下一个数；手里有数就一直举着 */
  function take() { if (up === null && want) { up = next; next = next % 255 + 1; } }

  var segK = h('span', { class: 'seg' });
  Object.keys(M.KIND).forEach(function (k) {
    segK.appendChild(h('button', { type: 'button', text: M.KIND[k].name, 'data-m': k, onclick: function () { kind = k; reset(); paint(); } }));
  });
  var bW = h('button', { type: 'button', class: 'b', onclick: function () { if (!held()) { want = want ? 0 : 1; if (!want) { if (up !== null) { next = up; up = null; } } else take(); paint(); } } });
  var bR = h('button', { type: 'button', class: 'b', onclick: function () { rdy = rdy ? 0 : 1; paint(); } });
  var pic = h('div', { style: 'overflow-x:auto;margin:8px 0' }), note = h('div', { class: 'wnote', 'aria-live': 'polite' }), log = h('div', { class: 'tbl' });
  el.appendChild(h('div', { class: 'wrow' }, [h('label', {}, ['中间接的是', segK])]));
  el.appendChild(h('div', { class: 'wrow' }, [bW, bR,
    h('button', { type: 'button', class: 'b primary', text: '来一个时钟沿 ↑', onclick: function () { step(); paint(); } }),
    h('button', { type: 'button', class: 'b', text: '随机跑 20 个周期', onclick: auto }),
    h('button', { type: 'button', class: 'b', text: '重来', onclick: function () { reset(); paint(); } })]));
  el.appendChild(pic); el.appendChild(note); el.appendChild(log);

  /* 上个周期举着、没被收下：规矩不许撤回 */
  function held() { var e = hist[hist.length - 1]; return !!e && e.iv && !e.ir; }
  function step() {
    var iv = up !== null ? 1 : 0, c = M.comb(kind, s, iv, up, rdy);
    s = M.edge(kind, s, iv, up, rdy);
    cyc++;
    hist.push({ n: cyc, iv: iv, ir: c.ir, id: up, ov: c.ov, or: rdy, od: c.od });
    if (hist.length > 12) hist.shift();
    if (c.ov && rdy) got.push(c.od);
    if (iv && c.ir) up = null;
    take();
  }
  function auto() {
    for (var i = 0; i < 20; i++) {
      rdy = Math.random() < 0.6 ? 1 : 0;
      if (up === null) { want = Math.random() < 0.7 ? 1 : 0; take(); }
      step();
    }
    paint();
  }

  function svg(tag, a) { return h(tag, a); }
  function paint() {
    var iv = up !== null ? 1 : 0, c = M.comb(kind, s, iv, up, rdy), cap = M.KIND[kind].cap;
    Array.prototype.forEach.call(segK.children, function (b) { b.className = b.getAttribute('data-m') === kind ? 'on' : ''; });
    bW.textContent = held() ? '上游：必须一直举着' : (want ? '上游：有数要送' : '上游：没有数');
    bW.disabled = held();
    bR.textContent = rdy ? '下游：收得下' : '下游：不收';
    /* 图：上游、中间的格子、下游，两组握手线 */
    var W = 760, g = svg('svg', { viewBox: '0 0 ' + W + ' 150', width: W, height: 150, role: 'img', 'aria-label': '上游、缓冲、下游和两组握手线' });
    function box(x, w, cls, t, v) {
      g.appendChild(svg('rect', { x: x, y: 34, width: w, height: 84, rx: 9, class: cls, 'stroke-width': 1.4 }));
      g.appendChild(svg('text', { x: x + w / 2, y: 54, 'text-anchor': 'middle', 'font-size': 13, 'font-weight': 650, class: 'f-ink', text: t }));
      if (v !== null) g.appendChild(svg('text', { x: x + w / 2, y: 92, 'text-anchor': 'middle', 'font-size': 20, 'font-weight': 700, class: 'f-ink mono', text: v }));
    }
    function wire(x1, x2, y, on, t, back) {
      var col = on ? 'var(--data)' : 'var(--ink3)';
      g.appendChild(svg('line', { x1: x1, y1: y, x2: x2, y2: y, stroke: col, 'stroke-width': on ? 3 : 1.6 }));
      var a = back ? x1 : x2, d = back ? 8 : -8;
      g.appendChild(svg('path', { d: 'M' + a + ',' + y + ' l' + d + ',-5 v10 z', fill: col }));
      g.appendChild(svg('text', { x: (x1 + x2) / 2, y: y - 8, 'text-anchor': 'middle', 'font-size': 12, class: on ? 't-data mono' : 'f-ink2 mono', 'font-weight': on ? 700 : 400, text: t }));
    }
    box(10, 120, 'f-comb', '上游手里', iv ? hex(up) : '空');
    box(630, 120, 'f-mem', '下游收到', got.length + ' 个');
    g.appendChild(svg('rect', { x: 265, y: 34, width: 230, height: 84, rx: 9, class: 'f-io', 'stroke-width': 1.4 }));
    g.appendChild(svg('text', { x: 380, y: 54, 'text-anchor': 'middle', 'font-size': 13, 'font-weight': 650, class: 'f-ink', text: M.KIND[kind].long }));
    for (var i = 0; i < cap; i++) {
      /* 右边是先出去的 */
      var x = 380 + cap * 25 - 25 - i * 50, v = s.q[i];
      g.appendChild(svg('rect', { x: x - 21, y: 68, width: 42, height: 34, rx: 5, class: v === undefined ? 'f-io' : 'f-seq', 'stroke-width': 1.3 }));
      if (v !== undefined) g.appendChild(svg('text', { x: x, y: 90, 'text-anchor': 'middle', 'font-size': 15, 'font-weight': 700, class: 'f-ink mono', text: hex(v) }));
    }
    if (!cap) g.appendChild(svg('text', { x: 380, y: 92, 'text-anchor': 'middle', 'font-size': 13, class: 'f-ink2', text: '三根线直接连着' }));
    wire(130, 265, 62, iv, 'valid = ' + iv); wire(130, 265, 100, c.ir, 'ready = ' + c.ir, true);
    wire(495, 630, 62, c.ov, 'valid = ' + c.ov); wire(495, 630, 100, rdy, 'ready = ' + rdy, true);
    function verdict(x, a, b) {
      var ok = a && b;
      g.appendChild(svg('text', { x: x, y: 138, 'text-anchor': 'middle', 'font-size': 12.5, 'font-weight': 650, class: ok ? 't-mem' : 'f-ink2', text: ok ? '这个沿会传一个' : '这个沿不传' }));
    }
    verdict(197, iv, c.ir); verdict(562, c.ov, rdy);
    pic.textContent = ''; pic.appendChild(g);

    var t = '第 ' + (cyc + 1) + ' 个周期。';
    if (held()) t += '上游的 ' + hex(up) + ' 上个周期没有被收下，按规矩要原样举着。';
    else if (iv && !c.ir) t += '上游有数，中间这一段不收。';
    else if (c.ov && !rdy) t += '下游不收，' + hex(c.od) + ' 停在出口上等。';
    else t += '改一改两头，看线上怎样变，再来一个时钟沿。';
    if (cyc) t += '　到现在 ' + cyc + ' 个周期，下游收到 ' + got.length + ' 个。';
    note.textContent = t;

    log.textContent = '';
    if (!hist.length) { log.style.display = 'none'; return; }
    log.style.display = '';
    var tb = h('table'), head = h('tr', {}, [h('th', { text: '周期' })]), body = h('tbody');
    hist.forEach(function (e) { head.appendChild(h('th', { class: 'c', text: String(e.n) })); });
    tb.appendChild(h('thead', {}, [head]));
    [['入口 valid', 'iv'], ['入口 ready', 'ir'], ['入口过去的数', 'in'], ['出口 valid', 'ov'], ['出口 ready', 'or'], ['出口过去的数', 'out']].forEach(function (r) {
      var tr = h('tr', {}, [h('td', { text: r[0] })]);
      hist.forEach(function (e) {
        var v = r[1] === 'in' ? (e.iv && e.ir ? hex(e.id) : '') : r[1] === 'out' ? (e.ov && e.or ? hex(e.od) : '') : String(e[r[1]]);
        var hot = (r[1] === 'in' || r[1] === 'out') && v !== '';
        tr.appendChild(h('td', { class: 'c' }, v === '' ? [] : [hot ? h('code', { text: v, style: 'background:var(--mem-bg)' }) : h('span', { text: v, style: v === '0' ? 'color:var(--ink3)' : '' })]));
      });
      body.appendChild(tr);
    });
    tb.appendChild(body); log.appendChild(tb);
  }
  reset(); paint();
};
window.LAB_WIDGETS.hsplay.model = {
  KIND: {
    wire: { name: '直接相连', long: '没有缓冲', cap: 0 }, halfbuf: { name: 'halfbuf', long: 'halfbuf', cap: 1 }, hsreg: { name: 'hsreg', long: 'hsreg', cap: 1 },
    skid: { name: 'skid', long: 'skid', cap: 1 }, regslice: { name: 'regslice', long: 'regslice', cap: 2 }, fifo: { name: 'FIFO 4', long: 'fifo，深度 4', cap: 4 }
  },
  /* q[0] 是最先出去的那个 */
  init: function () { return { q: [] }; },
  comb: function (k, s, iv, id, or) {
    var n = s.q.length, head = n ? s.q[0] : null;
    if (k === 'wire') return { ir: or, ov: iv, od: iv ? id : null };
    if (k === 'halfbuf') return { ir: n === 0 ? 1 : 0, ov: n ? 1 : 0, od: head };
    if (k === 'hsreg') return { ir: n === 0 || or ? 1 : 0, ov: n ? 1 : 0, od: head };
    if (k === 'skid') return { ir: n === 0 ? 1 : 0, ov: n || iv ? 1 : 0, od: n ? head : (iv ? id : null) };
    if (k === 'regslice') return { ir: n < 2 ? 1 : 0, ov: n ? 1 : 0, od: head };
    return { ir: n < 4 ? 1 : 0, ov: n ? 1 : 0, od: head };
  },
  edge: function (k, s, iv, id, or) {
    var c = this.comb(k, s, iv, id, or), q = s.q.slice(), push = iv && c.ir, pop = c.ov && or, thru = pop && !q.length;
    if (pop && q.length) q.shift();
    if (push && !thru && k !== 'wire') q.push(id);
    return { q: q };
  }
};

/* 四家抢一个出口：固定优先级和 round-robin，一个周期一个周期地看 mask 怎样变。
   计算都在 model 里，和 labs/stream 里的 arb_fixed、arb_rr 逐周期对过。 */
window.LAB_WIDGETS.arbplay = function (el) {
  'use strict';
  var h = LAB.h, M = window.LAB_WIDGETS.arbplay.model;
  var rr = 1, s, req, rdy, cnt, hist, cyc;
  function reset() { s = M.init(); req = 15; rdy = 1; cnt = [0, 0, 0, 0]; hist = []; cyc = 0; }

  var seg = h('span', { class: 'seg' });
  [[0, '固定优先级'], [1, 'round-robin']].forEach(function (m) {
    seg.appendChild(h('button', { type: 'button', text: m[1], 'data-m': m[0], onclick: function () { rr = m[0]; reset(); paint(); } }));
  });
  var cells = h('div', { class: 'bitrow', role: 'group', 'aria-label': '谁有数要送，点一下切换' });
  var bR = h('button', { type: 'button', class: 'b', onclick: function () { rdy = rdy ? 0 : 1; paint(); } });
  var tab = h('div', { class: 'tbl' }), note = h('div', { class: 'wnote', 'aria-live': 'polite' }), log = h('div', { class: 'tbl' });
  el.appendChild(h('div', { class: 'wrow' }, [h('label', {}, ['规则', seg]), h('span', { class: 'hint', text: '谁有数要送：' }), cells]));
  el.appendChild(h('div', { class: 'wrow' }, [bR,
    h('button', { type: 'button', class: 'b primary', text: '来一个时钟沿 ↑', onclick: function () { step(); paint(); } }),
    h('button', { type: 'button', class: 'b', text: '连走 20 个周期', onclick: function () { for (var i = 0; i < 20; i++) step(); paint(); } }),
    h('button', { type: 'button', class: 'b', text: '重来', onclick: function () { reset(); paint(); } })]));
  el.appendChild(tab); el.appendChild(note); el.appendChild(log);

  function step() {
    var c = M.comb(rr, s, req);
    cyc++;
    hist.push({ n: cyc, g: c.grant, go: c.grant && rdy });
    if (hist.length > 16) hist.shift();
    if (c.grant && rdy) cnt[M.index(c.grant)]++;
    s = M.edge(rr, s, req, rdy);
  }
  function row(name, v, hot, say) {
    var tr = h('tr', {}, [h('td', {}, [h('code', { text: name })])]);
    for (var i = 3; i >= 0; i--) {
      var b = v >> i & 1;
      tr.appendChild(h('td', { class: 'c' }, [h('code', { text: String(b), style: b ? 'font-weight:700;background:var(' + (hot ? '--gold-bg' : '--mem-bg') + ')' : 'color:var(--ink3)' })]));
    }
    tr.appendChild(h('td', { text: say }));
    return tr;
  }
  function paint() {
    var c = M.comb(rr, s, req);
    Array.prototype.forEach.call(seg.children, function (b) { b.className = +b.getAttribute('data-m') === rr ? 'on' : ''; });
    cells.textContent = '';
    for (var i = 3; i >= 0; i--) (function (i) {
      var on = req >> i & 1, stuck = s.locked && s.gq >> i & 1;
      cells.appendChild(h('span', { class: 'bitcell' }, [h('button', { type: 'button', class: 'bitbtn' + (on ? ' on' : ''), text: String(on), 'aria-pressed': on ? 'true' : 'false', 'aria-label': i + ' 号' + (on ? '有' : '没有') + '数要送',
        disabled: stuck ? 'disabled' : null, onclick: function () { req ^= 1 << i; paint(); } }), h('small', { text: i + ' 号' })]));
    })(i);
    bR.textContent = rdy ? '出口：收得下' : '出口：不收';
    tab.textContent = '';
    var body = h('tbody');
    body.appendChild(row('in_valid', req, false, '谁有数要送'));
    if (rr) {
      body.appendChild(row('mask', s.mask, false, cyc && s.mask !== 0 ? '上一次中选的和它前面的都盖住了' : '全盖住了：从 0 号重新开始找'));
      body.appendChild(row('later', c.later, false, 'in_valid & mask，先在这里面找'));
    }
    body.appendChild(row('grant', c.grant, true, s.locked ? '锁着：上个周期选了它，还没有收下' : !c.grant ? '没有人要送' : rr && !c.later ? 'later 是空的，从头找最小的编号' : '编号最小的那一个'));
    var t = h('table');
    t.appendChild(h('thead', {}, [h('tr', {}, ['', '3', '2', '1', '0', ''].map(function (x, k) { return h('th', { class: k && k < 5 ? 'c' : null, text: x }); }))]));
    t.appendChild(body); tab.appendChild(t);
    note.textContent = cyc ? '到现在 ' + cyc + ' 个周期，0 – 3 号各走了 ' + cnt.join('、') + ' 个。' + (!rr && cnt[0] > 8 && cnt[3] === 0 && req >> 3 & 1 ? '3 号一直举着 valid，一次也没有轮到：这叫饿死。' : '')
      : '四家都有数要送。先猜一猜接下来几个周期各选谁，再来时钟沿。';
    log.textContent = '';
    if (!hist.length) { log.style.display = 'none'; return; }
    log.style.display = '';
    var lt = h('table'), hr = h('tr', {}, [h('th', { text: '周期' })]), dr = h('tr', {}, [h('td', { text: '选了谁' })]);
    hist.forEach(function (e) {
      hr.appendChild(h('th', { class: 'c', text: String(e.n) }));
      dr.appendChild(h('td', { class: 'c' }, [h('span', { text: e.g ? String(M.index(e.g)) : '—', style: e.go ? 'font-weight:700' : 'color:var(--ink3)' })]));
    });
    lt.appendChild(h('thead', {}, [hr])); lt.appendChild(h('tbody', {}, [dr])); log.appendChild(lt);
  }
  reset(); paint();
};
window.LAB_WIDGETS.arbplay.model = {
  init: function () { return { mask: 0, locked: 0, gq: 0 }; },
  low: function (x) { return x & -x; },
  index: function (g) { return g === 1 ? 0 : g === 2 ? 1 : g === 4 ? 2 : 3; },
  comb: function (rr, s, req) {
    var later = rr ? req & s.mask : 0, pick = later ? this.low(later) : this.low(req);
    return { later: later, grant: s.locked ? s.gq : pick };
  },
  edge: function (rr, s, req, rdy) {
    var c = this.comb(rr, s, req), ov = req ? 1 : 0;
    return { mask: rr && ov && rdy ? ~(c.grant | (c.grant - 1)) & 15 : s.mask, locked: ov && !rdy ? 1 : 0, gq: c.grant };
  }
};

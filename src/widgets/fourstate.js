/* 四种取值的运算表：a、b、s 各取 0 / 1 / x / z，先猜每个式子的结果，再点开。
   答案不是在网页里算的，是 Icarus 把 64 种组合全部仿真一遍得到的（labs/bits 的 make table4），构建时嵌进页面。 */
window.LAB_WIDGETS.fourstate = function (el) {
  var h = LAB.h, src = document.getElementById('data-table4'), T = JSON.parse(src.textContent), V = ['0', '1', 'x', 'z'];
  var ROWS = [
    ['a & b', 0, '有一个 0，结果就是 0，另一个不用看。没有 0，又有说不清的，结果就说不清。'],
    ['a | b', 1, '有一个 1，结果就是 1，另一个不用看。没有 1，又有说不清的，结果就说不清。'],
    ['a ^ b', 2, '两个都要看。有一个说不清，结果就说不清。'],
    ['~a', 3, '取反。z 也没法取反，进了门就变成 x。'],
    ['a && b', 4, '一位的时候和 & 一样。位数多了就不同，后面讲。'],
    ['a || b', 5, '一位的时候和 | 一样。'],
    ['a == b', 6, '有一个说不清，“相等吗”这个问题就答不上来，得到 x。'],
    ['a === b', 7, '把 x 和 z 当成普通的记号，一样就是 1，不一样就是 0，从不含糊。'],
    ['s ? a : b', 8, 's 说不清时，两路一样就是那个值，两路不同才是 x。'],
    ['if (a == b)', 9, '走进 if 记 1，走进 else 记 0。条件是 x 时走 else，一声不响。']
  ];
  var st = { a: '0', b: 'x', s: 'x' }, open = {}, all = false, cur = 0;

  el.appendChild(h('style', { text:
    '.fs-main{display:grid;grid-template-columns:minmax(0,1fr) 236px;gap:6px 28px;align-items:start}.fs .wtable{margin:4px 0;font-size:14px}.fs .wtable td{padding:3px 10px 3px 4px}' +
    '.fs tr{cursor:pointer}.fs tr.on td{background:var(--gold-bg)}.fs .vchip{height:25px;min-width:29px;font-size:14px}.fs .vchip.q{color:var(--ink3);background:var(--paper2);border-color:var(--line);border-style:dashed}' +
    '.fs-map{border-collapse:separate;border-spacing:3px;font:700 14px var(--mono);margin:2px auto}.fs-map th{color:var(--ink2);font-weight:700;width:30px;height:26px;text-align:center}.fs-map td{padding:0}.fs-map .vchip{height:32px;width:38px;padding:0}.fs-map .cur .vchip{outline:3px solid var(--accent);outline-offset:1px}' +
    '@media (max-width:760px){.fs-main{grid-template-columns:minmax(0,1fr)}}' }));
  var box = h('div', { class: 'fs' }), segs = ['a', 'b', 's'].map(function (k) {
    var s = h('span', { class: 'seg', role: 'group', 'aria-label': k + ' 的值' });
    V.forEach(function (v) { s.appendChild(h('button', { type: 'button', 'data-v': v, text: v, onclick: function () { st[k] = v; open = {}; paint(); } })); });
    s.key = k; return s;
  });
  var allBox = h('input', { type: 'checkbox', onchange: function () { all = allBox.checked; paint(); } });
  box.appendChild(h('div', { class: 'wrow' }, segs.map(function (s) { return h('label', null, [s.key, s]); }).concat([h('label', null, [allBox, '全部揭开'])])));
  var body = h('tbody'), side = h('div'), msg = h('div', { class: 'wnote', 'aria-live': 'polite', style: 'min-height:3.4em' });
  ROWS.forEach(function (r, i) {
    body.appendChild(h('tr', { 'data-i': i, tabindex: 0, onclick: function () { cur = i; open[i] = 1; paint(); }, onkeydown: function (e) { if (e.key === 'Enter' || e.key === ' ') { e.preventDefault(); cur = i; open[i] = 1; paint(); } } },
      [h('td', null, [h('code', { text: r[0] })]), h('td', null, [h('span', { class: 'vchip' })])]));
  });
  box.appendChild(h('div', { class: 'fs-main' }, [h('div', null, [h('table', { class: 'wtable' }, [body]), msg]), side]));
  box.appendChild(h('div', { class: 'hint', text: '先在心里说出答案，再点问号。答案来自 Icarus 对 64 种组合的仿真。' }));
  el.appendChild(box);

  function get(i, a, b, s) { return T[a + b + s][ROWS[i][1]]; }
  function paint() {
    segs.forEach(function (s) { LAB.$$('button', s).forEach(function (b) { var on = b.getAttribute('data-v') === st[s.key]; b.className = on ? 'on' : ''; b.setAttribute('aria-pressed', on); }); });
    LAB.$$('tr', body).forEach(function (tr) {
      var i = +tr.getAttribute('data-i'), c = tr.querySelector('.vchip'), v = get(i, st.a, st.b, st.s), seen = all || open[i];
      c.textContent = seen ? v : '?'; c.className = 'vchip ' + (seen ? 'v' + v : 'q'); tr.className = i === cur && seen ? 'on' : '';
    });
    var seen = all || open[cur], r = ROWS[cur];
    msg.textContent = seen ? r[0] + '：' + r[2] : '选好 a、b、s，再点一行。';
    side.innerHTML = '';
    if (!seen) return;
    var one = cur === 3, t = h('table', { class: 'fs-map' }), top = h('tr', null, [h('th')]);
    V.forEach(function (b) { if (!one || b === V[0]) top.appendChild(h('th', { text: one ? '' : b })); });
    t.appendChild(top);
    V.forEach(function (a) {
      var tr = h('tr', null, [h('th', { text: a })]);
      V.forEach(function (b) {
        if (one && b !== V[0]) return;
        var v = get(cur, a, b, st.s);
        tr.appendChild(h('td', { class: a === st.a && (one || b === st.b) ? 'cur' : '' }, [h('span', { class: 'vchip v' + v, text: v })]));
      });
      t.appendChild(tr);
    });
    side.appendChild(h('div', { style: 'text-align:center;font:600 13px var(--font);color:var(--ink2)', text: r[0] + (cur === 8 ? '（s = ' + st.s + '）' : '') + (one ? '' : '：竖着是 a，横着是 b') }));
    side.appendChild(t);
  }
  paint();
};

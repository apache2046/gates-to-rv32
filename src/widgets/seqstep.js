/* 一个周期一个周期地看乘法、除法、开方：同一个骨架，换三种操作。
   参数：op=mul|div|sqrt  a=  b=  k=一开始先走几步。
   算法和 labs/fsmd 的 mulseq.sv（N = 8）、divseq.sv（N = 8）、isqrt.sv（N = 16）逐周期相同，和 RTL 的打印对照过。 */
LAB.seqsteps = function (op, a, b) {
  // 返回每个时钟沿之后寄存器的样子；第 0 行是刚收下操作数。did 是走到这一行时做了什么
  var rows = [], i, sh, fits, t;
  if (op === 'mul') {
    var acc = 0, mc = a, mp = b;
    rows.push({ acc: acc, mcand: mc, mplier: mp });
    for (i = 0; i < 8; i++) {
      t = mp & 1 ? { bit: 1, from: acc, add: mc } : { bit: 0 };
      if (mp & 1) acc = (acc + mc) & 0xffff;
      mc = (mc << 1) & 0xffff; mp >>= 1;
      rows.push({ acc: acc, mcand: mc, mplier: mp, did: t });
    }
  } else if (op === 'div') {
    var rem = 0, quo = a;
    rows.push({ rem: rem, quo: quo });
    for (i = 0; i < 8; i++) {
      sh = rem * 2 + (quo >> 7); fits = sh >= b ? 1 : 0;
      rem = (fits ? sh - b : sh) & 0xff; quo = ((quo << 1) & 0xff) | fits;
      rows.push({ rem: rem, quo: quo, did: { bit: fits, sh: sh, sub: b } });
    }
  } else {
    var r = 0, root = 0, rad = a, trial;
    rows.push({ rem: r, root: root, rad: rad });
    for (i = 0; i < 8; i++) {
      sh = r * 4 + (rad >> 14); trial = root * 4 + 1; fits = sh >= trial ? 1 : 0;
      r = fits ? sh - trial : sh; root = ((root << 1) & 0xff) | fits; rad = (rad << 2) & 0xffff;
      rows.push({ rem: r, root: root, rad: rad, did: { bit: fits, sh: sh, sub: trial } });
    }
  }
  return rows;
};
window.LAB_WIDGETS.seqstep = function (el, args) {
  'use strict';
  var h = LAB.h, OPS = { mul: '乘法 a × b', div: '除法 a ÷ b', sqrt: '开方 √a' };
  var REG = {                                          // 每种操作显示哪些寄存器：名字、位数、含义
    mul: [['mplier', 8, '乘数，右移'], ['mcand', 16, '被乘数，左移'], ['acc', 16, '加到现在的和']],
    div: [['rem', 8, '余数'], ['quo', 8, '没用过的被除数 | 商']],
    sqrt: [['rad', 16, '没用过的被开方数'], ['rem', 9, '余数'], ['root', 8, '根']]
  };
  var DEF = { mul: [13, 11], div: [200, 7], sqrt: [2027, 0] }, op = OPS[args.op] ? args.op : 'mul', k = 0, rows = [];
  var seg = h('span', { class: 'seg', role: 'group', 'aria-label': '选一种操作' }, Object.keys(OPS).map(function (o) {
    return h('button', { type: 'button', 'data-o': o, text: OPS[o], style: 'font-family:var(--font)', onclick: function () { op = o; A.value = DEF[o][0]; B.value = DEF[o][1]; k = 0; paint(); } });
  }));
  var A = h('input', { type: 'number', min: '0', style: 'width:92px', 'aria-label': 'a', value: args.a || DEF[op][0] });
  var B = h('input', { type: 'number', min: '0', max: '255', style: 'width:78px', 'aria-label': 'b', value: args.b || DEF[op][1] }), lb = h('label', {}, ['b', B]);
  function btn(t, fn, cls) { return h('button', { type: 'button', class: 'b' + (cls || ''), text: t, onclick: fn }); }
  var back = btn('◀ 退一个周期', function () { k--; paint(); }), fwd = btn('过一个周期 ▶', function () { k++; paint(); }, ' primary');
  var end = btn('走到底', function () { k = 8; paint(); }), zero = btn('重来', function () { k = 0; paint(); });
  var pic = h('div', { style: 'display:grid;gap:9px;margin:12px 0 4px;overflow-x:auto' }), say = h('div', { 'aria-live': 'polite', style: 'padding:8px 14px;border-radius:9px;background:var(--accent-bg);font-size:14.8px;min-height:2.9em' });
  var hist = h('div', { style: 'overflow-x:auto' });
  function bin(v, n) { var s = v.toString(2); while (s.length < n) s = '0' + s; return s; }
  function role(name, i, w) {                          // 第 i 位（从左数）用什么颜色
    if (op === 'mul' && name === 'mplier') return i === w - 1 && k < 8 ? 'ctl' : i < k ? '' : 'io';
    if (op === 'div' && name === 'quo') return i < 8 - k ? (i === 0 ? 'ctl' : 'io') : 'mem';
    if (op === 'sqrt' && name === 'rad') return i < 2 && k < 8 ? 'ctl' : i < 16 - 2 * k ? 'io' : '';
    if (op === 'sqrt' && name === 'root') return i >= 8 - k ? 'mem' : '';
    return 'seq';
  }
  function bits(name, w, v) {
    return h('span', { style: 'display:inline-flex;gap:2px' }, bin(v, w).split('').map(function (c, i) {
      var r = role(name, i, w);
      return h('span', { text: c, style: 'width:21px;height:27px;border-radius:4px;display:grid;place-items:center;font:700 14px var(--mono);border:1.3px solid ' + (r ? 'var(--' + r + ');background:var(--' + r + '-bg)' : 'var(--line);color:var(--ink3)') });
    }));
  }
  function did(r, n) {
    if (!r.did) return op === 'mul' ? '收下 a 和 b，和清零。' : op === 'div' ? '收下 a 和 b，余数清零。被除数放在 quo 里。' : '收下 a，余数和根都清零。';
    var d = r.did;
    if (op === 'mul') return d.bit ? '乘数的最低位是 1：和 ← ' + d.from + ' + ' + d.add + ' = ' + r.acc + '。然后被乘数左移、乘数右移。' : '乘数的最低位是 0：和不变。被乘数左移、乘数右移。';
    var what = op === 'div' ? '接上被除数的下一位，得 ' : '接上下面两位，得 ', sub = op === 'div' ? '除数 ' + d.sub : '4 × 根 + 1 = ' + d.sub;
    return what + d.sh + '；试着减去' + (op === 'div' ? '' : ' ') + sub + '：' + (d.bit ? '够减，余 ' + r.rem + '，这一位是 1。' : '不够减，余数还是 ' + r.rem + '，这一位是 0。');
  }
  function paint() {
    var a = Math.floor(+A.value), b = Math.floor(+B.value), top = op === 'sqrt' ? 65535 : 255;
    LAB.$$('button', seg).forEach(function (x) { var on = x.getAttribute('data-o') === op; x.className = on ? 'on' : ''; x.setAttribute('aria-pressed', on); });
    lb.style.display = op === 'sqrt' ? 'none' : ''; A.max = top;
    pic.textContent = ''; hist.textContent = '';
    if (!(a >= 0 && a <= top && (op === 'sqrt' || (b >= 0 && b <= 255)))) { say.textContent = '填 0 到 ' + top + ' 的整数。'; return; }
    k = Math.max(0, Math.min(8, k));
    rows = LAB.seqsteps(op, a, b);
    var r = rows[k];
    REG[op].forEach(function (g) {
      pic.appendChild(h('div', { style: 'display:grid;grid-template-columns:64px max-content 1fr;gap:12px;align-items:center' }, [h('b', { text: g[0], style: 'font:700 13.5px var(--mono);text-align:right' }), bits(g[0], g[1], r[g[0]]),
        h('span', { style: 'font-size:13.5px;color:var(--ink2);white-space:nowrap' }, [h('b', { text: op === 'div' && g[0] === 'quo' && k < 8 ? '' : '= ' + r[g[0]] + '　', style: 'font-family:var(--mono);color:var(--ink)' }), g[2]])]));
    });
    var fin = k === 8 ? (op === 'mul' ? ' 八位都处理完了：' + a + ' × ' + b + ' = ' + r.acc + '。' : op === 'div' ? (b ? ' 八位都处理完了：' + a + ' ÷ ' + b + ' = ' + r.quo + ' 余 ' + r.rem + '。' : ' 除数是 0，每一步都“够减”：商全是 1，余数等于被除数。') : ' 八步做完了：√' + a + ' = ' + r.root + ' 余 ' + r.rem + '，' + r.root + '² + ' + r.rem + ' = ' + a + '。') : '';
    say.textContent = (k ? '第 ' + k + ' 个周期：' : '') + did(r, k) + fin;
    back.disabled = zero.disabled = k === 0; fwd.disabled = end.disabled = k === 8;
    var names = REG[op].map(function (g) { return g[0]; });
    hist.appendChild(h('table', { class: 'wtable', style: 'width:auto' }, [h('tr', {}, ['周期'].concat(names, op === 'mul' ? '这一位' : '够减吗').map(function (n) { return h('th', { text: n, style: 'padding-right:26px' }); }))].concat(rows.slice(0, k + 1).map(function (x, i) {
      return h('tr', { style: i === k ? 'background:var(--accent-bg)' : '' }, [String(i)].concat(names.map(function (n) { return op === 'div' && n === 'quo' ? bin(x.quo, 8) : String(x[n]); }), !x.did ? '' : op === 'mul' ? String(x.did.bit) : x.did.bit ? '够，1' : '不够，0').map(function (c) {
        return h('td', { text: c, style: 'font:600 13px var(--mono);padding:3px 26px 3px 4px' });
      }));
    }))));
  }
  el.appendChild(h('div', { class: 'wrow' }, [seg, h('label', {}, ['a', A]), lb]));
  el.appendChild(h('div', { class: 'wrow' }, [zero, back, fwd, end]));
  el.appendChild(pic); el.appendChild(say); el.appendChild(hist);
  [A, B].forEach(function (x) { x.addEventListener('input', function () { k = 0; paint(); }); });
  k = +(args.k || 0);
  paint();
};

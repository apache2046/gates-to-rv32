/* 小 FPGA：fpga/mini 里那块 16 个单元的 FPGA，在网页里照样子重做一遍。位流是 pack.py 真的打出来的，
   每一个配置位都能翻，翻完立刻重跑。结构和 mini_cell.sv、mini_fpga.sv 一一对应。 */
window.LAB_WIDGETS.minifpga = function (el) {
  'use strict';
  var h = LAB.h, DATA = JSON.parse(document.getElementById('fpga-mini').textContent), N = 16, CELL = 37, T = 32;
  var cur = 'cnt4', cfg = [], orig = [], pick = 0;
  /* 每种电路的输入怎样喂：周期 t 时 8 个输入脚的值；num = 把哪几个输出脚合成一个数来看 */
  var STIM = {
    cnt4: { f: function (t) { return [t < 1 ? 1 : 0, t % 13 === 7 ? 0 : 1, t > 20 ? 1 : 0, 0, 0, 0, 0, 0]; }, ins: ['复位', '使能', '倒数'] },
    seq101: { f: function (t) { return [t < 1 ? 1 : 0, +'10110101001011010101101001011010'[t], 0, 0, 0, 0, 0, 0]; }, ins: ['复位', '串行输入'] },
    add3: { f: function (t) { var a = t % 8, b = (t * 3 + 1) % 8; return [a & 1, a >> 1 & 1, a >> 2 & 1, b & 1, b >> 1 & 1, b >> 2 & 1, 0, 0]; }, ins: ['a0', 'a1', 'a2', 'b0', 'b1', 'b2'] }
  };
  function num(c, at, n) { var v = 0; for (var i = 0; i < n; i++) v |= c[at + i] << i; return v; }
  /* 跑 T 个周期，返回每个周期的输出脚；组合环在 40 轮之内停不下来就当它在振荡 */
  function run(c) {
    var q = new Array(N).fill(0), out = [], wild = false;
    for (var t = 0; t < T; t++) {
      var net = new Array(32).fill(0), pin = STIM[cur].f(t), i, k, lut = new Array(N), round, moved = true;
      for (i = 0; i < 8; i++) net[16 + i] = pin[i];
      for (i = 0; i < N; i++) if (c[i * CELL + 16]) net[i] = q[i];
      for (round = 0; moved && round < 40; round++) {
        moved = false;
        for (i = 0; i < N; i++) {
          var idx = 0;
          for (k = 0; k < 4; k++) idx |= net[num(c, i * CELL + 17 + 5 * k, 5)] << k;
          lut[i] = c[i * CELL + idx];
          if (!c[i * CELL + 16] && net[i] !== lut[i]) { net[i] = lut[i]; moved = true; }
        }
      }
      if (moved) wild = true;
      out.push([0, 1, 2, 3, 4, 5, 6, 7].map(function (p) { return net[num(c, N * CELL + 5 * p, 5)]; }));
      q = lut.slice();
    }
    return { out: out, wild: wild };
  }
  function label(s) { return s < 16 ? '单元 ' + s : s < 24 ? '输入脚 ' + (s - 16) : '0'; }

  var seg = h('span', { class: 'seg' });
  Object.keys(DATA).forEach(function (k) { seg.appendChild(h('button', { type: 'button', text: DATA[k].name, 'data-m': k, onclick: function () { load(k); } })); });
  var back = h('button', { type: 'button', class: 'b', text: '恢复位流', onclick: function () { load(cur); } });
  var rnd = h('button', { type: 'button', class: 'b', text: '随便翻一位', onclick: function () { var i = Math.floor(Math.random() * 632); flip(i); pick = Math.min(15, Math.floor(i / CELL)); paint(); } });
  var strip = h('div', { style: 'display:flex;flex-wrap:wrap;gap:6px;margin:10px 0' }), one = h('div', {}), wave = h('div', { style: 'overflow-x:auto;margin-top:10px' });
  var note = h('div', { class: 'wnote', 'aria-live': 'polite' });
  el.appendChild(h('div', { class: 'wrow' }, [seg, back, rnd]));
  el.appendChild(strip); el.appendChild(one); el.appendChild(wave); el.appendChild(note);

  function load(k) { cur = k; orig = DATA[k].bits.split('').map(Number); cfg = orig.slice(); pick = 0; paint(); }
  function flip(i) { cfg[i] ^= 1; }
  function bit(i, name) {
    return h('button', { type: 'button', class: 'bitbtn' + (cfg[i] ? ' on' : ''), title: '第 ' + i + ' 位：' + name, 'aria-pressed': cfg[i] ? 'true' : 'false', text: String(cfg[i]),
      style: 'width:32px;min-width:0;height:32px;padding:0;font-size:15px;font-family:var(--mono,monospace)' + (cfg[i] !== orig[i] ? ';outline:2px solid var(--hot)' : ''), onclick: function () { flip(i); paint(i); } });
  }
  function paint(focus) {
    Array.prototype.forEach.call(seg.children, function (b) { b.className = b.getAttribute('data-m') === cur ? 'on' : ''; });
    strip.textContent = '';
    for (var i = 0; i < N; i++) (function (i) {
      var part = cfg.slice(i * CELL, (i + 1) * CELL), used = part.some(function (b, k) { return b && k < 17; }), ch = part.some(function (b, k) { return b !== orig[i * CELL + k]; });
      strip.appendChild(h('button', { type: 'button', class: 'b', 'aria-pressed': i === pick ? 'true' : 'false', text: (used ? '单元 ' : '空 ') + i, onclick: function () { pick = i; paint(); },
        style: (i === pick ? 'background:var(--comb);color:#fff;' : used ? '' : 'opacity:.55;') + (ch ? 'outline:2px solid var(--hot)' : '') }));
    })(i);
    one.textContent = '';
    var base = pick * CELL, tt = h('div', { style: 'display:flex;flex-wrap:wrap;gap:4px;align-items:center' }, [h('span', { style: 'min-width:9em', text: '真值表，第 15 – 0 格' })]);
    for (var k = 15; k >= 0; k--) tt.appendChild(bit(base + k, '真值表第 ' + k + ' 格'));
    one.appendChild(tt);
    var ff = h('div', { style: 'display:flex;flex-wrap:wrap;gap:4px 14px;align-items:center;margin-top:8px' }, [h('span', { style: 'display:inline-flex;gap:6px;align-items:center' }, [h('span', { text: '经过触发器' }), bit(base + 16, '1 = 结果经过触发器')])]);
    for (var p = 0; p < 4; p++) {
      var at = base + 17 + 5 * p, box = h('span', { style: 'display:inline-flex;gap:3px;align-items:center' }, [h('span', { text: '输入 ' + p + ' 接 ' + label(num(cfg, at, 5)) + '：' })]);
      for (k = 4; k >= 0; k--) box.appendChild(bit(at + k, '输入 ' + p + ' 的选择位'));
      ff.appendChild(box);
    }
    one.appendChild(ff);
    /* 波形：输入脚、输出脚；和原来的位流比，不一样的周期涂红 */
    var good = run(orig), now = run(cfg), rows = STIM[cur].ins.map(function (n, i) { return [n, function (t) { return STIM[cur].f(t)[i]; }, null]; });
    var used2 = [0, 1, 2, 3, 4, 5, 6, 7].filter(function (p) { return num(orig, N * CELL + 5 * p, 5) !== 24 || now.out.some(function (o) { return o[p]; }); });
    used2.forEach(function (p) { rows.push(['输出 ' + p, function (t) { return now.out[t][p]; }, function (t) { return good.out[t][p]; }]); });
    var cw = 22, rh = 24, lw = 76, W = lw + T * cw + 6, H = rows.length * rh + 8, svg = h('svg', { viewBox: '0 0 ' + W + ' ' + H, width: W, height: H, role: 'img', 'aria-label': '32 个周期的输入和输出' }), bad = 0;
    for (var t = 0; t < T; t++) if (used2.some(function (p) { return now.out[t][p] !== good.out[t][p]; })) {
      bad++;
      svg.appendChild(h('rect', { x: lw + t * cw, y: 0, width: cw, height: H, class: 'f-hot', 'stroke-width': 0, style: 'stroke:none' }));
    }
    rows.forEach(function (r, i) {
      var y = i * rh + 6, d = '', pv = -1;
      svg.appendChild(h('text', { x: lw - 8, y: y + 13, 'text-anchor': 'end', 'font-size': 12.5, class: 'f-ink', text: r[0] }));
      for (var t = 0; t < T; t++) { var v = r[1](t), yy = y + (v ? 1 : 15); d += (pv < 0 ? 'M' : 'L') + (lw + t * cw) + ',' + yy + ' L' + (lw + (t + 1) * cw) + ',' + yy; pv = v; }
      svg.appendChild(h('path', { d: d, class: 'b-none ' + (r[2] ? 's-data' : 's-io'), 'stroke-width': 1.8 }));
    });
    wave.textContent = ''; wave.appendChild(svg);
    var diff = cfg.reduce(function (s, b, i) { return s + (b !== orig[i]); }, 0);
    note.textContent = diff === 0 ? '这是工具打包出来的位流，一位没有改。点上面的任何一位，把它翻过来试试。'
      : '改了 ' + diff + ' 位；' + (now.wild ? '有几个单元首尾相接成了环，停不下来。' : bad ? '32 个周期里有 ' + bad + ' 个周期的输出变了（红色）。' : '这 32 个周期里，输出一点没变。');
    if (typeof focus === 'number') { var b = one.querySelector('[title^="第 ' + focus + ' 位"]'); if (b) b.focus(); }
  }
  load('cnt4');
};

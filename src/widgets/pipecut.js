/* 一条由八块逻辑串成的路，点块与块之间的缝就插一级寄存器。
   看最长的一段怎样决定周期，单独一组和吞吐各怎么变，寄存器多花多少；再和“同样刀数里最好的切法”比。 */
(function () {
  'use strict';
  // 每块：名字、延迟（ns）；GAPS[i] 是第 i 块和第 i+1 块之间有几根线，插一级寄存器就要这么多只触发器
  var BLOCKS = [['取数', 2.0], ['相减', 2.5], ['乘法上', 4.0], ['乘法下', 3.5], ['相加', 3.0], ['移位', 1.5], ['舍入', 2.0], ['饱和', 1.0]];
  var GAPS = [32, 17, 58, 34, 36, 20, 18], OVER = 1.0;                      // OVER = t_cq + t_su，每一段都要付一次
  var M = {
    BLOCKS: BLOCKS, GAPS: GAPS, OVER: OVER,
    /* cuts：长度 7 的 0 / 1 数组 */
    calc: function (cuts) {
      var segs = [], cur = 0, ffs = 0, i, longest;
      for (i = 0; i < BLOCKS.length; i++) {
        cur += BLOCKS[i][1];
        if (i === BLOCKS.length - 1 || cuts[i]) { segs.push(cur); cur = 0; }
        if (i < GAPS.length && cuts[i]) ffs += GAPS[i];
      }
      longest = Math.max.apply(null, segs);
      // ns：从第一级寄存器走到最后一级，段数 × T，怎么切都不会比不切短。lat：再加上输入被第一级收下的那个周期
      return { segs: segs, longest: longest, T: longest + OVER, f: 1000 / (longest + OVER), n: segs.length, ns: segs.length * (longest + OVER), lat: segs.length + 1, ffs: ffs };
    },
    /* k 刀的所有切法里，周期最短的；周期一样时取触发器最少的 */
    best: function (k) {
      var b = null, m, i, cuts, n, c;
      for (m = 0; m < 1 << GAPS.length; m++) {
        cuts = []; n = 0;
        for (i = 0; i < GAPS.length; i++) { cuts.push((m >> i) & 1); n += (m >> i) & 1; }
        if (n !== k) continue;
        c = M.calc(cuts); c.cuts = cuts;
        if (!b || c.T < b.T - 1e-9 || (Math.abs(c.T - b.T) < 1e-9 && c.ffs < b.ffs)) b = c;
      }
      return b;
    }
  };

  function pipecut(el) {
    var h = window.LAB.h, cuts = [0, 0, 0, 0, 0, 0, 0], showBest = false;
    var W = 840, L = 14, UNIT = (W - 2 * L - 7 * 16) / 19.5;                // 19.5 = 全部延迟之和，缝宽 16
    var pic = h('div'), tab = h('div', { 'aria-live': 'polite' });
    var bClear = h('button', { type: 'button', class: 'b', text: '全部拿掉', onclick: function () { cuts = cuts.map(function () { return 0; }); showBest = false; paint(); } });
    var bBest = h('button', { type: 'button', class: 'b', text: '看同样刀数里最好的切法', onclick: function () { showBest = true; cuts = M.best(count()).cuts.slice(); paint(); } });
    function count() { return cuts.reduce(function (a, b) { return a + b; }, 0); }
    function txt(x, y, s, o) { o = o || {}; return h('text', { x: x, y: y, 'font-size': o.size || 12.5, 'text-anchor': o.anchor || 'middle', fill: 'var(--' + (o.c || 'ink') + ')', 'font-weight': o.w || 600, 'font-family': o.mono ? 'var(--mono)' : 'var(--font)', text: s }); }
    function toggle(i) { cuts[i] ^= 1; showBest = false; paint(i); }

    function paint(focus) {
      var c = M.calc(cuts), k = count(), b = M.best(k), kids = [], x = L, segStart = L, s = 0, i, w, gap, on;
      for (i = 0; i < BLOCKS.length; i++) {
        w = BLOCKS[i][1] * UNIT;
        kids.push(h('rect', { x: x, y: 40, width: w, height: 48, rx: 6, fill: 'var(--comb-bg)', stroke: 'var(--comb)', 'stroke-width': 1.4 }));
        if (w > 34) { kids.push(txt(x + w / 2, 60, BLOCKS[i][0])); kids.push(txt(x + w / 2, 78, BLOCKS[i][1].toFixed(1), { size: 11.5, c: 'ink2', mono: true })); }
        else { kids.push(txt(x + w / 2, 32, BLOCKS[i][0], { size: 11.5 })); kids.push(txt(x + w / 2, 68, BLOCKS[i][1].toFixed(1), { size: 10.5, c: 'ink2', mono: true })); }
        x += w;
        if (i === BLOCKS.length - 1 || cuts[i]) {
          var hot = Math.abs(c.segs[s] - c.longest) < 1e-9, col = hot ? 'hot' : 'io';
          kids.push(h('path', { d: 'M' + segStart + ',100 v8 H' + x + ' v-8', fill: 'none', stroke: 'var(--' + col + ')', 'stroke-width': hot ? 2 : 1.3 }));
          if (x - segStart > 46) kids.push(txt((segStart + x) / 2, 126, c.segs[s].toFixed(1) + (hot && x - segStart > 90 ? ' ns，最长' : ' ns'), { c: col, w: hot ? 750 : 600 }));
          else kids.push(txt((segStart + x) / 2, 126, c.segs[s].toFixed(1), { c: col, w: hot ? 750 : 600, size: 11.5 }));
          s++; segStart = x + 16;
        }
        if (i < GAPS.length) {
          on = cuts[i];
          gap = h('g', { role: 'button', tabindex: 0, 'data-gap': i, 'aria-pressed': on ? 'true' : 'false', 'aria-label': BLOCKS[i][0] + '和' + BLOCKS[i + 1][0] + '之间' + (on ? '有寄存器，点一下拿掉' : '没有寄存器，点一下插入'), style: 'cursor:pointer' }, [
            h('rect', { x: x - 1, y: 14, width: 18, height: 84, fill: 'transparent' }),
            on ? h('rect', { x: x + 3, y: 34, width: 10, height: 60, rx: 2.5, fill: 'var(--seq)', stroke: 'var(--seq)' })
               : h('line', { x1: x + 8, x2: x + 8, y1: 40, y2: 88, stroke: 'var(--ink3)', 'stroke-width': 1.6, 'stroke-dasharray': '4 4' }),
            txt(x + 8, 24, on ? '−' : '+', { c: on ? 'seq' : 'ink3', w: 750, size: 14 })]);
          (function (n, g) { g.addEventListener('click', function () { toggle(n); }); g.addEventListener('keydown', function (e) { if (e.key === 'Enter' || e.key === ' ') { e.preventDefault(); toggle(n); } }); })(i, gap);
          kids.push(gap);
        }
        x += 16;
      }
      pic.innerHTML = '';
      pic.appendChild(h('svg', { viewBox: '0 0 ' + W + ' 134', width: '100%' }, kids));
      if (focus !== undefined) { var g = pic.querySelector('[data-gap="' + focus + '"]'); if (g) g.focus(); }

      var good = c.T <= b.T + 1e-9;
      function row(name, val, why) { return h('tr', {}, [h('td', { text: name }), h('td', { style: 'font:650 14px var(--mono);white-space:nowrap', text: val }), h('td', { style: 'color:var(--ink2)', text: why })]); }
      tab.innerHTML = '';
      tab.appendChild(h('table', { class: 'wtable' }, [
        row('最短的周期', c.T.toFixed(1) + ' ns', '最长的一段 ' + c.longest.toFixed(1) + ' + t_cq 和 t_su 一共 1.0'),
        row('最高频率，也是吞吐', c.f.toFixed(1) + ' MHz', '每个周期进一组、出一组，每秒 ' + c.f.toFixed(1) + ' 百万组'),
        row('单独一组穿过去', c.n + ' × ' + c.T.toFixed(1) + ' = ' + c.ns.toFixed(1) + ' ns', (k ? '不切的时候是 ' + M.calc([0, 0, 0, 0, 0, 0, 0]).ns.toFixed(1) + ' ns。' : '') + '算上输入那一级，latency 是 ' + c.lat + ' 个周期'),
        row('插进去的触发器', c.ffs + ' 只', '切口上有几根线，就要几只')
      ]));
      tab.appendChild(h('div', { class: 'hint', style: 'margin-top:8px;color:var(--ink2)', text: k === 0 ? '点虚线插入寄存器。先试试：只许切一刀，切在哪里最快？'
        : good ? (showBest ? '这就是 ' : '不能再快了：') + k + ' 刀最高 ' + b.f.toFixed(1) + ' MHz。' + (c.longest < 4.001 ? '最长的一段只剩“乘法上”这一块，4.0 ns。它自己不拆开，再多切几刀也没有用。' : '')
        : k + ' 刀最高能到 ' + b.f.toFixed(1) + ' MHz，你现在是 ' + c.f.toFixed(1) + '。红色的那一段决定周期，先对它下手。' }));
      bBest.disabled = k === 0 || k === 7;
    }
    el.appendChild(pic); el.appendChild(tab);
    el.appendChild(h('div', { class: 'wrow', style: 'margin-top:8px' }, [bBest, bClear]));
    paint();
  }
  pipecut.model = M;
  window.LAB_WIDGETS.pipecut = pipecut;
})();

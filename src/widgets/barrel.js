/* barrel：8 位桶形移位器，一层一层地看每一位走到哪里。
   计算放在 LAB.barrelTrace 里，和画图分开，方便用 node 单独核对。 */
(function () {
  /* 返回每一排的内容：rows[r][k] = { v: 0/1, from: 上一排的第几格（-1 表示补进来的） }；k = 0 是最高位 */
  LAB.barrelTrace = function (d, n, mode) {
    var rows = [], cur = [], k, j;
    for (k = 0; k < 8; k++) cur.push({ v: d >> (7 - k) & 1, from: -2 });
    rows.push({ kind: 'in', c: cur });
    function flip(kind) { var p = cur; cur = p.map(function (_, i) { return { v: p[7 - i].v, from: 7 - i }; }); rows.push({ kind: kind, c: cur }); }
    if (mode === 'sll') flip('rev');
    var fill = mode === 'sra' ? d >> 7 & 1 : 0;
    for (j = 0; j < 3; j++) {
      var s = 1 << j, on = n >> j & 1, p = cur;
      cur = p.map(function (_, i) {
        if (!on) return { v: p[i].v, from: i };
        if (i >= s) return { v: p[i - s].v, from: i - s };
        if (mode === 'ror') return { v: p[i - s + 8].v, from: i - s + 8, wrap: true };
        return { v: fill, from: -1 };
      });
      rows.push({ kind: 'layer', bit: j, step: s, on: on, c: cur });
    }
    if (mode === 'sll') flip('back');
    return { rows: rows, y: cur.reduce(function (a, c) { return a * 2 + c.v; }, 0) };
  };

  window.LAB_WIDGETS.barrel = function (el) {
    var h = LAB.h, st = { d: 0xB6, n: 5, mode: 'srl', pick: -1 };
    var MODES = [['sll', '左移 <<'], ['srl', '逻辑右移 >>'], ['sra', '算术右移 >>>'], ['ror', '循环右移']];
    var CW = 46, X0 = 214, RH = 62, CH = 28;
    function bin(v) { return ('0000000' + v.toString(2)).slice(-8); }
    function sgn(v) { return v > 127 ? v - 256 : v; }
    function num(v) { return String(v).replace('-', '−'); }

    var bits = h('div', { class: 'bitrow' }), segN = h('div', { class: 'seg', role: 'group', 'aria-label': '移几位' }), segM = h('div', { class: 'seg', role: 'group', 'aria-label': '哪种移位' });
    var stage = h('div', { style: 'overflow-x:auto' }), note = h('div', { class: 'wnote' }), out = h('div', { class: 'readouts' });
    for (var i = 7; i >= 0; i--) (function (b) {
      bits.appendChild(h('div', { class: 'bitcell' }, [h('button', { type: 'button', class: 'bitbtn', 'data-b': b, 'aria-label': 'd 的第 ' + b + ' 位', onclick: function () { st.d ^= 1 << b; draw(); } }), h('small', { text: String(b) })]));
    })(i);
    for (i = 0; i < 8; i++) (function (n) { segN.appendChild(h('button', { type: 'button', text: String(n), onclick: function () { st.n = n; draw(); } })); })(i);
    MODES.forEach(function (m) { segM.appendChild(h('button', { type: 'button', text: m[1], onclick: function () { st.mode = m[0]; draw(); } })); });
    el.appendChild(h('div', { class: 'wrow' }, [h('label', {}, ['d']), bits]));
    el.appendChild(h('div', { class: 'wrow' }, [h('label', {}, ['移', segN, '位']), segM]));
    el.appendChild(stage); el.appendChild(note); el.appendChild(out);

    /* 从结果的第 k 格往上追到输入，返回经过的格子；追到补进来的格子就停 */
    function path(rows, k) {
      var seen = {}, r = rows.length - 1;
      while (r >= 0) { seen[r + ',' + k] = 1; var c = rows[r].c[k]; if (c.from < 0) break; k = c.from; r--; }
      return { seen: seen, row: r, col: k };
    }

    function draw() {
      var t = LAB.barrelTrace(st.d, st.n, st.mode), rows = t.rows, H = rows.length * RH + 6;
      LAB.$$('.bitbtn', bits).forEach(function (b) { var on = st.d >> +b.getAttribute('data-b') & 1; b.textContent = on; b.classList.toggle('on', !!on); b.setAttribute('aria-pressed', on ? 'true' : 'false'); });
      LAB.$$('button', segN).forEach(function (b, k) { b.classList.toggle('on', k === st.n); });
      LAB.$$('button', segM).forEach(function (b, k) { b.classList.toggle('on', MODES[k][0] === st.mode); });
      var hit = st.pick >= 0 ? path(rows, st.pick) : null, lines = [], cells = [], labels = [];
      rows.forEach(function (row, r) {
        var y = 12 + r * RH, name, sub, cls = 't-io';
        if (row.kind === 'in') { name = 'd'; sub = ''; }
        else if (row.kind === 'rev') { name = '颠倒次序'; sub = '只是接线'; }
        else if (row.kind === 'back') { name = '再颠倒回来'; sub = '只是接线'; }
        else { name = 'shamt[' + row.bit + '] = ' + row.on; sub = row.on ? '这一层挪 ' + row.step + ' 位' : '这一层直通'; cls = row.on ? 't-seq' : 't-io'; }
        labels.push(h('text', { x: X0 - 18, y: y + (sub ? 11 : 19), 'text-anchor': 'end', 'font-size': 13, 'font-weight': 700, class: (r ? cls : 'f-ink') + (row.kind === 'layer' || !r ? ' m' : ''), text: name }));
        if (sub) labels.push(h('text', { x: X0 - 18, y: y + 27, 'text-anchor': 'end', 'font-size': 12, class: 'f-ink2', text: sub }));
        row.c.forEach(function (c, k) {
          var x = X0 + k * CW, lit = hit && hit.seen[r + ',' + k], last = r === rows.length - 1;
          var role = r && c.from === -1 || c.wrap ? 'f-gold' : c.v ? 'f-data' : 'f-io';
          if (r && c.from >= 0) {
            var on = lit && hit.seen[(r - 1) + ',' + c.from];
            lines.push(h('line', { x1: X0 + c.from * CW + CW / 2, y1: y - RH + CH + 2, x2: x + CW / 2, y2: y - 2, class: 'f-wire ' + (on ? 's-hot' : row.kind === 'layer' && row.on ? 's-seq' : 's-line'), style: 'stroke-width:' + (on ? 3 : 1.4) }));
          }
          var g = h('g', last ? { tabindex: 0, style: 'cursor:pointer', 'aria-label': 'y 的第 ' + (7 - k) + ' 位，等于 ' + c.v } : {}, [
            h('rect', { x: x + 1.5, y: y, width: CW - 3, height: CH, rx: 5, class: role, 'stroke-width': lit ? 3 : 1.3 }),
            h('text', { x: x + CW / 2, y: y + 19.5, 'text-anchor': 'middle', 'font-size': 15, 'font-weight': 700, class: 'f-ink m', text: String(c.v) })]);
          if (last) {
            g.addEventListener('mouseenter', function () { if (st.pick !== k) { st.pick = k; draw(); } });
            g.addEventListener('click', function () { st.pick = k; draw(); });
            g.addEventListener('keydown', function (e) { if (e.key === 'Enter' || e.key === ' ') { e.preventDefault(); st.pick = k; draw(); } });
          }
          cells.push(g);
        });
      });
      stage.innerHTML = '';
      stage.appendChild(h('svg', { viewBox: '0 0 620 ' + H, width: 620, height: H, style: 'max-width:100%;height:auto', role: 'img', 'aria-label': '移位器每一层的内容' }, lines.concat(cells, labels)));

      if (!hit) note.textContent = '把鼠标放在最后一排的任何一格上，看这一位是从哪里来的。黄格子是补进来的。';
      else {
        var src = hit.row === 0 ? 'd[' + (7 - hit.col) + ']' : null, dst = 'y[' + (7 - st.pick) + ']';
        note.textContent = src ? dst + ' 来自 ' + src + '。' : dst + (st.mode === 'sra' ? ' 是补进来的符号位，等于 d[7]。' : ' 是补进来的 0，不来自 d 的任何一位。');
      }
      var y = t.y, p = 1 << st.n, sym = { sll: '<<', srl: '>>', sra: '>>>', ror: '循环右移' }[st.mode], why;
      function q(x) { return num(x); }  /* 分母是 2 的幂，十进制写得完，不用四舍五入 */
      if (st.mode === 'sll') why = st.d + ' × ' + p + ' = ' + st.d * p + (st.d * p > 255 ? '，8 位装不下，只留下低 8 位 ' + y : '');
      else if (st.mode === 'srl') why = '无符号读法：' + st.d + ' ÷ ' + p + ' = ' + q(st.d / p) + (st.d % p ? '，向下取整得 ' + y : '');
      else if (st.mode === 'sra') why = '有符号读法：' + num(sgn(st.d)) + ' ÷ ' + p + ' = ' + q(sgn(st.d) / p) + (sgn(st.d) % p ? '，向下取整得 ' + num(sgn(y)) : '');
      else why = '没有丢掉任何一位，前后都有 ' + (bin(y).split('1').length - 1) + ' 个 1';
      out.innerHTML = '';
      [['算式', bin(st.d) + ' ' + sym + ' ' + st.n], ['结果 y', bin(y)], ['当无符号数读', st.d + ' → ' + y], ['当有符号数读', num(sgn(st.d)) + ' → ' + num(sgn(y))]].forEach(function (x) {
        out.appendChild(h('div', { class: 'readout' }, [h('small', { text: x[0] }), h('b', { style: 'font-size:15px', text: x[1] })]));
      });
      out.appendChild(h('div', { class: 'readout', style: 'grid-column:1/-1' }, [h('small', { text: '算术上的意思' }), h('span', { text: why })]));
    }
    draw();
  };
})();

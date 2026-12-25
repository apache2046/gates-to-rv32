/* 开关级的门：点输入，看哪些晶体管导通、输出被拉向哪一边。
   每个电路只写一份描述：{s: [...]} 是串联，{p: [...]} 是并联，字母是一个晶体管的栅极。画图和判断通断都从它来。 */
window.LAB_WIDGETS.cmos = function (el, args) {
  var h = LAB.h, M = window.LAB_WIDGETS.cmos.model;
  var which = args.gate || 'inv', inp = { a: 0, b: 0, c: 0 };
  var tabs = [['inv', '反相器'], ['nand', '与非'], ['nor', '或非'], ['aoi', '与或非 AOI21'], ['ser', '接错：都串联'], ['par', '接错：都并联']];

  el.appendChild(h('style', { text:
    '.cmos-row{display:grid;grid-template-columns:minmax(0,1fr) 262px;gap:10px 26px;align-items:center}' +
    '.cmos-row .wtable{margin:0;font-size:13.5px}.cmos-row .wtable td,.cmos-row .wtable th{padding:3px 8px 3px 6px;text-align:center}' +
    '.cmos-row .wtable tr.on td{background:var(--gold-bg)}.cmos-row .wtable tbody tr{cursor:pointer}' +
    '.cmos-tr text{font-family:var(--font);dominant-baseline:central}.cmos-tr .m{font-family:var(--mono)}' +
    '@media (max-width:760px){.cmos-row{grid-template-columns:minmax(0,1fr)}}' }));
  var seg = h('span', { class: 'seg', role: 'group', 'aria-label': '选一种门', style: 'flex-wrap:wrap' });
  tabs.forEach(function (t) { seg.appendChild(h('button', { type: 'button', 'data-g': t[0], text: t[1], style: 'font-family:var(--font)', onclick: function () { which = t[0]; build(); } })); });
  var ins = h('div', { class: 'wrow', style: 'gap:14px;margin:14px 0 2px' }), pic = h('div', { class: 'cmos-tr' }), side = h('div');
  var msg = h('div', { class: 'wnote', 'aria-live': 'polite', style: 'min-height:3.6em' });
  el.appendChild(h('div', { class: 'wrow' }, [seg]));
  el.appendChild(ins);
  el.appendChild(h('div', { class: 'cmos-row' }, [pic, side]));
  el.appendChild(msg);
  el.appendChild(h('div', { class: 'hint', text: '线的颜色是那一点的值：粗的青绿线是 1，灰线是 0，红虚线是短路后说不清的 x，黄虚线是没人管的 z。晶体管旁边写着“通”或“断”。' }));

  function col(v) { return v === 1 ? 'var(--data)' : v === 0 ? 'var(--io)' : v === 'x' ? 'var(--hot)' : 'var(--gold)'; }
  function wire(d, v) {
    return '<path d="' + d + '" fill="none" stroke="' + col(v) + '" stroke-width="' + (v === 1 ? 3 : v === 'x' ? 3 : 2) + '"' +
      (v === 'x' ? ' stroke-dasharray="6 4"' : v === 'z' ? ' stroke-dasharray="3 5"' : '') + ' stroke-linecap="round" stroke-linejoin="round"/>';
  }
  function text(x, y, s, o) {
    o = o || {};
    return '<text x="' + x + '" y="' + y + '" text-anchor="' + (o.a || 'middle') + '" font-size="' + (o.s || 13) + '" font-weight="' + (o.w || 600) + '" fill="' + (o.c || 'var(--ink)') + '"' +
      (o.m ? ' class="m"' : '') + '>' + s + '</text>';
  }

  /* ── 画图：每一层占一段高度，串联上下叠，并联左右排 ── */
  var CW = 96;
  function draw(net, r) {
    var out = [], byId = {};
    r.edges.forEach(function (e) { byId[e.id] = e; });
    function fet(x, y0, y1, e) {                       // 一个晶体管，竖放；栅极在左
      var y = (y0 + y1) / 2, on = e.on, c = on ? 'var(--mem)' : 'var(--ink3)', sw = on ? 2.6 : 1.7;
      var dash = on ? '' : ' stroke-dasharray="3 3"', g = x - 13, gx = e.kind === 'p' ? g - 8 : g;
      out.push(wire('M' + x + ',' + y0 + ' V' + (y - 13), r.val[e.t]), wire('M' + x + ',' + (y + 13) + ' V' + y1, r.val[e.b]));
      out.push('<path d="M' + x + ',' + (y - 13) + ' H' + (x - 8) + ' V' + (y + 13) + ' H' + x + '" fill="none" stroke="' + c + '" stroke-width="' + sw + '"' + dash + ' stroke-linejoin="round"/>');
      out.push('<path d="M' + g + ',' + (y - 13) + ' V' + (y + 13) + '" stroke="' + c + '" stroke-width="2.4" fill="none"/>');
      if (e.kind === 'p') out.push('<circle cx="' + (g - 4.5) + '" cy="' + y + '" r="3.6" fill="var(--paper)" stroke="' + c + '" stroke-width="1.7"/>');
      out.push('<path d="M' + gx + ',' + y + ' H' + (x - 34) + '" stroke="' + col(inp[e.gate]) + '" stroke-width="' + (inp[e.gate] ? 3 : 2) + '" fill="none"/>');
      out.push(text(x - 39, y, e.gate, { a: 'end', m: 1, s: 14, w: 700, c: col(inp[e.gate]) }));
      out.push(text(x + 8, y - 7, e.kind === 'p' ? 'P' : 'N', { a: 'start', s: 11, c: 'var(--ink3)' }), text(x + 8, y + 8, on ? '通' : '断', { a: 'start', s: 12.5, w: 700, c: c }));
    }
    function place(t, x, y0, y1) {                     // 把子网画在以 x 为中心、y0 到 y1 之间；返回它的中心
      if (t.id !== undefined) return fet(x, y0, y1, byId[t.id]);
      var k, w = 0, hh = 0;
      if (t.s) {
        t.s.forEach(function (c) { hh += M.rows(c); });
        var full = y1 - y0;
        for (k = 0; k < t.s.length; k++) { var dy = full * M.rows(t.s[k]) / hh; place(t.s[k], x, y0, y0 + dy); y0 += dy; }
        return;
      }
      t.p.forEach(function (c) { w += M.cols(c); });
      var x0 = x - w * CW / 2, cs = [];
      t.p.forEach(function (c) { var cw = M.cols(c) * CW; cs.push(x0 + cw / 2); x0 += cw; });
      out.push(wire('M' + cs[0] + ',' + (y0 + 10) + ' H' + cs[cs.length - 1] + ' M' + x + ',' + y0 + ' V' + (y0 + 10), r.val[t.top]));
      out.push(wire('M' + cs[0] + ',' + (y1 - 10) + ' H' + cs[cs.length - 1] + ' M' + x + ',' + y1 + ' V' + (y1 - 10), r.val[t.bot]));
      t.p.forEach(function (c, i) { place(c, cs[i], y0 + 10, y1 - 10); });
    }
    var W = 380, cx = 176, hUp = 66 * M.rows(net.up), hDn = 66 * M.rows(net.down), yV = 26, yY = yV + 14 + hUp + 14, yG = yY + 14 + hDn + 14;
    place(net.up, cx, yV + 14, yY - 14);
    place(net.down, cx, yY + 14, yG - 14);
    out.push(wire('M' + cx + ',' + yV + ' V' + (yV + 14), r.val[net.up.top || byId[net.up.id].t]), wire('M' + cx + ',' + (yG - 14) + ' V' + yG, r.val[net.down.bot || byId[net.down.id].b]));
    out.push(wire('M' + cx + ',' + (yY - 14) + ' V' + (yY + 14) + ' M' + cx + ',' + yY + ' H' + (W - 76), r.y));
    out.push('<circle cx="' + cx + '" cy="' + yY + '" r="4" fill="' + col(r.y) + '"/>');
    out.push('<path d="M' + (cx - 120) + ',' + yV + ' H' + (cx + 120) + '" stroke="var(--data)" stroke-width="3.4"/>', text(cx - 128, yV, '电源 1', { a: 'end', s: 12, c: 'var(--data)' }));
    out.push('<path d="M' + (cx - 120) + ',' + yG + ' H' + (cx + 120) + '" stroke="var(--io)" stroke-width="3.4"/>', text(cx - 128, yG, '地 0', { a: 'end', s: 12, c: 'var(--io)' }));
    out.push(text(W - 66, yY, 'y = <tspan fill="' + col(r.y) + '">' + r.y + '</tspan>', { a: 'start', m: 1, s: 18, w: 700 }));
    return '<svg viewBox="0 0 ' + W + ' ' + (yG + 16) + '" width="' + W + '" height="' + (yG + 16) + '" style="max-width:100%;height:auto;display:block;margin:0 auto" role="img" aria-label="晶体管电路图">' + out.join('') + '</svg>';
  }

  function build() {
    var g = M.G[which];
    LAB.$$('button', seg).forEach(function (b) { b.className = b.getAttribute('data-g') === which ? 'on' : ''; b.setAttribute('aria-pressed', b.className ? 'true' : 'false'); });
    ins.innerHTML = '';
    g.ins.forEach(function (k) {
      ins.appendChild(h('div', { class: 'bitcell' }, [h('small', { text: k }), h('button', { type: 'button', class: 'bitbtn', 'data-in': k, 'aria-label': '输入 ' + k + '，点一下翻转', onclick: function () { inp[k] ^= 1; paint(); } })]));
    });
    ins.appendChild(h('span', { class: 'hint', text: '点一下，在 0 和 1 之间翻转' }));
    var head = h('tr', null, g.ins.map(function (k) { return h('th', { text: k }); }).concat([h('th', { text: '上半边' }), h('th', { text: '下半边' }), h('th', { text: 'y' })]));
    var body = h('tbody');
    M.table(which).forEach(function (row) {
      var tr = h('tr', { 'data-row': row.key, onclick: function () { g.ins.forEach(function (k) { inp[k] = row.inp[k]; }); paint(); } });
      g.ins.forEach(function (k) { tr.appendChild(h('td', { text: String(row.inp[k]) })); });
      [row.up ? '通' : '断', row.down ? '通' : '断'].forEach(function (t) { tr.appendChild(h('td', { text: t })); });
      tr.appendChild(h('td', null, [h('span', { class: 'vchip v' + row.y, style: 'height:22px;min-width:24px;font-size:13px', text: String(row.y) })]));
      body.appendChild(tr);
    });
    side.innerHTML = '';
    side.appendChild(h('div', { style: 'font:700 15px var(--mono);margin-bottom:6px', text: g.expr }));
    side.appendChild(h('table', { class: 'wtable' }, [h('thead', null, [head]), body]));
    paint();
  }
  function paint() {
    var g = M.G[which], r = M.solve(which, inp);
    LAB.$$('[data-in]', ins).forEach(function (b) { var v = inp[b.getAttribute('data-in')]; b.textContent = v; b.classList.toggle('on', !!v); });
    LAB.$$('[data-row]', side).forEach(function (tr) { tr.className = tr.getAttribute('data-row') === r.key ? 'on' : ''; });
    pic.innerHTML = draw(r.net, r);
    var n = r.edges.length, on = r.edges.filter(function (e) { return e.on; }).length;
    var why = r.up && r.down ? '上下两半同时通：电源经过晶体管直通到地，这就是短路。y 夹在中间，说不清是几（x），电流也停不下来。'
      : r.up ? '上半边通，下半边断：y 只和电源相连，被拉到 1。'
        : r.down ? '上半边断，下半边通：y 只和地相连，被拉到 0。'
          : '上下两半都断：y 谁也不挨着，悬在半空（z），它是几没有人管。';
    msg.textContent = '一共 ' + n + ' 个晶体管，此刻导通 ' + on + ' 个。' + why + (g.bad ? ' ' + g.bad : '');
  }
  build();
};

window.LAB_WIDGETS.cmos.model = (function () {
  var G = {
    inv: { expr: '~a', ins: ['a'], up: 'a', down: 'a' },
    nand: { expr: '~(a & b)', ins: ['a', 'b'], up: { p: ['a', 'b'] }, down: { s: ['a', 'b'] } },
    nor: { expr: '~(a | b)', ins: ['a', 'b'], up: { s: ['a', 'b'] }, down: { p: ['a', 'b'] } },
    aoi: { expr: '~((a & b) | c)', ins: ['a', 'b', 'c'], up: { s: ['c', { p: ['a', 'b'] }] }, down: { p: [{ s: ['a', 'b'] }, 'c'] } },
    ser: { expr: '上半边本该并联', ins: ['a', 'b'], up: { s: ['a', 'b'] }, down: { s: ['a', 'b'] }, bad: '（两个输入不同时就会这样：试试 a = 0、b = 1。）' },
    par: { expr: '下半边本该串联', ins: ['a', 'b'], up: { p: ['a', 'b'] }, down: { p: ['a', 'b'] }, bad: '（两个输入不同时就会这样：试试 a = 0、b = 1。）' }
  };
  function rows(t) { return t.id !== undefined || typeof t === 'string' ? 1 : t.s ? t.s.reduce(function (n, c) { return n + rows(c); }, 0) : Math.max.apply(null, t.p.map(rows)); }
  function cols(t) { return t.id !== undefined || typeof t === 'string' ? 1 : t.p ? t.p.reduce(function (n, c) { return n + cols(c); }, 0) : Math.max.apply(null, t.s.map(cols)); }
  /* 给每个晶体管编号，给中间的连接点起名字；返回带编号的树和晶体管清单 */
  function wireUp(name) {
    var edges = [], k = 0;
    function go(t, top, bot, kind) {
      if (typeof t === 'string') { edges.push({ id: edges.length, kind: kind, gate: t, t: top, b: bot }); return { id: edges.length - 1 }; }
      if (t.p) return { p: t.p.map(function (c) { return go(c, top, bot, kind); }), top: top, bot: bot };
      var out = [], at = top;
      t.s.forEach(function (c, i) { var next = i === t.s.length - 1 ? bot : 'n' + (k++); out.push(go(c, at, next, kind)); at = next; });
      return { s: out, top: top, bot: bot };
    }
    var g = G[name], up = go(g.up, 'vdd', 'y', 'p'), down = go(g.down, 'y', 'gnd', 'n');
    return { up: up, down: down, edges: edges };
  }
  /* 从 start 出发，只走导通的晶体管，能到哪些点 */
  function reach(edges, start) {
    var seen = {}, todo = [start];
    seen[start] = 1;
    while (todo.length) {
      var at = todo.pop();
      edges.forEach(function (e) { if (e.on) [[e.t, e.b], [e.b, e.t]].forEach(function (p) { if (p[0] === at && !seen[p[1]]) { seen[p[1]] = 1; todo.push(p[1]); } }); });
    }
    return seen;
  }
  function solve(name, inp) {
    var net = wireUp(name), edges = net.edges, val = {}, key = G[name].ins.map(function (k) { return inp[k]; }).join('');
    edges.forEach(function (e) { e.on = e.kind === 'p' ? inp[e.gate] === 0 : inp[e.gate] === 1; });
    var hi = reach(edges, 'vdd'), lo = reach(edges, 'gnd');
    edges.forEach(function (e) { [e.t, e.b].forEach(function (n) { val[n] = hi[n] && lo[n] ? 'x' : hi[n] ? 1 : lo[n] ? 0 : 'z'; }); });
    var up = !!reach(edges.filter(function (e) { return e.kind === 'p'; }), 'vdd').y, down = !!reach(edges.filter(function (e) { return e.kind === 'n'; }), 'gnd').y;
    return { net: net, edges: edges, val: val, y: val.y, up: up, down: down, key: key };
  }
  return {
    G: G, rows: rows, cols: cols, solve: solve, wireUp: wireUp,
    table: function (name) {
      var ins = G[name].ins, out = [];
      for (var i = 0; i < 1 << ins.length; i++) {
        var inp = {};
        ins.forEach(function (k, j) { inp[k] = (i >> (ins.length - 1 - j)) & 1; });
        var r = solve(name, inp);
        out.push({ inp: inp, key: r.key, up: r.up, down: r.down, y: r.y });
      }
      return out;
    }
  };
})();

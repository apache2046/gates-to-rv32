/* 卡诺图：点格子设 0 / 1 / x，自动给出最简的圈法和式子；也可以把圈藏起来，自己先圈，再把式子填进来核对。 */
window.LAB_WIDGETS.kmap = function (el, args) {
  var h = LAB.h, M = window.LAB_WIDGETS.kmap.model;
  var SEG = { a: [0, 2, 3, 5, 6, 7, 8, 9], c: [0, 1, 3, 4, 5, 6, 7, 8, 9], d: [0, 2, 3, 5, 6, 8, 9], e: [0, 2, 6, 8], f: [0, 4, 5, 6, 8, 9], g: [2, 3, 4, 5, 6, 8, 9] };
  var PRE = [['maj', '三人表决', ['a', 'b', 'c'], [3, 5, 6, 7], []], ['mux', '二选一：sel ? b : a', ['sel', 'a', 'b'], [2, 3, 5, 7], []], ['xor', '异或 a ^ b ^ c', ['a', 'b', 'c'], [1, 2, 4, 7], []]];
  Object.keys(SEG).forEach(function (s) { PRE.push(['seg' + s, '数码管的 ' + s + ' 段（10 – 15 无关）', ['d3', 'd2', 'd1', 'd0'], SEG[s], [10, 11, 12, 13, 14, 15]]); });
  var names, cells, sols, pick = 0, hide = args.hide === '1';
  var ROLE = ['comb', 'seq', 'mem', 'ctl', 'hot', 'data', 'gold', 'io'], CW = 62, CH = 46;

  el.appendChild(h('style', { text:
    '.km{display:grid;grid-template-columns:auto minmax(0,1fr);gap:12px 28px;align-items:start}.km svg{display:block;max-width:100%;height:auto}' +
    '.km .kc{cursor:pointer;outline:none}.km .kc rect{fill:var(--paper2);stroke:var(--line);stroke-width:1.2}.km .kc:hover rect{stroke:var(--accent)}.km .kc:focus-visible rect{stroke:var(--accent);stroke-width:3}' +
    '.km .kc .v{font:700 18px var(--mono);text-anchor:middle;dominant-baseline:central;fill:var(--ink3)}.km .kc.v1 .v{fill:var(--ink)}.km .kc.vx .v{fill:var(--gold)}.km .kc.v1 rect{fill:var(--paper)}' +
    '.km .kc .i{font:10px var(--mono);fill:var(--ink3)}.km .hd{font:700 13px var(--mono);fill:var(--ink2);text-anchor:middle;dominant-baseline:central}' +
    '.km .term{font:700 15px/1.7 var(--mono);white-space:nowrap}.km .big{font:700 15.5px/1.9 var(--mono);overflow-wrap:anywhere}.km .st td{padding:3px 14px 3px 0}' +
    '@media (max-width:760px){.km{grid-template-columns:minmax(0,1fr)}}' }));
  var segN = h('span', { class: 'seg', role: 'group', 'aria-label': '变量个数' });
  [2, 3, 4].forEach(function (n) { segN.appendChild(h('button', { type: 'button', text: n + ' 个变量', 'data-n': n, style: 'font-family:var(--font)', onclick: function () { load(null, n); } })); });
  var sel = h('select', { 'aria-label': '现成的例子', onchange: function () { if (sel.value) load(sel.value); } }, [h('option', { value: '', text: '自己填' })].concat(PRE.map(function (p) { return h('option', { value: p[0], text: p[1] }); })));
  var eye = h('button', { type: 'button', class: 'b', onclick: function () { hide = !hide; paint(); } });
  el.appendChild(h('div', { class: 'wrow' }, [segN, h('label', null, ['例子', sel]), h('button', { type: 'button', class: 'b', text: '全部清成 0', onclick: function () { cells = cells.map(function () { return 0; }); sel.value = ''; solve(); } }), eye]));
  var map = h('div'), out = h('div'), mine = h('input', { type: 'text', spellcheck: 'false', autocomplete: 'off', placeholder: '例如 (a & b) | ~c', style: 'width:300px', 'aria-label': '你自己的式子' });
  var said = h('div', { class: 'wnote', 'aria-live': 'polite' });
  el.appendChild(h('div', { class: 'km' }, [map, out]));
  el.appendChild(h('div', { class: 'wrow' }, [h('label', null, ['你的式子　y =', mine]), h('button', { type: 'button', class: 'b', text: '核对', onclick: judge })]));
  el.appendChild(said);
  mine.addEventListener('keydown', function (e) { if (e.key === 'Enter') judge(); });
  mine.addEventListener('input', function () { said.textContent = ''; });

  function load(key, n) {
    var p = PRE.filter(function (q) { return q[0] === key; })[0];
    if (p) {
      names = p[2].slice(); cells = [];
      for (var i = 0; i < 1 << names.length; i++) cells.push(p[3].indexOf(i) >= 0 ? 1 : p[4].indexOf(i) >= 0 ? 'x' : 0);
      sel.value = key;
    } else {
      names = ['a', 'b', 'c', 'd'].slice(0, n); cells = [];
      for (var j = 0; j < 1 << n; j++) cells.push(0);
      sel.value = '';
    }
    said.textContent = ''; mine.value = '';
    buildMap(); solve();
  }
  function solve() { sols = M.minimize(cells, names.length); pick = 0; paint(); }

  /* 格子只在变量个数变化时重建，所以改值之后键盘焦点还在原来的格子上 */
  var kc = [], overlay, geo;
  function buildMap() {
    var n = names.length, g = M.layout(n), W, H, x0 = 74, y0 = 42;
    geo = { g: g, x0: x0, y0: y0 };
    W = x0 + g.cols.length * CW + 14; H = y0 + g.rows.length * CH + 14;
    var svg = h('svg', { viewBox: '0 0 ' + W + ' ' + H, width: W, height: H, role: 'group', 'aria-label': '卡诺图' });
    var rn = names.slice(0, g.rb).join(' '), cn = names.slice(g.rb).join(' ');
    svg.appendChild(h('text', { class: 'hd', x: x0 + g.cols.length * CW / 2, y: 11, text: cn }));
    svg.appendChild(h('text', { class: 'hd', x: 26, y: y0 - 14, text: rn }));
    g.cols.forEach(function (c, j) { svg.appendChild(h('text', { class: 'hd', x: x0 + (j + .5) * CW, y: 29, text: M.bin(c, g.cb), style: 'fill:var(--ink3)' })); });
    g.rows.forEach(function (r, i) { svg.appendChild(h('text', { class: 'hd', x: x0 - 26, y: y0 + (i + .5) * CH, text: M.bin(r, g.rb), style: 'fill:var(--ink3)' })); });
    kc = [];
    g.rows.forEach(function (r, i) {
      g.cols.forEach(function (c, j) {
        var k = r << g.cb | c, x = x0 + j * CW, y = y0 + i * CH;
        var cell = h('g', { class: 'kc', tabindex: i + j ? '-1' : '0', role: 'button', 'data-k': k, onclick: function () { stop(k); turn(k); }, onkeydown: function (e) { keys(e, k, i, j); } },
          [h('rect', { x: x + 1, y: y + 1, width: CW - 2, height: CH - 2, rx: 5 }), h('text', { class: 'v', x: x + CW / 2, y: y + CH / 2 }), h('text', { class: 'i', x: x + 6, y: y + 13, text: String(k) })]);
        kc[k] = cell; svg.appendChild(cell);
      });
    });
    overlay = h('g', { style: 'pointer-events:none' });
    svg.appendChild(overlay);
    map.innerHTML = ''; map.appendChild(svg);
    map.appendChild(h('div', { class: 'hint', style: 'max-width:' + W + 'px', text: '点格子：0 → 1 → x（无关）。左上角的小数字是真值表的行号。' }));
  }
  function stop(k) { kc.forEach(function (c) { c.setAttribute('tabindex', c === kc[k] ? '0' : '-1'); }); return kc[k]; }      // Tab 键停在哪一格
  function set(k, v) { cells[k] = v; sel.value = ''; said.textContent = ''; solve(); }
  function turn(k) { set(k, cells[k] === 0 ? 1 : cells[k] === 1 ? 'x' : 0); }
  function keys(e, k, i, j) {
    var g = geo.g, R = g.rows.length, C = g.cols.length, d = { ArrowUp: [-1, 0], ArrowDown: [1, 0], ArrowLeft: [0, -1], ArrowRight: [0, 1] }[e.key];
    if (d) { e.preventDefault(); stop(g.rows[(i + d[0] + R) % R] << g.cb | g.cols[(j + d[1] + C) % C]).focus(); }
    else if (e.key === 'Enter' || e.key === ' ') { e.preventDefault(); turn(k); }
    else if (e.key === '0' || e.key === '1') set(k, +e.key);
    else if (e.key === 'x' || e.key === 'X') set(k, 'x');
  }

  function drawCube(cube, i, role) {
    var g = geo.g, inset = 4 + (i % 4) * 3.4, s = '';
    M.runs(g.rows, cube.mask >> g.cb, cube.val >> g.cb).forEach(function (r) {
      M.runs(g.cols, cube.mask & (1 << g.cb) - 1, cube.val & (1 << g.cb) - 1).forEach(function (c) {
        var out = 9, x1 = geo.x0 + c.a * CW + (c.openA ? -out : inset), x2 = geo.x0 + (c.b + 1) * CW + (c.openB ? out : -inset);
        var y1 = geo.y0 + r.a * CH + (r.openA ? -out : inset), y2 = geo.y0 + (r.b + 1) * CH + (r.openB ? out : -inset), q = 11, d = '';
        var T = !r.openA, B = !r.openB, L = !c.openA, R = !c.openB;            // 四条边哪几条是封口的
        if (T) d += 'M' + (L ? x1 + q : x1) + ',' + y1 + ' H' + (R ? x2 - q : x2);
        if (B) d += 'M' + (L ? x1 + q : x1) + ',' + y2 + ' H' + (R ? x2 - q : x2);
        if (L) d += 'M' + x1 + ',' + (T ? y1 + q : y1) + ' V' + (B ? y2 - q : y2);
        if (R) d += 'M' + x2 + ',' + (T ? y1 + q : y1) + ' V' + (B ? y2 - q : y2);
        if (T && L) d += 'M' + x1 + ',' + (y1 + q) + ' Q' + x1 + ',' + y1 + ' ' + (x1 + q) + ',' + y1;
        if (T && R) d += 'M' + x2 + ',' + (y1 + q) + ' Q' + x2 + ',' + y1 + ' ' + (x2 - q) + ',' + y1;
        if (B && L) d += 'M' + x1 + ',' + (y2 - q) + ' Q' + x1 + ',' + y2 + ' ' + (x1 + q) + ',' + y2;
        if (B && R) d += 'M' + x2 + ',' + (y2 - q) + ' Q' + x2 + ',' + y2 + ' ' + (x2 - q) + ',' + y2;
        s += '<rect x="' + x1 + '" y="' + y1 + '" width="' + (x2 - x1) + '" height="' + (y2 - y1) + '" rx="10" fill="var(--' + role + ')" opacity=".10"/>' +
          '<path d="' + d + '" fill="none" stroke="var(--' + role + ')" stroke-width="2.6" stroke-linecap="round" stroke-linejoin="round"/>';
      });
    });
    return s;
  }

  function paint() {
    var n = names.length, sol = sols[pick], ones = cells.filter(function (v) { return v === 1; }).length;
    LAB.$$('button', segN).forEach(function (b) { var on = +b.getAttribute('data-n') === n; b.className = on ? 'on' : ''; b.setAttribute('aria-pressed', on); });
    eye.textContent = hide ? '显示圈和式子' : '藏起圈，我自己先圈';
    cells.forEach(function (v, k) {
      kc[k].setAttribute('class', 'kc v' + v);
      LAB.$('.v', kc[k]).textContent = v;
      kc[k].setAttribute('aria-label', names.map(function (nm, i) { return nm + '=' + (k >> (n - 1 - i) & 1); }).join(' ') + '，现在是 ' + v);
    });
    overlay.innerHTML = hide ? '' : sol.map(function (c, i) { return drawCube(c, i, ROLE[i % ROLE.length]); }).join('');
    out.innerHTML = '';
    if (hide) { out.appendChild(h('div', { class: 'hint', style: 'padding-top:40px', text: '圈藏起来了。在纸上圈好，写出式子，填到下面核对；再把圈显示出来对照。' })); return; }
    var line = h('div', { class: 'big' }, ['y = ']);
    if (!sol.length) line.appendChild(document.createTextNode("1'b0"));
    sol.forEach(function (c, i) {
      if (i) line.appendChild(document.createTextNode(' | '));
      line.appendChild(h('span', { style: 'color:var(--' + ROLE[i % ROLE.length] + ')', text: M.term(c, names, sol.length > 1) }));
    });
    out.appendChild(line);
    var a = M.cost(sol, n), b = M.cost(M.minterms(cells, n), n), rows = [['照真值表直接抄（' + ones + ' 行）', b], ['圈完之后（' + sol.length + ' 个圈）', a]];
    out.appendChild(h('table', { class: 'wtable st' }, [h('tr', null, ['', '二输入与门', '二输入或门', '非门', '合计'].map(function (t) { return h('th', { text: t }); }))].concat(rows.map(function (r) {
      return h('tr', null, [r[0], r[1].and, r[1].or, r[1].not, r[1].and + r[1].or + r[1].not].map(function (t, i) { return h('td', { text: String(t), style: i === 4 ? 'font-weight:700' : '' }); }));
    }))));
    if (sols.length > 1) out.appendChild(h('div', { class: 'wrow' }, [h('span', { class: 'hint', text: '同样简单的圈法有 ' + sols.length + ' 种，这是第 ' + (pick + 1) + ' 种。' }), h('button', { type: 'button', class: 'b', text: '换一种', onclick: function () { pick = (pick + 1) % sols.length; paint(); } })]));
    var dc = sol.length && cells.some(function (v, k) { return v === 'x' && sol.some(function (c) { return (k & c.mask) === c.val; }); });
    if (dc) out.appendChild(h('div', { class: 'hint', text: '圈里带上了几个 x：它们不会出现，当作 1 用，圈就能画得更大。' }));
  }

  function judge() {
    var s = mine.value.trim(), n = names.length;
    if (!s) return;
    var p = M.parse(s, names);
    if (p.error) { said.textContent = '看不懂这个式子：' + p.error; return; }
    var miss = null, bad = 0;
    cells.forEach(function (v, k) { if (v !== 'x' && p.at(k, n) !== v) { bad++; if (miss === null) miss = k; } });
    if (bad) said.textContent = '对不上，有 ' + bad + ' 格不一样。比如 ' + names.map(function (nm, i) { return nm + '=' + (miss >> (n - 1 - i) & 1); }).join(' ') + '（第 ' + miss + ' 行）：格子里是 ' + cells[miss] + '，你的式子算出来是 ' + p.at(miss, n) + '。';
    else { var a = M.cost(sols[0], n); said.textContent = '和每一格都一致。你用了 ' + p.gates + ' 个二输入门；卡诺图的最简与或式要 ' + (a.and + a.or) + ' 个。' + (p.gates < a.and + a.or ? '比它还省：提出公因式，或者用上异或，常能再少几个。' : p.gates === a.and + a.or ? '一样省。' : '还能更省，再看看有没有更大的圈。'); }
  }
  load(args.preset || 'maj');
};

window.LAB_WIDGETS.kmap.model = (function () {
  var GRAY = { 0: [0], 1: [0, 1], 2: [0, 1, 3, 2] };
  function bits(v) { var n = 0; while (v) { n += v & 1; v >>= 1; } return n; }
  function bin(v, w) { var s = v.toString(2); while (s.length < w) s = '0' + s; return s; }
  /* 一个圈 = 一个乘积项：mask 里为 1 的变量出现在项里，val 是它们的取值 */
  function cover(c, n) { var out = []; for (var k = 0; k < 1 << n; k++) if ((k & c.mask) === c.val) out.push(k); return out; }
  function primes(cells, n) {
    var all = [];
    for (var mask = 0; mask < 1 << n; mask++) for (var val = 0; val < 1 << n; val++) {
      if (val & ~mask) continue;
      var ks = cover({ mask: mask, val: val }, n);
      if (ks.every(function (k) { return cells[k] !== 0; }) && ks.some(function (k) { return cells[k] === 1; })) all.push({ mask: mask, val: val, ks: ks });
    }
    return all.filter(function (c) { return !all.some(function (d) { return d !== c && (d.mask & c.mask) === d.mask && d.mask !== c.mask && (c.val & d.mask) === d.val; }); });
  }
  /* 全部最简的圈法：先比圈的个数，再比字母的个数。4 个变量以内可以老老实实地搜完 */
  function minimize(cells, n) {
    var P = primes(cells, n), ones = [], best = null, sols = {};
    cells.forEach(function (v, k) { if (v === 1) ones.push(k); });
    function better(a, b) { return a[0] !== b[0] ? a[0] < b[0] : a[1] < b[1]; }
    (function go(left, used, cost) {
      if (best && better(best, cost)) return;
      if (!left.length) {
        if (!best || better(cost, best)) { best = cost; sols = {}; }
        sols[used.slice().sort(function (a, b) { return a - b; }).join()] = 1;
        return;
      }
      if (best && cost[0] + 1 > best[0]) return;
      var pickK = left[0], fewest = 99;                      // 先处理能盖住它的圈最少的那个 1
      left.forEach(function (k) { var c = P.filter(function (p) { return p.ks.indexOf(k) >= 0; }).length; if (c < fewest) { fewest = c; pickK = k; } });
      P.forEach(function (p, i) {
        if (p.ks.indexOf(pickK) >= 0) go(left.filter(function (k) { return p.ks.indexOf(k) < 0; }), used.concat(i), [cost[0] + 1, cost[1] + bits(p.mask)]);
      });
    })(ones, [], [0, 0]);
    return Object.keys(sols).map(function (key) {
      return (key ? key.split(',') : []).map(function (i) { return P[+i]; }).sort(function (a, b) { return bits(a.mask) - bits(b.mask) || b.mask - a.mask || a.ks[0] - b.ks[0]; });      // 字母少的在前，再按字母表的次序
    });
  }
  function term(c, names, paren) {
    var n = names.length, out = [];
    names.forEach(function (nm, i) { var b = 1 << (n - 1 - i); if (c.mask & b) out.push((c.val & b ? '' : '~') + nm); });
    return !out.length ? "1'b1" : out.length > 1 && paren ? '(' + out.join(' & ') + ')' : out.join(' & ');
  }
  /* 换算成二输入门：n 个字母的“与”要 n - 1 个与门；同一个变量取反只算一个非门 */
  function cost(sol, n) {
    var a = 0, neg = 0;
    sol.forEach(function (c) { a += Math.max(0, bits(c.mask) - 1); neg |= c.mask & ~c.val; });
    return { and: a, or: Math.max(0, sol.length - 1), not: bits(neg) };
  }
  /* 小小的式子解析器：~ 最先，然后 &、^、|，和 SystemVerilog 的优先级一样 */
  function parse(s, names) {
    var t = s.match(/1'b[01]|[A-Za-z_]\w*|[~!&|^()]|\S/g) || [], i = 0, gates = 0;
    function fail(m) { throw new Error(m); }
    function level(next, op, f) { return function () { var a = next(); while (t[i] === op) { i++; if (t[i] === op) fail('这里用一个 ' + op + ' 就够了（' + op + op + ' 是另一种运算符，《位、向量与数》那一章讲）'); a = pair(a, next(), f); gates++; } return a; }; }
    function pair(a, b, f) { return function (k, n) { return f(a(k, n), b(k, n)); }; }
    function unary() {
      var w = t[i++];
      if (w === undefined) fail('写到一半就没有了');
      if (w === '~' && t[i] === '~') fail('两个 ~ 不能紧挨着，要写成 ~(~…)，编译器也是这个规矩');
      if (w === '~') { var u = unary(); return function (k, n) { return 1 - u(k, n); }; }
      if (w === '(') { var e = expr(); if (t[i++] !== ')') fail('少了一个右括号'); return e; }
      if (w === '0' || w === "1'b0") return function () { return 0; };
      if (w === '1' || w === "1'b1") return function () { return 1; };
      var j = names.indexOf(w);
      if (j < 0) fail(/^\d/.test(w) ? '常数只能写 0 或 1' : /^\w/.test(w) ? '没有叫 ' + w + ' 的输入，这里的输入是 ' + names.join('、') : '“' + w + '”不该出现在这里');
      return function (k, n) { return k >> (n - 1 - j) & 1; };
    }
    var and = level(unary, '&', function (a, b) { return a & b; }), xor = level(and, '^', function (a, b) { return a ^ b; }), expr = level(xor, '|', function (a, b) { return a | b; });
    try { var f = expr(); if (i < t.length) fail('“' + t[i] + '”之前少了一个运算符'); return { at: f, gates: gates }; } catch (e) { return { error: e.message }; }
  }
  /* 圈在行（或列）方向上占了哪几段；首尾相连的圈会断成两段，断口朝外 */
  function runs(order, mask, val) {
    var on = order.map(function (g) { return (g & mask) === val; }), n = order.length, out = [], a = -1;
    for (var i = 0; i <= n; i++) {
      if (i < n && on[i]) { if (a < 0) a = i; } else if (a >= 0) { out.push({ a: a, b: i - 1 }); a = -1; }
    }
    if (out.length === 2 && out[0].a === 0 && out[1].b === n - 1) { out[0].openA = true; out[1].openB = true; }
    return out;
  }
  return {
    bin: bin, primes: primes, minimize: minimize, term: term, cost: cost, parse: parse, runs: runs, cover: cover,
    minterms: function (cells, n) { var out = []; cells.forEach(function (v, k) { if (v === 1) out.push({ mask: (1 << n) - 1, val: k }); }); return out; },
    layout: function (n) { var rb = n >> 1, cb = n - rb; return { rb: rb, cb: cb, rows: GRAY[rb], cols: GRAY[cb] }; }
  };
})();

/* 前缀树：选位宽和树型，点一个节点，看它把哪几位合成一段、用到了哪些节点；还可以代入两个数，看每一段是产生、传播还是消灭。
   树的定义和 labs/adders/trees.py 相同：每层一个 {i: j}，第 i 位手里的一段和以第 j 位开头的一段合并。 */
window.LAB_WIDGETS.prefix = function (el, args) {
  var h = LAB.h, M = window.LAB_WIDGETS.prefix.model, NS = 'http://www.w3.org/2000/svg';
  var n = +((args || {}).n || 16), kind = (args || {}).kind || 'sklansky', sel = null, num = null;       // num：代入的两个数
  var KINDS = [['serial', '行波'], ['sklansky', 'Sklansky'], ['koggestone', 'Kogge-Stone'], ['brentkung', 'Brent-Kung']];
  var bar = h('div', { class: 'wrow' }), kb = {}, nb = {};
  function seg(items, store, pick) {
    var box = h('div', { class: 'seg' });
    items.forEach(function (it) { store[it[0]] = h('button', { type: 'button', text: it[1], onclick: function () { pick(it[0]); sel = null; draw(); } }); box.appendChild(store[it[0]]); });
    return box;
  }
  bar.appendChild(seg(KINDS, kb, function (k) { kind = k; }));
  bar.appendChild(seg([[8, '8 位'], [16, '16 位'], [32, '32 位']], nb, function (k) { n = +k; }));
  var bNum = h('button', { type: 'button', class: 'b', text: '代入两个数', onclick: function () { num = num ? null : [0x9ACDB22D, 0x65624E59]; draw(); } });
  var bRnd = h('button', { type: 'button', class: 'b', text: '换一组随机数', onclick: function () { num = [Math.floor(Math.random() * 4294967296), Math.floor(Math.random() * 4294967296)]; draw(); } });
  bar.appendChild(bNum); bar.appendChild(bRnd);
  var art = h('div', { style: 'margin:8px 0 2px' }), stat = h('div', { class: 'wnote', style: 'color:var(--ink);font-weight:600' }), note = h('div', { class: 'wnote', 'aria-live': 'polite' });
  el.appendChild(bar); el.appendChild(art); el.appendChild(stat); el.appendChild(note);
  function s(tag, at, parent) { var x = document.createElementNS(NS, tag); for (var k in at) x.setAttribute(k, at[k]); if (parent) parent.appendChild(x); return x; }

  function draw() {
    KINDS.forEach(function (k) { kb[k[0]].classList.toggle('on', k[0] === kind); });
    Object.keys(nb).forEach(function (k) { nb[k].classList.toggle('on', +k === n); });
    var t = M.tree(kind, n), g = M.graph(t, n), st = M.stats(t, n), L = t.length;
    var dx = n === 32 ? 25.4 : n === 16 ? 49 : 90, row = L > 12 ? (L > 20 ? 12 : 20) : L > 7 ? 34 : 44, first = Math.max(row, 38), r = n === 32 ? (num ? 7 : 6) : (num ? 9.5 : 8.5), top = num ? 62 : 22;
    var W = 856, H = top + first + row * (L - 1) + (num ? 68 : 52), x0 = n === 32 ? 52 : 46 + (W - 46 - dx * (n - 1)) / 2, lx = x0 - (n === 32 ? 28 : 38);      // 左边留出 a、b、进位三个行名
    var X = function (i) { return x0 + dx * (n - 1 - i); }, Y = function (k) { return k ? top + first + row * (k - 1) : top; };
    if (!sel || !g.nodes[sel]) sel = g.last[n - 1] + ':' + (n - 1);
    var cone = M.cone(g, sel), mood = num ? M.moods(g, num[0], num[1], n) : null, WORD = { G: '产', P: '传', K: '消' }, ROLE = { G: 'gold', P: 'data', K: 'io' };
    bNum.textContent = num ? '不代入数' : '代入两个数'; bRnd.style.display = num ? '' : 'none';
    art.innerHTML = '';
    var svg = s('svg', { viewBox: '0 0 ' + W + ' ' + H, width: '100%', role: 'group', 'aria-label': n + ' 位的前缀树' }, art);
    var col = function (on, done) { return on ? (done ? 'var(--gold)' : 'var(--data)') : 'var(--line)'; };
    function line(x1, y1, x2, y2, on, done) { s('line', { x1: x1, y1: y1, x2: x2, y2: y2, stroke: col(on, done), 'stroke-width': on ? 2.2 : 1.2 }, svg); }
    // 没有选中的线先画，选中的后画，免得被压住
    [false, true].forEach(function (pass) {
      g.edges.forEach(function (e) {
        var on = !!cone.edges[e.id]; if (on !== pass) return;
        line(X(e.x1), Y(e.y1) + (e.y1 === 0 ? 10 : 0), X(e.x2), Y(e.y2), on, g.nodes[e.from].low === 0);
      });
    });
    // 键盘走到或点到一个节点：重画之后把焦点放回去；鼠标只是划过，不抢焦点
    var pick = function (id, keep) {
      return function () {
        if (sel === id) return;
        sel = id; draw();
        var f = keep && art.querySelector('[data-id="' + id + '"]');
        if (f) f.focus({ preventScroll: true });
      };
    };
    function put(x, y, str, size, color, weight) { s('text', { x: x, y: y, dy: '.35em', 'text-anchor': 'middle', style: 'font:' + (weight || 600) + ' ' + size + 'px var(--mono);fill:' + color + ';pointer-events:none' }, svg).textContent = str; }
    if (num) { put(lx, top - 44, 'a', 12.5, 'var(--ink2)'); put(lx, top - 27, 'b', 12.5, 'var(--ink2)'); put(lx, Y(L) + 46, '进位', 11.5, 'var(--ink2)'); }
    for (var i = 0; i < n; i++) {
      if (num) {
        put(X(i), top - 44, String((num[0] >>> i) & 1), n === 32 ? 11.5 : 13.5, 'var(--ink)'); put(X(i), top - 27, String((num[1] >>> i) & 1), n === 32 ? 11.5 : 13.5, 'var(--ink)');
        var fin = mood[g.last[i] + ':' + i]; put(X(i), Y(L) + 46, fin === 'G' ? '1' : '0', n === 32 ? 11.5 : 13.5, fin === 'G' ? 'var(--gold)' : 'var(--ink3)', 750);
      }
      var inn = !!cone.nodes['0:' + i];
      s('rect', { x: X(i) - (n === 32 ? 10 : 13), y: top - 11, width: n === 32 ? 20 : 26, height: 21, rx: 4, fill: inn ? 'var(--data-bg)' : 'var(--paper2)', stroke: inn ? 'var(--data)' : 'var(--line)', 'stroke-width': 1.3 }, svg);
      s('text', { x: X(i), y: top, dy: '.35em', 'text-anchor': 'middle', style: 'font:600 ' + (n === 32 ? 10.5 : 12) + 'px var(--mono);fill:' + (num ? 'var(--' + ROLE[mood['0:' + i]] + ')' : inn ? 'var(--ink)' : 'var(--ink3)') }, svg).textContent = num ? WORD[mood['0:' + i]] : i;
      line(X(i), Y(g.last[i]) + (g.last[i] ? 0 : 10), X(i), Y(L) + 16, false, false);
      s('text', { x: X(i), y: Y(L) + 28, dy: '.35em', 'text-anchor': 'middle', style: 'font:600 ' + (n === 32 ? 10 : 11.5) + 'px var(--mono);fill:var(--ink3)' }, svg).textContent = (n === 32 ? '' : 'c') + (i + 1);
    }
    Object.keys(g.nodes).forEach(function (id) {
      var d = g.nodes[id]; if (!d.k) return;
      var on = !!cone.nodes[id], me = id === sel, role = d.low === 0 ? 'gold' : 'comb';
      var c = s('circle', { cx: X(d.i), cy: Y(d.k), r: me ? r + 3 : r, fill: on ? 'var(--' + role + '-bg)' : 'var(--paper)', stroke: on ? 'var(--' + role + ')' : 'var(--line)', 'stroke-width': me ? 3 : 1.6,
        tabindex: 0, role: 'button', 'data-id': id, 'aria-label': '第 ' + d.k + ' 层，把第 ' + d.i + ' 位到第 ' + d.low + ' 位合成一段', style: 'cursor:pointer;outline:none' }, svg);
      if (num) put(X(d.i), Y(d.k), WORD[mood[id]], n === 32 ? 9 : 11, on ? 'var(--' + ROLE[mood[id]] + ')' : 'var(--ink3)', 700);
      c.addEventListener('mouseenter', pick(id, false)); c.addEventListener('click', pick(id, true)); c.addEventListener('focus', pick(id, true));
    });
    var m = g.nodes[sel], used = Object.keys(cone.nodes).filter(function (k) { return g.nodes[k].k; }).length;
    stat.textContent = '一共 ' + st.levels + ' 层、' + st.nodes + ' 个节点；一个输出最多送给下一层的 ' + st.fanout + ' 个节点；每层最多 ' + st.tracks + ' 根横线并排。';
    note.textContent = '选中的节点在第 ' + m.k + ' 层，把第 ' + m.i + ' – ' + m.low + ' 位合成一段，要用到 ' + used + ' 个节点。' +
      (m.low === 0 ? '它已经管到第 0 位，送出的就是进入第 ' + (m.i + 1) + ' 位的进位。' : '它还没有到第 0 位，要等下面几层继续合并。') +
      (num ? '这一段是“' + { G: '产生', P: '传播', K: '消灭' }[mood[sel]] + '”' + (m.low === 0 ? '，所以进位是 ' + (mood[sel] === 'G' ? 1 : 0) + '。' : '。') : '') +
      (num && (num[0] ^ num[1]) & 1 ? '第 0 位是一个 1、一个 0，本来是“传播”；可是 cin 是 0，传过来的只能是 0，所以直接写成“消灭”。' : '');
  }
  draw();
};
window.LAB_WIDGETS.prefix.model = {
  tree: function (kind, n) {
    var L = Math.ceil(Math.log2(n)), out = [], k, i, d;
    if (kind === 'serial') { for (i = 1; i < n; i++) { d = {}; d[i] = i - 1; out.push(d); } return out; }
    if (kind === 'sklansky') { for (k = 0; k < L; k++) { d = {}; for (i = 0; i < n; i++) if ((i >> k) & 1) d[i] = ((i >> k) << k) - 1; out.push(d); } return out; }
    if (kind === 'koggestone') { for (k = 0; k < L; k++) { d = {}; for (i = 1 << k; i < n; i++) d[i] = i - (1 << k); out.push(d); } return out; }
    for (k = 0; k < L; k++) { d = {}; for (i = (2 << k) - 1; i < n; i += 2 << k) d[i] = i - (1 << k); out.push(d); }        // 收
    for (k = L - 2; k >= 0; k--) {                                                                                          // 补；第一层和收的最后一层并在一起
      d = k === L - 2 ? out[L - 1] : {};
      for (i = 3 * (1 << k) - 1; i < n; i += 2 << k) d[i] = i - (1 << k);
      if (k !== L - 2) out.push(d);
    }
    return out;
  },
  stats: function (t, n) {
    var fan = 0, tracks = 0, nodes = 0;
    t.forEach(function (lev) {
      var is = Object.keys(lev).map(Number); nodes += is.length;
      for (var x = 0; x < n; x++) {
        var use = (x in lev) ? 1 : 0, over = {};
        is.forEach(function (i) { if (lev[i] === x) use++; if (lev[i] <= x && x < i) over[lev[i]] = 1; });
        fan = Math.max(fan, use); tracks = Math.max(tracks, Object.keys(over).length);
      }
    });
    return { levels: t.length, nodes: nodes, fanout: fan, tracks: tracks };
  },
  /* 节点编号 "层:位"，第 0 层是输入。edges 从 from 的位置画到 to；竖线要从上一个节点一直画到这里 */
  graph: function (t, n) {
    var nodes = {}, edges = [], at = [], i;
    for (i = 0; i < n; i++) { nodes['0:' + i] = { k: 0, i: i, low: i, from: [] }; at.push(0); }
    t.forEach(function (lev, q) {
      var k = q + 1, was = at.slice();
      Object.keys(lev).map(Number).forEach(function (x) {
        var j = lev[x], hi = was[x] + ':' + x, lo = was[j] + ':' + j, id = k + ':' + x;
        nodes[id] = { k: k, i: x, low: nodes[lo].low, from: [hi, lo], joined: nodes[hi].low === j + 1 };
        edges.push({ id: hi + '>' + id, from: hi, to: id, x1: x, y1: was[x], x2: x, y2: k });
        edges.push({ id: lo + '>' + id, from: lo, to: id, x1: j, y1: k - 1, x2: x, y2: k });
        if (was[j] < k - 1) edges.push({ id: lo + '>' + id + '|', from: lo, to: id, x1: j, y1: was[j], x2: j, y2: k - 1 });
        at[x] = k;
      });
    });
    return { nodes: nodes, edges: edges, last: at };
  },
  /* 代入 a、b（cin 当 0）之后，每个节点那一段的性格。合并的规则：高段是传播就听低段的，否则听高段自己的。
     第 0 位没有更低的进位可等，所以那里的传播就是消灭。 */
  moods: function (g, a, b, n) {
    var m = {};
    for (var i = 0; i < n; i++) { var x = (a >>> i) & 1, y = (b >>> i) & 1; m['0:' + i] = x & y ? 'G' : (x | y) && i ? 'P' : 'K'; }
    Object.keys(g.nodes).map(function (id) { return [g.nodes[id].k, id]; }).sort(function (p, q) { return p[0] - q[0]; }).forEach(function (p) {
      var d = g.nodes[p[1]]; if (d.k) m[p[1]] = m[d.from[0]] === 'P' ? m[d.from[1]] : m[d.from[0]];
    });
    return m;
  },
  cone: function (g, id) {
    var nodes = {}, edges = {}, todo = [id];
    while (todo.length) {
      var x = todo.pop(); if (nodes[x]) continue; nodes[x] = 1;
      g.nodes[x].from.forEach(function (f) { edges[f + '>' + x] = 1; edges[f + '>' + x + '|'] = 1; todo.push(f); });
    }
    return { nodes: nodes, edges: edges };
  }
};

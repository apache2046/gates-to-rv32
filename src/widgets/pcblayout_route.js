// 布线：三块小板，自己画、看水波、一根一根布、谈判。板子和算法与 pcb/layout/mini.py 一样，
// 连“一样远的时候先看哪一格”都一样，所以算出来的每一条路都能逐格对上（pcb/layout/widget_check.py）。
(function () {
  'use strict';
  var VIA = 3;
  function Board(D) {                                          // 格子的编号：面·宽·高 + 行·宽 + 列
    var B = this, A = D.w * D.h; B.D = D; B.A = A; B.names = Object.keys(D.pads); B.wall = {}; B.home = {}; B.pads = {};
    D.walls.forEach(function (c) { B.wall[c] = 1; });
    B.names.forEach(function (n) { B.pads[n] = D.pads[n]; D.pads[n].forEach(function (c) { B.home[c] = n; }); });
  }
  Board.prototype.around = function (c) {                      // 上、下、左、右、另一面
    var D = this.D, A = this.A, i = c % A, x = i % D.w, y = (i - x) / D.w, out = [];
    if (y > 0) out.push([c - D.w, 1]);
    if (y < D.h - 1) out.push([c + D.w, 1]);
    if (x > 0) out.push([c - 1, 1]);
    if (x < D.w - 1) out.push([c + 1, 1]);
    if (D.sides === 2) out.push([c < A ? c + A : c - A, VIA]);
    return out;
  };
  Board.prototype.open = function (c, net) { return !this.wall[c] && (this.home[c] === undefined || this.home[c] === net); };
  Board.prototype.find = function (net, price) {               // 从第一块焊盘到第二块最省的路；far 是走到每一格花了多少
    var B = this, start = B.pads[net][0], goal = B.pads[net][1], cost = {}, came = {}, done = {}, far = {}, heap = [[0, 0, start]], n = 0, order = [];
    function less(a, b) { return a[0] < b[0] || (a[0] === b[0] && a[1] < b[1]); }
    function push(q) { var i = heap.length, p; heap.push(q); while (i && less(q, heap[p = (i - 1) >> 1])) { heap[i] = heap[p]; i = p; } heap[i] = q; }
    function pop() {
      var top = heap[0], last = heap.pop(), i = 0, k;
      if (heap.length) { for (;;) { k = 2 * i + 1; if (k >= heap.length) break; if (k + 1 < heap.length && less(heap[k + 1], heap[k])) k++; if (!less(heap[k], last)) break; heap[i] = heap[k]; i = k; } heap[i] = last; }
      return top;
    }
    cost[start] = 0;
    while (heap.length) {
      var c = pop()[2];
      if (done[c]) continue;
      done[c] = 1; far[c] = cost[c]; order.push(c);
      if (c === goal) { var path = [c]; while (came[c] !== undefined) { c = came[c]; path.push(c); } return { path: path.reverse(), far: far, order: order }; }
      B.around(c).forEach(function (q) {
        if (done[q[0]] || !B.open(q[0], net)) return;
        var p = price ? price(q[0], q[1]) : q[1];
        if (p !== null && cost[c] + p < (cost[q[0]] === undefined ? 1e18 : cost[q[0]])) { cost[q[0]] = cost[c] + p; came[q[0]] = c; push([cost[q[0]], ++n, q[0]]); }
      });
    }
    return { path: [], far: far, order: order };
  };
  Board.prototype.oneByOne = function (order) {
    var B = this, taken = {}, out = {};
    order.forEach(function (n) { var r = B.find(n, function (c, step) { return taken[c] ? null : step; }); if (r.path.length) { out[n] = r.path; r.path.forEach(function (c) { taken[c] = 1; }); } });
    return out;
  };
  Board.prototype.talk = function (learn) { return { past: {}, paths: {}, press: 0, todo: this.names.slice(), learn: learn, round: 0, fight: [] }; };
  Board.prototype.next = function (s) {                        // 谈一轮
    var B = this, count = {}, hit = {};
    s.todo.forEach(function (n) {
      delete s.paths[n];
      var use = {};
      Object.keys(s.paths).forEach(function (m) { s.paths[m].forEach(function (c) { use[c] = (use[c] || 0) + 1; }); });
      s.paths[n] = B.find(n, function (c, step) { return step * (1 + (s.past[c] || 0)) * (1 + s.press * (use[c] || 0)); }).path;
    });
    Object.keys(s.paths).forEach(function (n) { s.paths[n].forEach(function (c) { count[c] = (count[c] || 0) + 1; }); });
    s.fight = Object.keys(count).filter(function (c) { return count[c] > 1; }).map(Number); s.round++;
    s.fight.forEach(function (c) { hit[c] = 1; s.past[c] = (s.past[c] || 0) + s.learn; });
    s.todo = B.names.filter(function (n) { return s.paths[n].some(function (c) { return hit[c]; }); });
    s.press = s.press ? Math.min(s.press * 1.4, 12) : 0.6;
    return s;
  };
  Board.prototype.count = function (paths) {                   // [几格线, 几个过孔]
    var A = this.A, line = 0, via = 0;
    Object.keys(paths).forEach(function (n) { paths[n].slice(1).forEach(function (c, i) { if (Math.abs(c - paths[n][i]) === A) via++; else line++; }); });
    return [line, via];
  };
  function orders(a) { return a.length < 2 ? [a] : [].concat.apply([], a.map(function (x, i) { return orders(a.slice(0, i).concat(a.slice(i + 1))).map(function (r) { return [x].concat(r); }); })); }

  window.LAB_WIDGETS = window.LAB_WIDGETS || {};
  window.LAB_WIDGETS.pcblayout_route = function (el) {
    var h = LAB.h, ALL = JSON.parse(document.getElementById('pcblayout-mini').textContent), K = 24;
    var B, k = 0, mode = 'hand', side = 0, paths = {}, cur = '', draw = false, clock = 0, since = null, tick = null, net = '', ring = 0, wave = null, order = [], talk = null, player = null, cursor = 0, best = null;
    function seg(label, items, get, set) {
      var g = h('div', { class: 'seg', role: 'group', 'aria-label': label });
      items.forEach(function (q) { g.appendChild(h('button', { type: 'button', 'data-v': q[0], text: q[1], onclick: function () { set(q[0]); } })); });
      g.show = function () { [].forEach.call(g.children, function (b) { var on = b.getAttribute('data-v') === String(get()); b.className = on ? 'on' : ''; b.setAttribute('aria-pressed', on); }); };
      return g;
    }
    var which = seg('哪一块小板', ALL.map(function (q, i) { return [String(i), '小板 ' + (i + 1)]; }), function () { return k; }, function (v) { k = Number(v); begin(); });
    var how = seg('怎么布', [['hand', '自己画'], ['wave', '看水波'], ['one', '一根一根布'], ['talk', '谈判']], function () { return mode; }, function (v) { mode = v; enter(); });
    var row = h('div', { class: 'wrow' }), out = h('div', { class: 'readouts' }), note = h('div', { class: 'wnote', 'aria-live': 'polite', style: 'min-height:3.4em' });
    var svg = h('svg', { style: 'width:100%;height:auto;display:block;touch-action:none', tabindex: 0, role: 'group', 'aria-label': '小板。自己画的时候：方向键走，回车开始或者结束一根线，V 换面，Delete 拆掉这一根' });
    el.appendChild(h('div', { class: 'wrow' }, [which, how])); el.appendChild(row); el.appendChild(svg); el.appendChild(out); el.appendChild(note);
    function btn(t, f, cls) { return h('button', { type: 'button', class: 'b' + (cls ? ' ' + cls : ''), text: t, onclick: f }); }
    function begin() { B = new Board(ALL[k]); paths = {}; cur = ''; clock = 0; since = null; side = 0; order = B.names.slice(); best = null; net = B.names[0]; cursor = B.pads[net][0]; svg.setAttribute('viewBox', '-3 -3 ' + (B.D.w * K + 6) + ' ' + (B.D.h * K + 6)); enter(); }
    function halt() { if (player) clearInterval(player); player = null; }
    function enter() {
      halt(); talk = null; wave = null; draw = false; if (mode !== 'hand') pause(); row.textContent = '';
      if (mode === 'hand') {
        if (B.D.sides === 2) row.appendChild(btn('打过孔，换一面（V）', flip));
        row.appendChild(btn('拆掉这一根', function () { if (cur) { delete paths[cur]; cur = ''; } after(); })); row.appendChild(btn('全部拆掉', function () { paths = {}; cur = ''; clock = 0; since = null; pause(); after(); }));
        after(B.D.name + '。从一块焊盘按住往外拖，拖到同一个字母的另一块。往回拖就是擦掉。' + (B.D.sides === 2 ? '铜色的线在正面，蓝色的在反面。' : '只有一面，绕不开就过不去。')); return;
      }
      if (mode === 'wave') {
        var pickNet = seg('哪一个网络', B.names.map(function (n) { return [n, n]; }), function () { return net; }, function (v) { net = v; ring = 0; flood(); });
        var slide = h('input', { type: 'range', min: 0, max: 1, value: 0, 'aria-label': '第几圈', oninput: function () { ring = Number(slide.value) || 0; paint(); } });
        row.appendChild(pickNet); row.appendChild(h('label', {}, ['第几圈', slide])); row.appendChild(btn('放一遍', function () { halt(); ring = 0; player = setInterval(function () { ring++; slide.value = ring; if (ring >= wave.last) halt(); paint(); }, 90); }, 'primary'));
        if (B.D.sides === 2) row.appendChild(btn('看另一面', function () { side = 1 - side; paint(); }));
        var flood = function () { var used = {}; Object.keys(paths).forEach(function (m) { if (m !== net) paths[m].forEach(function (c) { used[c] = 1; }); }); wave = B.find(net, function (c, s) { return used[c] ? null : s; }); wave.last = Math.max.apply(null, wave.order.map(function (c) { return wave.far[c]; })); slide.max = wave.last; ring = slide.value = wave.last; pickNet.show(); paint(); note.textContent = '第 n 圈的格子，离出发的焊盘正好 n 步。碰到终点就停，再从终点往回走，每一步都去数字小 1 的那一格。' + (Object.keys(paths).some(function (m) { return m !== net; }) ? '已经布好的线，对它来说就是墙。' : ''); };
        wave = null; flood(); return;
      }
      if (mode === 'one') {
        var names = h('span', { class: 'hint' });
        B.names.forEach(function (n) { row.appendChild(btn(n, function () { if (order.length >= B.names.length) order = []; if (order.indexOf(n) < 0) order.push(n); lay(); })); });
        row.appendChild(names); row.appendChild(btn('所有的次序都试一遍', function () {
          var all = orders(B.names), good = all.filter(function (o) { return Object.keys(B.oneByOne(o)).length === B.names.length; });
          note.textContent = all.length + ' 种次序，' + (good.length ? good.length + ' 种能全部布通，比如 ' + good[0].join(' → ') + '。' : '没有一种能全部布通：不管先布谁，总有一根被堵死。'); if (good.length) { order = good[0].slice(); lay(true); }
        }, 'primary'));
        var lay = function (quiet) { paths = B.oneByOne(order); names.textContent = '次序：' + order.join(' → '); paint(); var lost = order.filter(function (n) { return !paths[n]; }); if (!quiet) note.textContent = order.length < B.names.length ? '接着点下一个字母。先布的占住地方，后布的绕着走。' : lost.length ? lost.join('、') + ' 布不通了：能走的格子都被前面的占了。换个次序试试。' : '全部布通。'; };
        order = B.names.slice(); lay(); return;
      }
      var box = h('input', { type: 'checkbox', onchange: again }); box.checked = true;
      function again() { halt(); talk = B.talk(box.checked ? 0.5 : 0); paths = talk.paths; paint(); note.textContent = '谁都可以压着谁走，只是要多付钱。点“下一轮”。'; }
      function round() { if (talk.round && (!talk.fight.length || talk.round >= 60)) { halt(); return; } B.next(talk); paths = talk.paths; paint(); if (!talk.fight.length) { halt(); note.textContent = '第 ' + talk.round + ' 轮谈拢了：没有一格是两根线都在用。'; } else if (talk.round >= 60) { halt(); note.textContent = '60 轮了，还在抢。' + (talk.learn ? '' : '不记账，罚款涨到头以后，价钱就不再变了：拆了重走，走回的还是原来那条路。'); } else note.textContent = '第 ' + talk.round + ' 轮：' + talk.todo.join('、') + ' 还在抢 ' + talk.fight.length + ' 格' + (talk.learn ? '，这些格子从此变贵（颜色越深越贵）。' : '。'); }
      row.appendChild(btn('下一轮', round, 'primary')); row.appendChild(btn('一直谈', function () { if (player) { halt(); return; } if (talk.round && (!talk.fight.length || talk.round >= 60)) again(); player = setInterval(round, 260); })); row.appendChild(btn('重来', again)); row.appendChild(h('label', {}, [box, '记账：抢过的格子从此变贵']));
      again();
    }
    // ---- 自己画 ----
    function pause() { if (tick) clearInterval(tick); tick = null; if (since !== null) { clock += (Date.now() - since) / 1000; since = null; } }
    function seconds() { return clock + (since === null ? 0 : (Date.now() - since) / 1000); }
    function clashes() { var use = {}, n = 0; Object.keys(paths).forEach(function (m) { paths[m].forEach(function (c) { use[c] = (use[c] || 0) + 1; }); }); Object.keys(use).forEach(function (c) { if (use[c] > 1) n++; }); return n; }
    function joined(n) { var p = paths[n], q = B.pads[n]; return !!p && p.length > 1 && ((p[0] === q[0] && p[p.length - 1] === q[1]) || (p[0] === q[1] && p[p.length - 1] === q[0])); }
    function after(t) {
      var ok = B.names.filter(joined).length, bad = clashes();
      if (ok === B.names.length && !bad) { pause(); if (!best) { var s = B.talk(0.5); while (s.round < 60 && (!s.round || s.fight.length)) B.next(s); best = B.count(s.paths); } var me = B.count(paths); t = '全部接通，没有一处短路。你用了 ' + seconds().toFixed(0) + ' 秒，' + me[0] + ' 格线' + (B.D.sides === 2 ? '、' + me[1] + ' 个过孔' : '') + '；谈判出来的是 ' + best[0] + ' 格' + (B.D.sides === 2 ? '、' + best[1] + ' 个过孔' : '') + '。'; }
      else if (bad) t = '红色的 ' + bad + ' 格有两根线：短路。真的板上，这两个网络就此连在一起。';
      if (t) note.textContent = t;
      paint();
    }
    function grab(c) {                                         // 从焊盘开始，或者接着上次的线头画
      var n = B.home[c], m;
      if (n !== undefined) { cur = n; paths[n] = [c]; side = c >= B.A ? 1 : 0; } else { for (m in paths) if (paths[m][paths[m].length - 1] === c) { cur = m; draw = true; } if (!draw) return; }
      draw = true; cursor = c; if (since === null) { since = Date.now(); tick = setInterval(function () { if (mode === 'hand') show(); }, 1000); }
    }
    function step(c) {                                         // 走到隔壁一格；走回头路就是擦掉
      var p = paths[cur], e = p && p[p.length - 1];
      if (!p || c === e) return;
      if (p.length > 1 && p[p.length - 2] === c) { p.pop(); cursor = c; return; }
      if (joined(cur) || !B.open(c, cur) || !B.around(e).some(function (q) { return q[0] === c; }) || p.indexOf(c) >= 0) return;
      p.push(c); cursor = c; if (joined(cur)) draw = false;
    }
    function flip() { if (B.D.sides === 2 && cur && paths[cur]) { var p = paths[cur], e = p[p.length - 1]; step(e < B.A ? e + B.A : e - B.A); side = cursor >= B.A ? 1 : 0; after(); } else { side = 1 - side; paint(); } }
    function cell(e) { var b = svg.getBoundingClientRect(), z = (B.D.w * K + 6) / (b.width || 1), x = Math.floor(((e.clientX - b.left) * z - 3) / K), y = Math.floor(((e.clientY - b.top) * z - 3) / K); return x >= 0 && y >= 0 && x < B.D.w && y < B.D.h ? y * B.D.w + x : -1; }
    svg.addEventListener('pointerdown', function (e) { if (mode !== 'hand') return; var c = cell(e); if (c < 0) return; draw = false; grab(B.home[c] !== undefined ? c : c + side * B.A); after(); });
    svg.addEventListener('pointermove', function (e) {
      if (mode !== 'hand' || !draw || !cur) return;
      var c = cell(e), w = B.D.w, guard = 0; if (c < 0) return;
      for (;;) {                                               // 鼠标跳了几格，就补上中间的
        var p = paths[cur], at = p[p.length - 1] % B.A, dx = c % w - at % w, dy = Math.floor(c / w) - Math.floor(at / w), len = p.length, base = p[p.length - 1] - at;
        if ((!dx && !dy) || guard++ > 60) break;
        step(base + at + (Math.abs(dx) >= Math.abs(dy) ? Math.sign(dx) : Math.sign(dy) * w)); if (paths[cur].length === len) step(base + at + (Math.abs(dx) >= Math.abs(dy) ? Math.sign(dy) * w : Math.sign(dx)));
        if (paths[cur].length === len) break;
      }
      after();
    });
    ['pointerup', 'pointercancel'].forEach(function (t) { svg.addEventListener(t, function () { draw = false; }); });
    svg.addEventListener('keydown', function (e) {
      if (mode !== 'hand') return;
      var w = B.D.w, d = { ArrowUp: -w, ArrowDown: w, ArrowLeft: -1, ArrowRight: 1 }[e.key], i = cursor % B.A, x = i % w, y = (i - x) / w;
      if (d !== undefined) { e.preventDefault(); if ((d === -1 && !x) || (d === 1 && x === w - 1) || (d === -w && !y) || (d === w && y === B.D.h - 1)) return; if (draw && cur) step(paths[cur][paths[cur].length - 1] + d); else cursor += d; after(); }
      else if (e.key === 'Enter' || e.key === ' ') { e.preventDefault(); if (draw) draw = false; else grab(cursor); after(); }
      else if (e.key === 'v' || e.key === 'V') flip(); else if ((e.key === 'Delete' || e.key === 'Backspace') && cur) { e.preventDefault(); delete paths[cur]; cur = ''; draw = false; after(); }
    });
    // ---- 画 ----
    function show() {
      var c = B.count(paths), done = B.names.filter(joined).length, q = [['接通', done + ' / ' + B.names.length], ['线', c[0] + ' 格']];
      if (B.D.sides === 2) q.push(['过孔', c[1] + ' 个']);
      if (mode === 'hand') q.push(['短路', clashes() + ' 格'], ['用了', seconds().toFixed(0) + ' 秒']);
      if (mode === 'wave') q = [['走到第几圈', ring + ' / ' + wave.last], ['看过', wave.order.filter(function (x) { return wave.far[x] <= ring; }).length + ' 格'], ['最短', wave.path.length ? wave.last + ' 步' : '走不到']];
      if (mode === 'talk') q.push(['第几轮', String(talk.round)], ['还在抢', talk.fight.length + ' 格']);
      out.textContent = ''; q.forEach(function (r) { out.appendChild(h('div', { class: 'readout' }, [h('small', { text: r[0] }), h('b', { text: r[1] })])); });
    }
    function paint() {
      var D = B.D, A = B.A, W = D.w, xy = function (c) { var i = c % A; return [(i % W + 0.5) * K, (Math.floor(i / W) + 0.5) * K]; }, i, c, p;
      which.show(); how.show(); svg.textContent = '';
      svg.appendChild(h('rect', { x: 0, y: 0, width: W * K, height: D.h * K, rx: 6, style: 'fill:var(--paper2);stroke:var(--fig-wire)', 'stroke-width': 2 }));
      if (mode === 'wave' && wave) wave.order.forEach(function (o) {
        if (wave.far[o] > ring || (o >= A ? 1 : 0) !== side) return;
        p = xy(o); var f = wave.far[o], t = Math.round(16 + 62 * f / Math.max(1, wave.last));
        svg.appendChild(h('rect', { x: p[0] - K / 2 + 0.5, y: p[1] - K / 2 + 0.5, width: K - 1, height: K - 1, style: 'fill:color-mix(in srgb, var(' + (f === ring ? '--hot' : '--data') + ') ' + (f === ring ? 55 : t) + '%, var(--paper))' }));
        if (B.home[o] === undefined) svg.appendChild(h('text', { x: p[0], y: p[1] + 4, 'text-anchor': 'middle', 'font-size': 10.5, class: 'm', style: 'fill:var(--ink);pointer-events:none' }, [String(f)]));
      });
      if (mode === 'talk' && talk) Object.keys(talk.past).forEach(function (o) { p = xy(Number(o)); if (talk.past[o]) svg.appendChild(h('rect', { x: p[0] - K / 2, y: p[1] - K / 2, width: K, height: K, style: 'fill:var(--gold);opacity:' + Math.min(0.85, 0.16 + talk.past[o] * 0.1).toFixed(2) })); });
      for (i = 0, c = ''; i < A; i++) { p = xy(i); if (B.wall[i]) c += 'M' + (p[0] - K / 2) + ',' + (p[1] - K / 2) + 'h' + K + 'v' + K + 'h-' + K + 'z'; else if (mode !== 'wave') svg.appendChild(h('circle', { cx: p[0], cy: p[1], r: 1.1, style: 'fill:var(--line)' })); }
      svg.appendChild(h('path', { d: c, style: 'fill:var(--io);opacity:.42' }));
      Object.keys(paths).sort(function (a, b) { return (a === cur) - (b === cur); }).forEach(function (n) {
        for (var s = 1; s >= 0; s--) { var d = ''; paths[n].forEach(function (o, j) { if (j && (o >= A) === (s === 1) && (paths[n][j - 1] >= A) === (s === 1)) d += 'M' + xy(paths[n][j - 1]) + 'L' + xy(o); }); if (d) svg.appendChild(h('path', { d: d, class: 'b-none', style: 'stroke:var(' + (s ? '--comb' : '--copper') + ');opacity:' + (mode === 'wave' && n !== net ? 0.35 : 0.9), 'stroke-width': 8, 'stroke-linecap': 'round' })); }
        paths[n].forEach(function (o, j) { if (j && Math.abs(o - paths[n][j - 1]) === A) { p = xy(o); svg.appendChild(h('circle', { cx: p[0], cy: p[1], r: 7.5, style: 'fill:var(--gold);stroke:var(--paper)', 'stroke-width': 1 })); svg.appendChild(h('circle', { cx: p[0], cy: p[1], r: 3, style: 'fill:var(--paper)' })); } });
      });
      if (mode === 'wave' && wave && ring >= wave.last) wave.path.forEach(function (o, j) { if (j && Math.abs(o - wave.path[j - 1]) !== A && (o >= A ? 1 : 0) === side) svg.appendChild(h('path', { d: 'M' + xy(wave.path[j - 1]) + 'L' + xy(o), class: 'b-none', style: 'stroke:var(--copper);stroke-linecap:round', 'stroke-width': 7 })); });
      var use = {}; Object.keys(paths).forEach(function (n) { paths[n].forEach(function (o) { use[o] = (use[o] || 0) + 1; }); });
      Object.keys(use).forEach(function (o) { if (use[o] > 1) { p = xy(Number(o)); svg.appendChild(h('rect', { x: p[0] - K / 2 + 1, y: p[1] - K / 2 + 1, width: K - 2, height: K - 2, class: 'b-none s-hot', 'stroke-width': 2.6 })); } });
      B.names.forEach(function (n) { B.pads[n].forEach(function (o) { var on = joined(n) || (mode !== 'hand' && paths[n] && paths[n].length); p = xy(o); svg.appendChild(h('rect', { x: p[0] - K / 2 + 1.5, y: p[1] - K / 2 + 1.5, width: K - 3, height: K - 3, rx: 4, style: 'cursor:pointer;fill:var(' + (on ? '--copper' : '--copper-bg') + ');stroke:var(--copper)', 'stroke-width': 1.6 })); svg.appendChild(h('text', { x: p[0], y: p[1] + 5, 'text-anchor': 'middle', 'font-size': 14, style: 'font-weight:700;pointer-events:none;fill:var(' + (on ? '--paper' : '--copper-ink') + ')' }, [n])); }); });
      if (mode === 'hand') { p = xy(cursor); svg.appendChild(h('rect', { x: p[0] - K / 2, y: p[1] - K / 2, width: K, height: K, rx: 4, class: 'b-none', style: 'stroke:var(' + (side ? '--comb' : '--copper') + ');opacity:.8', 'stroke-width': 1.6, 'stroke-dasharray': '4 3' })); }
      show();
    }
    begin();
  };
  window.LAB_WIDGETS.pcblayout_route.model = { Board: Board, orders: orders };
})();

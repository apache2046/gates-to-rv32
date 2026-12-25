/* 状态图：labs/formal 的计数器 cnt（数到 9 回 0），看有界检查、归纳和不变式各看到了什么。
   模型只有几行，和 make cnt-table 真的跑 sby 得到的表对照过（那里的 depth 比这里的 k 多 1）。 */
window.LAB_WIDGETS.stategraph = function (el) {
  var h = LAB.h, M = window.LAB_WIDGETS.stategraph.model;
  var st = { mode: 'bmc', k: 3, hold: 1, safe: 0, inv: 0 };
  el.appendChild(h('style', { text:
    '.sgr svg{display:block;max-width:100%;height:auto}.sgr .n{font:700 15px var(--mono);fill:var(--ink);text-anchor:middle;dominant-baseline:central}' +
    '.sgr .t{font:600 12.5px var(--font);fill:var(--ink2);text-anchor:middle;dominant-baseline:central}.sgr .t.l{text-anchor:start}.sgr .e{fill:none;stroke:var(--line);stroke-width:1.8}' +
    '.sgr .legend{display:flex;flex-wrap:wrap;gap:4px 18px;font-size:13.5px;color:var(--ink2)}.sgr .legend i{display:inline-block;width:13px;height:13px;border-radius:50%;margin-right:6px;vertical-align:-1px;border:1.6px solid}' }));
  function seg(label, items, get, set) {
    var box = h('span', { class: 'seg', role: 'group', 'aria-label': label });
    items.forEach(function (it) { box.appendChild(h('button', { type: 'button', style: 'font-family:var(--font)', text: it[1], 'data-v': it[0], onclick: function () { set(it[0]); draw(); } })); });
    box.paint = function () { LAB.$$('button', box).forEach(function (b) { var on = b.getAttribute('data-v') === String(get()); b.className = on ? 'on' : ''; b.setAttribute('aria-pressed', on); }); };
    return box;
  }
  function tick(text, key) { var c = h('input', { type: 'checkbox', onchange: function () { st[key] = c.checked ? 1 : 0; draw(); } }); c.checked = !!st[key]; return h('label', null, [c, ' ' + text]); }
  var mode = seg('看什么', [['bmc', '有界检查'], ['ind', '归纳']], function () { return st.mode; }, function (v) { st.mode = v; });
  var wrap = seg('回到 0 的条件', [['0', 'q == 9'], ['1', 'q >= 9']], function () { return st.safe; }, function (v) { st.safe = +v; });
  var out = h('b', { style: 'font-family:var(--mono)' });
  var rng = h('input', { type: 'range', min: 1, max: 10, step: 1, value: st.k, 'aria-label': '深度 k', oninput: function () { st.k = +rng.value; draw(); } });
  el.appendChild(h('div', { class: 'wrow' }, [mode, h('label', null, ['深度 k ', rng, ' ', out])]));
  el.appendChild(h('div', { class: 'wrow' }, [tick('有使能 en（可以停在原地）', 'hold'), h('label', null, ['回到 0 的条件', wrap]), tick('加上不变式 q <= 9', 'inv')]));
  var stage = h('div', { class: 'sgr' }), say = h('div', { class: 'wnote', 'aria-live': 'polite', style: 'color:var(--ink);font-weight:650' }), more = h('div', { class: 'wnote' });
  el.appendChild(stage); el.appendChild(say); el.appendChild(more);
  function key(role, text, dash) { return h('span', null, [h('i', { style: 'background:var(--' + role + '-bg);border-color:var(--' + role + ')' + (dash ? ';border-style:dashed' : '') }), text]); }
  el.appendChild(h('div', { class: 'sgr' }, [h('div', { class: 'legend' }, [key('mem', '这几步之内到过'), key('io', '还没有走到'), key('io', '从复位到不了', 1), key('gold', '求解器选的起点和经过'), key('hot', '违反要证明的话')])]));

  var P = [];
  for (var i = 0; i < 10; i++) { var a = (-90 + i * 36) * Math.PI / 180; P.push([190 + 128 * Math.cos(a), 176 + 128 * Math.sin(a)]); }
  for (i = 10; i < 16; i++) P.push([438 + (i - 10) * 74, 74]);

  function draw() {
    mode.paint(); wrap.paint(); out.textContent = st.k;
    var bmc = st.mode === 'bmc', lay = M.reach(st, st.k), seen = {}, path = bmc ? null : M.path(st, st.k), R = 21;
    lay.forEach(function (l) { l.forEach(function (s) { seen[s] = 1; }); });
    var svg = h('svg', { viewBox: '0 0 840 350', width: 840, height: 350, role: 'img', 'aria-label': '计数器的 16 个状态' });
    if (st.inv) svg.appendChild(h('g', null, [h('circle', { cx: 190, cy: 176, r: 164, style: 'fill:none;stroke:var(--mem);stroke-width:2;stroke-dasharray:7 5' }), h('text', { class: 't', x: 190, y: 176, style: 'fill:var(--mem)', text: '不变式：q <= 9' })]));
    else svg.appendChild(h('text', { class: 't', x: 190, y: 176, text: '真正会经过的 10 个状态' }));
    svg.appendChild(h('text', { class: 't', x: 623, y: 122, text: '编码得出来、从复位却永远到不了的 6 个状态' }));

    var used = {};
    if (path) for (var j = 1; j < path.length; j++) used[path[j - 1] + '>' + path[j]] = j === path.length - 1 ? 'hot' : 'gold';
    function edge(d, from, to) {                        /* 箭头是整页共用的 #ah-角色；停在原地的小圈平时不画箭头 */
      var c = used[from + '>' + to], a = { class: 'e', d: d, style: c ? 'stroke:var(--' + c + ');stroke-width:3' : 'stroke:var(--ink3);opacity:.6' };
      if (c || from !== to) a['marker-end'] = 'url(#ah-' + (c || 'ink') + ')';
      svg.appendChild(h('path', a));
    }
    function straight(p, q) { var dx = q[0] - p[0], dy = q[1] - p[1], L = Math.sqrt(dx * dx + dy * dy), u = [dx / L, dy / L]; return 'M' + (p[0] + u[0] * (R + 1)) + ',' + (p[1] + u[1] * (R + 1)) + 'L' + (q[0] - u[0] * (R + 3)) + ',' + (q[1] - u[1] * (R + 3)); }
    for (var s = 0; s < 16; s++) {
      var t = M.step(st, s);
      if (s < 10 || t === s + 1) edge(straight(P[s], P[t]), s, t);
      else edge('M' + P[s][0] + ',' + (P[s][1] - R - 1) + 'V14 H190 V' + (P[0][1] - R - 3), s, t);
      if (st.hold) {                                    /* 自己指向自己：停在原地 */
        var o = s < 10 ? [P[s][0] - 190, P[s][1] - 176] : [0, 1], n = Math.sqrt(o[0] * o[0] + o[1] * o[1]), a1 = Math.atan2(o[1] / n, o[0] / n), p1 = [P[s][0] + (R + 1) * Math.cos(a1 - .42), P[s][1] + (R + 1) * Math.sin(a1 - .42)], p2 = [P[s][0] + (R + 3) * Math.cos(a1 + .42), P[s][1] + (R + 3) * Math.sin(a1 + .42)];
        edge('M' + p1 + ' C' + [P[s][0] + 46 * Math.cos(a1 - .5), P[s][1] + 46 * Math.sin(a1 - .5)] + ' ' + [P[s][0] + 46 * Math.cos(a1 + .5), P[s][1] + 46 * Math.sin(a1 + .5)] + ' ' + p2, s, s);
      }
    }
    for (s = 0; s < 16; s++) {
      var role = !M.ok(st, s) ? 'hot' : path && path.indexOf(s) >= 0 ? 'gold' : bmc && seen[s] ? 'mem' : 'io';
      if (s > 9 && s < 15 && st.inv && !(path && path.indexOf(s) >= 0)) role = 'hot';
      svg.appendChild(h('circle', { cx: P[s][0], cy: P[s][1], r: R, style: 'fill:var(--' + role + '-bg);stroke:var(--' + role + ');stroke-width:' + (role === 'io' ? 1.6 : 2.4) + (s > 9 && role !== 'gold' ? ';stroke-dasharray:4 3' : '') }));
      svg.appendChild(h('text', { class: 'n', x: P[s][0], y: P[s][1] + .5, text: s }));
    }

    /* 右下：把这一串状态按步排开 */
    var row = bmc ? lay.map(function (l) { return l; }) : path ? path.map(function (x) { return [x]; }) : null, y0 = 226, x0 = 424;
    svg.appendChild(h('text', { class: 't l', x: x0, y: 178, text: bmc ? '从复位出发，每一步可能在哪里：' : row ? '求解器给出的“反例”：' : '找不到这样的一串状态。' }));
    if (row) {
      var w = Math.min(36, 400 / row.length);
      row.forEach(function (l, i) {
        var bad = l.some(function (x) { return !M.ok(st, x); }), role = bad ? 'hot' : bmc ? 'mem' : 'gold', lo = Math.min.apply(null, l), hi = Math.max.apply(null, l);
        svg.appendChild(h('text', { class: 't', x: x0 + (i + .5) * w, y: 204, style: 'font-size:11.5px', text: i }));
        svg.appendChild(h('rect', { x: x0 + i * w + 1.5, y: y0 - 10, width: w - 3, height: 30, rx: 5, style: 'fill:var(--' + role + '-bg);stroke:var(--' + role + ');stroke-width:1.5' }));
        svg.appendChild(h('text', { class: 'n', x: x0 + (i + .5) * w, y: y0 + 5.5, style: 'font-size:' + (lo === hi ? 14 : 11) + 'px', text: lo === hi ? lo : lo + '–' + hi }));
      });
      svg.appendChild(h('text', { class: 't l', x: x0, y: y0 + 40, text: bmc ? '上面一行是第几步' : '前 ' + st.k + ' 个都没有违反，最后一个违反了' }));
    }
    var goal = st.inv ? '“q != 15 并且 q <= 9”' : '“q != 15”', N = Object.keys(seen).length;
    if (bmc) {
      say.textContent = '有界检查：' + st.k + ' 步之内到过 ' + N + ' 个状态，都满足' + goal + '。';
      more.textContent = N < 10 ? '第 ' + (st.k + 1) + ' 步会怎样，它不回答。' : '到得了的 10 个状态其实已经全部看过，可是有界检查自己不知道，它只会说“' + st.k + ' 步之内没有问题”。';
    } else if (path) {
      say.textContent = '归纳不成立：从 ' + path[0] + ' 出发，连着 ' + st.k + ' 个状态都满足' + goal + '，下一步却到了 ' + path[path.length - 1] + '。';
      more.textContent = path[0] + ' 是从复位永远到不了的状态。求解器不知道这一点，因为没有人告诉它。';
    } else {
      say.textContent = '归纳成立：只要连着 ' + st.k + ' 个状态都满足' + goal + '，下一个一定也满足。';
      more.textContent = '再加上从复位出发的前 ' + st.k + ' 步没有问题，就证明了它永远成立。';
    }
    stage.innerHTML = ''; stage.appendChild(svg);
  }
  draw();
};

window.LAB_WIDGETS.stategraph.model = {
  step: function (c, s) { return (c.safe ? s >= 9 : s === 9) ? 0 : (s + 1) & 15; },
  succ: function (c, s) { var t = this.step(c, s); return c.hold ? [t, s] : [t]; },
  ok: function (c, s) { return s !== 15 && (!c.inv || s <= 9); },
  /* 从 0 出发，第 0 – k 步各可能在哪些状态 */
  reach: function (c, k) {
    var out = [[0]], me = this;
    for (var i = 0; i < k; i++) { var n = {}; out[i].forEach(function (s) { me.succ(c, s).forEach(function (t) { n[t] = 1; }); }); out.push(Object.keys(n).map(Number).sort(function (a, b) { return a - b; })); }
    return out;
  },
  /* 找 k 个连着满足性质、再走一步就违反的状态；找不到返回 null */
  path: function (c, k) {
    var me = this, dead = {};
    function go(s, left) {
      if (!me.ok(c, s) || dead[s + ',' + left]) return null;
      var next = me.succ(c, s), i, r;
      for (i = 0; i < next.length; i++) {
        if (left === 1) { if (!me.ok(c, next[i])) return [s, next[i]]; } else { r = go(next[i], left - 1); if (r) return [s].concat(r); }
      }
      dead[s + ',' + left] = 1;
      return null;
    }
    for (var s = 0; s < 16; s++) { var r = go(s, k); if (r) return r; }
    return null;
  }
};

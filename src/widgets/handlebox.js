/* 变量是标签，对象是盒子：一行一行地执行，看每个变量里的 handle 指着哪一个对象。
   三段小程序都是 labs/oop/steps/handle.sv 里的写法；状态由 model 算出来，不是写死的。 */
window.LAB_WIDGETS.handlebox = function (el) {
  'use strict';
  var h = LAB.h, M = window.LAB_WIDGETS.handlebox.model, prog = 0, at = 0;
  var W = 760, H = 292;

  var sel = h('select', { 'aria-label': '选一段程序', onchange: function () { prog = +sel.value; at = 0; paint(); } },
    M.programs.map(function (p, i) { return h('option', { value: i, text: p.title }); }));
  var prev = h('button', { type: 'button', class: 'b', text: '退一步', onclick: function () { if (at > 0) at--; paint(); } });
  var next = h('button', { type: 'button', class: 'b primary', text: '执行下一行', onclick: function () { if (at < M.programs[prog].lines.length) at++; paint(); } });
  var again = h('button', { type: 'button', class: 'b', text: '从头来', onclick: function () { at = 0; paint(); } });
  el.appendChild(h('div', { class: 'wrow' }, [sel, next, prev, again]));
  var code = h('pre', { class: 'mono', style: 'margin:10px 0 6px;padding:10px 12px;border-radius:8px;background:var(--code-bg,rgba(127,127,127,.09));line-height:1.65;overflow-x:auto' });
  var pic = h('div', { style: 'overflow-x:auto' }), note = h('div', { class: 'wnote', 'aria-live': 'polite' });
  el.appendChild(code); el.appendChild(pic); el.appendChild(note);

  function paint() {
    var p = M.programs[prog], s = M.run(prog, at), i;
    code.textContent = '';
    p.lines.forEach(function (ln, k) {
      code.appendChild(h('div', { style: 'white-space:pre;' + (k === at - 1 ? 'background:var(--gold-bg,rgba(230,180,40,.22));border-radius:5px;font-weight:700' : k >= at ? 'opacity:.5' : ''),
        text: (k === at - 1 ? '▸ ' : '  ') + ln.code }));
    });
    prev.disabled = at === 0; next.disabled = at === p.lines.length;

    var g = h('svg', { viewBox: '0 0 ' + W + ' ' + H, width: W, height: H, role: 'img', 'aria-label': M.describe(s) });
    function text(x, y, t, size, cls, more) {
      var a = { x: x, y: y, 'font-size': size, class: cls, text: t }, k;
      for (k in more || {}) a[k] = more[k];
      g.appendChild(h('text', a));
    }
    text(92, 20, '变量（里面是 handle）', 12.5, 'f-ink2', { 'text-anchor': 'middle' });
    text(560, 20, '对象', 12.5, 'f-ink2', { 'text-anchor': 'middle' });
    var names = p.vars.concat(s.q.map(function (_, k) { return 'q[' + k + ']'; }));
    var vals = p.vars.map(function (v) { return s.v[v]; }).concat(s.q);
    var rh = Math.min(40, (H - 44) / Math.max(names.length, 1)), oh = Math.min(62, (H - 44) / Math.max(s.obj.length, 1));
    function oy(id) { return 36 + (id - 1) * oh; }
    names.forEach(function (n, k) {
      var y = 36 + k * rh, id = vals[k], cy = y + (rh - 8) / 2;
      text(66, cy + 5, n, 15, 'f-ink mono', { 'text-anchor': 'end', 'font-weight': 700 });
      g.appendChild(h('rect', { x: 78, y: y, width: 74, height: rh - 8, rx: 6, class: id ? 'f-ctl' : 'f-io', 'stroke-width': 1.4 }));
      text(115, cy + 5, id ? '→ #' + id : 'null', 13, id ? 'f-ink mono' : 'f-ink2 mono', { 'text-anchor': 'middle' });
      if (id) {
        var ty = oy(id) + (oh - 14) / 2;
        g.appendChild(h('path', { d: 'M154,' + cy + ' C290,' + cy + ' 320,' + ty + ' 446,' + ty, class: 'f-wire s-ctl', style: 'stroke-width:2', 'marker-end': 'url(#ah-ctl)' }));
      }
    });
    s.obj.forEach(function (o, k) {
      var y = oy(k + 1), live = vals.indexOf(k + 1) >= 0;
      g.appendChild(h('rect', { x: 450, y: y, width: 220, height: oh - 14, rx: 9, class: live ? 'f-mem' : 'f-io', 'stroke-width': 1.6, 'stroke-dasharray': live ? '' : '5 4' }));
      text(464, y + (oh - 14) / 2 + 5, '#' + (k + 1), 13, 'f-ink2 mono', { 'text-anchor': 'start' });
      text(574, y + (oh - 14) / 2 + 5, 'data = ' + M.hex(o.data), 15, live ? 'f-ink mono' : 'f-ink2 mono', { 'text-anchor': 'middle', 'font-weight': 700 });
      if (!live) text(680, y + (oh - 14) / 2 + 5, '会被收走', 12, 'f-ink2', { 'text-anchor': 'start' });
    });
    if (!s.obj.length) text(560, 120, '还没有造出任何对象', 13.5, 'f-ink2', { 'text-anchor': 'middle' });
    pic.textContent = ''; pic.appendChild(g);
    note.textContent = at ? p.lines[at - 1].say : p.intro;
  }
  paint();
};

window.LAB_WIDGETS.handlebox.model = (function () {
  'use strict';
  function make(v) { return function (s) { s.obj.push({ data: 0 }); s.v[v] = s.obj.length; }; }
  function put(v, d) { return function (s) { s.obj[s.v[v] - 1].data = d; }; }
  function assign(a, b) { return function (s) { s.v[a] = b ? s.v[b] : null; }; }
  function clone(a, b) { return function (s) { s.obj.push({ data: s.obj[s.v[b] - 1].data }); s.v[a] = s.obj.length; }; }
  function push(v) { return function (s) { s.q.push(s.v[v]); }; }
  function hex(d) { return "8'h" + (d < 16 ? '0' : '') + d.toString(16).toUpperCase(); }

  var once = [{ code: 't = new;', act: make('t'), say: '循环外面造了一个对象。' }], each = [];
  for (var i = 0; i < 4; i++) {
    once.push({ code: 't.data = ' + i + ';', act: put('t', i), say: i ? '改的还是同一个对象：q 里先前放进去的几个，看到的也跟着变了。' : '给它填上 0。' });
    once.push({ code: 'q.push_back(t);', act: push('t'), say: i === 3 ? '四个位置指着同一个对象，取出来全是 3。放进去的是 handle，不是对象。' : '放进队列的是 handle。对象没有多出来。' });
    each.push({ code: 't = new;                 // 第 ' + (i + 1) + ' 圈', act: make('t'), say: '新造一个对象，t 改指新的这个。旧的那个还有 q 指着，不会丢。' });
    each.push({ code: 't.data = ' + i + ';', act: put('t', i), say: '只改新的这一个。' });
    each.push({ code: 'q.push_back(t);', act: push('t'), say: i === 3 ? '四个位置各指各的对象，取出来是 0、1、2、3。' : '放进去的是新对象的 handle。' });
  }
  return {
    hex: hex,
    programs: [
      { title: 'b = a 和 b = new a', vars: ['a', 'b'], intro: '两个变量都刚声明，里面都是 null。', lines: [
        { code: 'a = new;', act: make('a'), say: '造出一个对象，把它的 handle 交给 a。' },
        { code: "a.data = 8'h11;", act: put('a', 0x11), say: '顺着 handle 找到对象，改它的成员。' },
        { code: 'b = a;', act: assign('b', 'a'), say: '复制的是 handle。两个变量，还是一个对象。' },
        { code: "b.data = 8'h22;", act: put('b', 0x22), say: '从 b 走进去改，从 a 走进去看，也变了：本来就是同一个。' },
        { code: 'b = new a;', act: clone('b', 'a'), say: '照着 a 指的那个对象拷贝出一个新的，b 改指新的。' },
        { code: "b.data = 8'h33;", act: put('b', 0x33), say: '从此各管各的，a 那边还是 22。' },
        { code: 'b = null;', act: assign('b', null), say: '再也没有变量指着 #2，仿真器会自动把它收走，不用你删。' }] },
      { title: '只 new 一次，放进队列四次', vars: ['t'], intro: '这一段是新手最常犯的错。先猜一猜：最后 q 里四个数各是多少？', lines: once },
      { title: '每一圈都 new', vars: ['t'], intro: '和上一段只差一处：new 写进了循环里。', lines: each }
    ],
    run: function (k, n) {
      var s = { v: {}, q: [], obj: [] };
      this.programs[k].vars.forEach(function (v) { s.v[v] = null; });
      this.programs[k].lines.slice(0, n).forEach(function (ln) { ln.act(s); });
      return s;
    },
    seen: function (s, id) { return id ? s.obj[id - 1].data : null; },
    describe: function (s) {
      var out = Object.keys(s.v).map(function (v) { return v + (s.v[v] ? ' 指着第 ' + s.v[v] + ' 个对象' : ' 是 null'); });
      s.q.forEach(function (id, i) { out.push('q[' + i + '] 指着第 ' + id + ' 个对象'); });
      s.obj.forEach(function (o, i) { out.push('第 ' + (i + 1) + ' 个对象的 data 是 ' + hex(o.data)); });
      return out.join('，');
    }
  };
})();

// 会动的单元版图：真实的图形，点一下输入，看哪几只管子导通、每根线变成几。
// 数据是页面里 id="cells-layout-data" 的那段 JSON，由 src/gens/cells.py 从 asic/cellib/data/shapes.json 挑出来：长度单位 5 nm。
// 算法和 asic/cellib/net.py 的开关模型相同：N 管栅极为 1 时通，P 管栅极为 0 时通；连得到电源是 1，连得到地是 0，都连不到就保持原值。
(function () {
  var RAIL = { VPWR: 1, VPB: 1, KAPWR: 1, VGND: 0, VNB: 0 };

  function sim(c) {
    var n = c.nets.length, v = [], src = {}, i;
    for (i = 0; i < n; i++) { v.push(0); if (c.nets[i] in RAIL) src[i] = RAIL[c.nets[i]]; }
    return { v: v, src: src, short: {}, float: {} };
  }
  // 改输入，算到不再变为止。ins：线号 → 0 / 1
  function settle(c, s, ins) {
    var src = {}, k, hot = {}, round;
    for (k in s.src) src[k] = s.src[k];
    for (k in ins) src[k] = ins[k];
    for (k in src) s.v[k] = src[k];
    for (round = 0; round < 80; round++) {
      var on = c.fets.filter(function (f) { return s.v[f[2]] === (f[0] === 'N' ? 1 : 0); }), changed = false;
      hot = {};
      Object.keys(src).forEach(function (key) {
        var todo = [+key], seen = {};
        seen[key] = 1;
        while (todo.length) {
          var a = todo.pop();
          on.forEach(function (f) {
            var b = f[3] === a ? f[4] : f[4] === a ? f[3] : -1;
            if (b < 0 || seen[b] || b in src) return;
            seen[b] = 1; todo.push(b);
            (hot[b] = hot[b] || {})[src[key]] = 1;
          });
        }
      });
      Object.keys(hot).forEach(function (b) {
        var w = Object.keys(hot[b]);
        if (w.length === 1 && s.v[b] !== +w[0]) { s.v[b] = +w[0]; changed = true; }
      });
      if (!changed) break;
    }
    s.short = {}; s.float = {};
    for (var i = 0; i < c.nets.length; i++) {
      if (hot[i] && Object.keys(hot[i]).length > 1) s.short[i] = 1;
      if (!hot[i] && !(i in src)) s.float[i] = 1;
    }
    return s;
  }

  window.LAB_WIDGETS = window.LAB_WIDGETS || {};
  window.LAB_WIDGETS.cells_layout = function (el, args) {
    var h = LAB.h, D = JSON.parse(document.getElementById('cells-layout-data').textContent);
    var names = Object.keys(D), name = args && args.cell && D[args.cell] ? args.cell : names[0], c, s, ins, mode = 'level', met = true, picked = -1;
    var sel = h('select', { 'aria-label': '选一个单元', onchange: function () { name = sel.value; load(); } }, names.map(function (n) { return h('option', { value: n, text: n + '　' + D[n].zh }); }));
    var row = h('div', { class: 'wrow', style: 'gap:14px;margin:12px 0 4px' }), art = h('div', { style: 'overflow-x:auto;text-align:center' }), out = h('div', { class: 'readouts' });
    var note = h('div', { class: 'wnote', 'aria-live': 'polite', style: 'min-height:3.4em' });
    var bl = h('button', { type: 'button', onclick: function () { mode = 'level'; draw(); } }, ['按 0 和 1 上色']), by = h('button', { type: 'button', onclick: function () { mode = 'layer'; draw(); } }, ['按层上色']);
    var bm = h('button', { type: 'button', onclick: function () { met = !met; draw(); } }, ['金属 1']);
    el.appendChild(h('div', { class: 'wrow' }, [h('label', {}, ['单元', sel]), h('div', { class: 'seg', role: 'group', 'aria-label': '怎样上色' }, [bl, by]), h('div', { class: 'seg', role: 'group', 'aria-label': '开关一层' }, [bm])]));
    el.appendChild(row); el.appendChild(art); el.appendChild(out); el.appendChild(note);

    function load() {
      c = D[name]; s = sim(c); ins = {}; picked = -1;
      c.ins.forEach(function (p, k) { ins[c.nets.indexOf(p)] = c.start[k]; });
      settle(c, s, ins);
      row.textContent = '';
      c.ins.forEach(function (p) {
        var i = c.nets.indexOf(p), b = h('button', { type: 'button', class: 'bitbtn', 'aria-label': '输入 ' + p + '，点一下翻转', onclick: function () { ins[i] ^= 1; settle(c, s, ins); draw(); } });
        b.net = i;
        row.appendChild(h('div', { class: 'bitcell' }, [h('small', { text: p }), b]));
      });
      if (!c.ins.length) row.appendChild(h('span', { class: 'hint', text: '这个单元没有输入。' }));
      draw();
    }
    function col(i) { return s.short[i] ? 'var(--hot)' : s.float[i] ? 'var(--gold)' : s.v[i] ? 'var(--data)' : 'var(--io)'; }
    function isOn(f) { return s.v[f[2]] === (f[0] === 'N' ? 1 : 0); }

    function draw() {
      var W = Math.max(300, Math.min(el.clientWidth - 40 || 820, 860)), k = Math.min(W / (c.w + 24), 0.74), H = (544 + 96) * k, level = mode === 'level';
      var X = function (x) { return ((x + 12) * k).toFixed(1); }, Y = function (y) { return ((592 - y) * k).toFixed(1); };
      var o = [];
      function box(r, st, extra) { o.push('<rect x="' + X(r[0]) + '" y="' + Y(r[3]) + '" width="' + ((r[2] - r[0]) * k).toFixed(1) + '" height="' + ((r[3] - r[1]) * k).toFixed(1) + '" style="' + st + '"' + (extra || '') + '/>'); }
      function poly(p, st) { var d = ''; for (var j = 1; j < p.length; j += 2) d += (j > 1 ? 'L' : 'M') + X(p[j]) + ',' + Y(p[j + 1]); o.push('<path d="' + d + 'Z" style="' + st + '" data-net="' + p[0] + '"/>'); }
      function paint(i, layer, a) {                          // 一块图形的样子：按电平时颜色跟线走，按层时颜色跟层走
        var on = picked === i && i >= 0;
        return 'fill:' + (level ? col(i) : layer) + ';fill-opacity:' + (on ? 0.95 : a) + ';stroke:' + (on ? 'var(--ink)' : level ? col(i) : layer) + ';stroke-width:' + (on ? 2 : 0.8);
      }
      c.nwell.forEach(function (p) { poly([-1].concat(p), 'fill:var(--gold);fill-opacity:.07;stroke:var(--gold);stroke-opacity:.5;stroke-dasharray:5 4'); });
      c.sd.forEach(function (r) { box(r.slice(2), paint(r[1], 'var(--seq)', level ? 0.34 : 0.4), ' data-net="' + r[1] + '"'); });
      c.poly.forEach(function (p) { poly(p, paint(p[0], 'var(--ctl)', level ? 0.55 : 0.5)); });
      c.fets.forEach(function (f, j) {                        // 栅极压着扩散区的地方：导通涂实，断开留白打叉
        var r = f.slice(5, 9), on = isOn(f);
        box(r, 'fill:' + (on ? 'var(--mem)' : 'var(--paper)') + ';fill-opacity:' + (on ? 0.95 : 0.9) + ';stroke:' + (on ? 'var(--mem)' : 'var(--ink3)') + ';stroke-width:1', ' data-fet="' + j + '"');
        if (!on) o.push('<path d="M' + X(r[0]) + ',' + Y(r[1]) + 'L' + X(r[2]) + ',' + Y(r[3]) + '" style="stroke:var(--ink3);stroke-width:1;pointer-events:none"/>');
      });
      c.li1.forEach(function (p) { poly(p, paint(p[0], 'var(--comb)', level ? 0.5 : 0.42)); });
      c.licon.forEach(function (r) { box(r, 'fill:var(--ink);fill-opacity:.75;pointer-events:none'); });
      if (met) {
        c.met1.forEach(function (p) { poly(p, paint(p[0], 'var(--mem)', level ? 0.28 : 0.25)); });
        c.mcon.forEach(function (r) { box(r, 'fill:var(--paper);stroke:var(--ink);stroke-width:.8;pointer-events:none'); });
      }
      Object.keys(c.lab).forEach(function (n) {
        var p = c.lab[n];
        o.push('<text x="' + X(p[0]) + '" y="' + Y(p[1]) + '" dy=".35em" text-anchor="middle" style="font:700 13px var(--mono);fill:var(--ink);stroke:var(--paper);stroke-width:4;paint-order:stroke;pointer-events:none">' + n + '</text>');
      });
      art.innerHTML = '<svg viewBox="0 0 ' + ((c.w + 24) * k).toFixed(0) + ' ' + H.toFixed(0) + '" width="' + ((c.w + 24) * k).toFixed(0) + '" height="' + H.toFixed(0) + '" role="img" aria-label="' + name + ' 的版图">' + o.join('') + '</svg>';
      [].forEach.call(art.querySelectorAll('[data-net],[data-fet]'), function (e) {
        e.style.cursor = 'pointer';
        e.addEventListener('click', function () {
          if (e.hasAttribute('data-fet')) { var f = c.fets[+e.getAttribute('data-fet')]; picked = f[2]; } else picked = picked === +e.getAttribute('data-net') ? -1 : +e.getAttribute('data-net');
          draw();
        });
      });
      [].forEach.call(row.querySelectorAll('.bitbtn'), function (b) { b.textContent = ins[b.net]; b.className = 'bitbtn' + (ins[b.net] ? ' on' : ''); b.setAttribute('aria-pressed', !!ins[b.net]); });
      [[bl, level], [by, !level], [bm, met]].forEach(function (b) { b[0].className = b[1] ? 'on' : ''; b[0].setAttribute('aria-pressed', b[1]); });
      out.textContent = '';
      function ro(a, b) { out.appendChild(h('div', { class: 'readout' }, [h('small', {}, [a]), h('b', {}, [b])])); }
      c.outs.forEach(function (p) { var i = c.nets.indexOf(p); ro('输出 ' + p, s.short[i] ? '短路' : s.float[i] ? '悬空' : String(s.v[i])); });
      var n = c.fets.filter(isOn).length;
      if (c.fets.length) ro('导通的管子', n + ' / ' + c.fets.length);
      ro('宽度', c.w * 5 / 460 + ' 格');
      var text = c.note;
      if (picked >= 0 && c.nets[picked]) {
        var g = c.fets.filter(function (f) { return f[2] === picked; }).length, d = c.fets.filter(function (f) { return f[3] === picked || f[4] === picked; }).length;
        text = '选中的线 ' + c.nets[picked] + '：现在是 ' + (s.short[picked] ? '短路' : s.v[picked] + (s.float[picked] ? '（没有人驱动，靠电容记着）' : '')) + '，接着 ' + g + ' 只管子的栅极、' + d + ' 只管子的源极或漏极。再点一次取消。';
      }
      note.textContent = text;
    }
    sel.value = name; load();
  };
  window.LAB_WIDGETS.cells_layout.model = { sim: sim, settle: settle };
})();

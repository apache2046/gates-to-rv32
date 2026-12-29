// 棍棒图写成一行字，马上看到晶体管摆成什么样、单元多宽、算的是什么。
// 摆放的规则和 asic/hand/cell/stick.py 的 place() 相同（长度 nm）；功能用开关模型算：N 管栅极为 1 时通，P 管栅极为 0 时通。连线不画：那是布线程序的事。
(function () {
  var TIGHT = 210, SERIES = 360, BREAK = 520, FIRST = 270, SITE = 460;

  function parse(text) {
    return text.trim().split(/\s+/).filter(Boolean).map(function (t) {
      var m, p;
      if (t === '||') return { k: 'gap' };
      if (t[0] === '>') { m = parseFloat(t.slice(1)); if (!(m >= 0 && m < 5)) throw '看不懂 ' + t + '：> 后面写要让开多少 µm'; return { k: 'move', d: Math.round(m * 1000) }; }
      if (t[0] === '[') {
        m = /^\[([^:\]\[]+)(?::([\d.]+),([\d.]+))?\]$/.exec(t);
        if (!m) throw '看不懂 ' + t + '：晶体管写成 [a] 或者 [a/b]';
        p = m[1].split('/');
        if (p.length > 2 || !p[0] || p[1] === '') throw '看不懂 ' + t;
        return { k: 'gate', p: p[0], n: p[1] || p[0] };
      }
      if (/[\[\]:>|]/.test(t)) throw '看不懂 ' + t;
      p = t.split('/');
      if (p.length > 2 || !p[0] || p[1] === '') throw '看不懂 ' + t;
      function net(x, rail) { return x === '-' ? null : x === 'V' ? rail : x; }
      return { k: 'tap', p: net(p[0], 'VPWR'), n: net(p[1] || p[0], 'VGND') };
    });
  }
  function place(items) {
    var x = 0, last = null, strip = [], strips = [strip];
    items.forEach(function (t) {
      if (t.k === 'move') { x += t.d; return; }
      if (t.k === 'gap') { if (!strip.length) throw '|| 前面要有东西'; strip = []; strips.push(strip); last = 'gap'; return; }
      if (last === null) x += FIRST;
      else if (last === 'gap') x += BREAK;
      else if (last !== t.k) {
        var tap = t.k === 'tap' ? t : strip[strip.length - 1];
        x += tap.p === null && tap.n === null ? SERIES / 2 : TIGHT;
      } else throw t.k === 'gate' ? '两只晶体管中间要写一个接触，或者写 - 表示不用接触' : '两个接触中间要有一只晶体管，或者用 || 断开';
      last = t.k;
      var c = {}; for (var q in t) c[q] = t[q];
      c.x = x; strip.push(c);
    });
    if (!strip.length) throw '还没有写东西';
    strips.forEach(function (s) { if (s[0].k === 'gate' || s[s.length - 1].k === 'gate') throw '每一段的两头都要是接触，不能是晶体管'; });
    return { strips: strips, least: x + FIRST, sites: Math.ceil((x + FIRST) / SITE - 1e-9) };
  }
  function devices(pl) {
    var out = [];
    pl.strips.forEach(function (s, si) {
      ['p', 'n'].forEach(function (side) {
        s.forEach(function (t, i) {
          if (t.k !== 'gate' || t[side] === '.') return;
          function node(q) { return q[side] === null ? side + si + '_' + q.x : q[side]; }
          out.push({ side: side, g: t[side], a: node(s[i - 1]), b: node(s[i + 1]), x: t.x });
        });
      });
    });
    return out;
  }
  // 给定输入，算到稳定。返回 {线: 0、1、'z'（没人驱动）、'x'（短路或说不清）}
  function solve(dev, ins) {
    var v = { VPWR: 1, VGND: 0 }, k, round;
    for (k in ins) v[k] = ins[k];
    var src = {}; for (k in v) src[k] = v[k];
    dev.forEach(function (d) { [d.a, d.b, d.g].forEach(function (n) { if (!(n in v)) v[n] = 'z'; }); });
    for (round = 0; round < 60; round++) {
      var hot = {}, next = {};
      Object.keys(src).forEach(function (s) {
        var todo = [s], seen = {}; seen[s] = 1;
        while (todo.length) {
          var at = todo.pop();
          dev.forEach(function (d) {
            var o = d.a === at ? d.b : d.b === at ? d.a : null;
            if (o === null || seen[o] || o in src || v[d.g] !== (d.side === 'n' ? 1 : 0)) return;
            seen[o] = 1; todo.push(o); (hot[o] = hot[o] || {})[src[s]] = 1;
          });
        }
      });
      Object.keys(v).forEach(function (n) { if (n in src) next[n] = src[n]; else { var h = Object.keys(hot[n] || {}); next[n] = !h.length ? 'z' : h.length > 1 ? 'x' : +h[0]; } });
      if (Object.keys(v).every(function (n) { return v[n] === next[n]; })) return v;
      v = next;
    }
    return v;
  }
  function look(dev) {
    var gates = {}, ends = {};
    dev.forEach(function (d) { gates[d.g] = 1; ends[d.a] = (ends[d.a] || 0) + 1; ends[d.b] = (ends[d.b] || 0) + 1; });
    var ins = Object.keys(gates).filter(function (g) { return !(g in ends) && g !== 'VPWR' && g !== 'VGND'; }).sort();
    var outs = Object.keys(ends).filter(function (n) { return n !== 'VPWR' && n !== 'VGND' && !/^[pn]\d+_\d+$/.test(n); }).sort();
    // 一条线如果只出现在上半边或者只出现在下半边，它是内部的中间点，不列出来
    var both = outs.filter(function (n) { return ['p', 'n'].every(function (s) { return dev.some(function (d) { return d.side === s && (d.a === n || d.b === n); }); }); });
    return { ins: ins, outs: both };
  }

  window.LAB_WIDGETS = window.LAB_WIDGETS || {};
  window.LAB_WIDGETS.handcell_stick = function (el) {
    var h = LAB.h, SET = [['反相器', 'V [a] y'], ['与非门', 'V [a] y/- [b] V/y'], ['或非门', 'V [a] -/y [b] y/V'], ['与或非门', 'n/V [a] V/- [b] n/y [c] y/V'],
      ['全加器的进位', 'x/z [b] V [a] x/z [c] con [b] - [a] V'], ['三态反相器', 'V [a] - [en/e] y'], ['断开重来', 'V [a] n || y [n] V']];
    var box = h('input', { type: 'text', class: 'mono', style: 'width:min(100%,620px);font:600 15px var(--mono);padding:8px 10px', 'aria-label': '棍棒图', spellcheck: 'false', value: SET[1][1], oninput: function () { draw(); } });
    var art = h('div', { style: 'overflow-x:auto;text-align:center;margin-top:10px' }), out = h('div', { class: 'readouts' }), tab = h('div', { style: 'overflow-x:auto' }), note = h('div', { class: 'wnote', 'aria-live': 'polite', style: 'min-height:3em' });
    el.appendChild(h('div', { class: 'wrow' }, SET.map(function (s) { return h('button', { type: 'button', class: 'b', onclick: function () { box.value = s[1]; draw(); } }, [s[0]]); })));
    el.appendChild(h('div', { class: 'wrow' }, [box])); el.appendChild(art); el.appendChild(out); el.appendChild(tab); el.appendChild(note);

    function draw() {
      var pl, dev;
      out.textContent = ''; tab.textContent = '';
      try { pl = place(parse(box.value)); dev = devices(pl); if (!dev.length) throw '还没有晶体管'; } catch (e) { note.textContent = String(e); art.textContent = ''; return; }
      var W = pl.sites * SITE, k = Math.min(0.24, Math.max(300, Math.min(el.clientWidth - 30 || 820, 860)) / W), pad = (W - pl.least) / 2, H = 262, o = [];
      var X = function (x) { return ((x + pad) * k).toFixed(1); }, w = (W * k).toFixed(0);
      function text(x, y, s, st) { o.push('<text x="' + x + '" y="' + y + '" text-anchor="middle" style="font:600 12px var(--mono);fill:var(--ink);' + (st || '') + '">' + String(s).replace(/&/g, '&amp;').replace(/</g, '&lt;') + '</text>'); }
      o.push('<rect x="0" y="24" width="' + w + '" height="16" style="fill:var(--mem);fill-opacity:.35"/><rect x="0" y="' + (H - 40) + '" width="' + w + '" height="16" style="fill:var(--mem);fill-opacity:.35"/>');
      text(w / 2, 36, '电源', 'font-family:var(--font)'); text(w / 2, H - 28, '地', 'font-family:var(--font)');
      for (var i = 0; i <= pl.sites; i++) o.push('<path d="M' + (i * SITE * k).toFixed(1) + ',18V' + (H - 18) + '" style="stroke:var(--c-grid);stroke-dasharray:3 4"/>');
      pl.strips.forEach(function (s) {
        [['p', 56, 42, 'var(--gold)'], ['n', H - 86, 30, 'var(--seq)']].forEach(function (q) {
          var run = [], flush = function () { if (run.some(function (t) { return t.k === 'gate'; })) { var a = X(run[0].x - 125), b = X(run[run.length - 1].x + 125); o.push('<rect x="' + a + '" y="' + q[1] + '" width="' + (b - a).toFixed(1) + '" height="' + q[2] + '" style="fill:' + q[3] + ';fill-opacity:.35;stroke:' + q[3] + '"/>'); } run = []; };
          s.forEach(function (t) { if (t.k === 'gate' && t[q[0]] === '.') flush(); else run.push(t); }); flush();
        });
      });
      pl.strips.forEach(function (s) {
        s.forEach(function (t) {
          var a = X(t.x - 75), g = (150 * k).toFixed(1);
          if (t.k === 'gate') {
            var same = t.p === t.n;
            if (t.p !== '.') o.push('<rect x="' + a + '" y="48" width="' + g + '" height="' + (same ? H - 96 : 66) + '" style="fill:var(--hot);fill-opacity:.75"/>');
            if (t.n !== '.' && !same) o.push('<rect x="' + a + '" y="' + (H - 110) + '" width="' + g + '" height="62" style="fill:var(--hot);fill-opacity:.75"/>');
            if (same) text(X(t.x), 138, t.p, 'stroke:var(--paper);stroke-width:4;paint-order:stroke'); else { if (t.p !== '.') text(X(t.x), 127, t.p); if (t.n !== '.') text(X(t.x), H - 116, t.n); }
          } else [['p', 70, 14], ['n', H - 78, H - 6]].forEach(function (q) {
            var n = t[q[0]];
            if (n === null) return;
            o.push('<rect x="' + X(t.x - 85) + '" y="' + q[1] + '" width="' + (170 * k).toFixed(1) + '" height="14" style="fill:var(--ink);fill-opacity:.8"/>');
            text(X(t.x), q[2], n === 'VPWR' || n === 'VGND' ? 'V' : n, n === 'VPWR' || n === 'VGND' ? 'fill:var(--ink3)' : '');
          });
        });
      });
      art.innerHTML = '<svg viewBox="-6 0 ' + (+w + 12) + ' ' + H + '" width="' + (+w + 12) + '" height="' + H + '" role="img" aria-label="照这一行字摆出来的晶体管">' + o.join('') + '</svg>';
      function ro(a, b) { out.appendChild(h('div', { class: 'readout' }, [h('small', {}, [a]), h('b', {}, [b])])); }
      ro('晶体管', dev.length + ' 只'); ro('最窄', (pl.least / 1000).toFixed(2) + ' µm'); ro('取整', pl.sites + ' 格'); ro('面积', (pl.sites * 1.2512).toFixed(2) + ' µm²');
      var io = look(dev), say = '';
      if (!io.outs.length) say = '没有哪条线同时接着上面的 P 管和下面的 N 管，所以没有输出。';
      else if (io.ins.length > 4) say = '输入有 ' + io.ins.length + ' 个，真值表太长，不列了。';
      else if (!io.ins.length) say = '每个栅极都接在别的管子的输出上，没有外面来的输入。';
      else {
        var rows = [], bad = { x: 0, z: 0 };
        for (var c = 0; c < 1 << io.ins.length; c++) {
          var ins = {}; io.ins.forEach(function (n, j) { ins[n] = c >> (io.ins.length - 1 - j) & 1; });
          var v = solve(dev, ins);
          rows.push(h('tr', {}, io.ins.map(function (n) { return h('td', { text: ins[n] }); }).concat(io.outs.map(function (n) { if (v[n] in bad) bad[v[n]]++; return h('td', { text: v[n] === 'x' ? '短路' : v[n] === 'z' ? '悬空' : v[n], style: v[n] in bad ? 'color:var(--hot);font-weight:650' : 'font-weight:650' }); }))));
        }
        tab.appendChild(h('div', { class: 'tbl' }, [h('table', { style: 'margin:6px auto;width:auto' }, [h('thead', {}, [h('tr', {}, io.ins.concat(io.outs.map(function (n) { return n + ' ='; })).map(function (n) { return h('th', { text: n }); }))]), h('tbody', {}, rows)])]));
        say = bad.x ? '有的输入会让电源直通到地：上面和下面不能同时通。' : bad.z ? '有的输入下输出没有人驱动。三态门就要这样；普通的门不行。' : '每种输入下，输出都恰好由上面或下面的一边驱动：这是一个正常的互补门。';
      }
      note.textContent = say;
    }
    draw();
  };
  window.LAB_WIDGETS.handcell_stick.model = { parse: parse, place: place, devices: devices, solve: solve, look: look };
})();

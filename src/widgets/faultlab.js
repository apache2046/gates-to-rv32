/* 亲手弄坏一根线：四个门的二选一，点一根线让它固定为 0 或 1，看差别走不走得到输出。
   下面是测试集：挑几组输入，看 18 个故障测出了几个。model 里的结果和 asic/dft/py/fsim.py 的表逐格对过。 */
(function () {
  'use strict';
  var PLACES = [['a', 'a'], ['b', 'b'], ['sel', 'sel 整根线'], ['sn', 'sel 通到非门的一段'], ['su', 'sel 通到与门的一段'], ['n', 'n'], ['t', 't'], ['u', 'u'], ['y', 'y']];
  var GATES = [{ out: 'n', ins: ['sn'], name: '非门' }, { out: 't', ins: ['a', 'n'], name: '上面的与门' }, { out: 'u', ins: ['b', 'su'], name: '下面的与门' }, { out: 'y', ins: ['t', 'u'], name: '或门' }];
  var M = {
    PLACES: PLACES,
    /* inp = {a, b, sel}；fault = null 或 {p: 地方, v: 固定成几}。返回每一处的值 */
    run: function (inp, fault) {
      function f(p, v) { return fault && fault.p === p ? fault.v : v; }
      var r = { a: f('a', inp.a), b: f('b', inp.b), sel: f('sel', inp.sel) };
      r.sn = f('sn', r.sel); r.su = f('su', r.sel);
      r.n = f('n', 1 - r.sn); r.t = f('t', r.a & r.n); r.u = f('u', r.b & r.su); r.y = f('y', r.t | r.u);
      return r;
    },
    sees: function (inp, fault) { return M.run(inp, null).y !== M.run(inp, fault).y; },
    vector: function (k) { return { a: k >> 2 & 1, b: k >> 1 & 1, sel: k & 1 }; },
    /* 差别在哪个门被挡住了：返回那些输入变了、输出没变的门 */
    blocked: function (good, bad) {
      return GATES.filter(function (g) { return g.ins.some(function (x) { return good[x] !== bad[x]; }) && good[g.out] === bad[g.out]; });
    }
  };
  // 每一处：画线用的路径、标数字的位置
  var WIRE = {
    a: ['M54,52 H318', 92, 52], b: ['M54,214 H318', 92, 214], sel: ['M54,128 H122', 92, 128], sn: ['M122,128 H168', 146, 128], su: ['M122,128 V190 H318', 226, 190],
    n: ['M210,128 H268 V76 H318', 240, 128], t: ['M374,64 H432 V121 H472', 404, 64], u: ['M374,202 H432 V145 H472', 404, 202], y: ['M524,133 H604', 562, 133]
  };

  function faultlab(el) {
    var h = window.LAB.h, NS = 'http://www.w3.org/2000/svg';
    var inp = { a: 0, b: 1, sel: 1 }, fault = null, set = {};
    function node(tag, at, kids) { var e = document.createElementNS(NS, tag); for (var k in at) e.setAttribute(k, at[k]); (kids || []).forEach(function (c) { e.appendChild(c); }); return e; }
    function text(x, y, s, cls, size, anchor) { var t = node('text', { x: x, y: y, class: cls, 'font-size': size || 13, 'text-anchor': anchor || 'middle', 'dominant-baseline': 'central', 'font-weight': 700, style: 'font-family:var(--mono)' }); t.textContent = s; return t; }
    function label(p) { return PLACES.filter(function (x) { return x[0] === p; })[0][1]; }

    var svg = node('svg', { viewBox: '0 0 640 252', width: 640, role: 'group', 'aria-label': '二选一的四个门，点一根线把它弄坏', style: 'flex:1 1 540px;min-width:0;height:auto;background:var(--fig-bg);border:1px solid var(--line);border-radius:10px' });
    var side = h('div', { style: 'flex:0 1 186px;display:grid;gap:10px;align-content:start' });
    var note = h('div', { class: 'wnote', 'aria-live': 'polite', style: 'min-height:3.4em' });
    var setRow = h('div', { class: 'bitrow', role: 'group', 'aria-label': '测试集：点一下加入或拿掉' }), score = h('b', {}), grid = h('div', { class: 'tbl' });
    el.appendChild(h('div', { class: 'wrow', style: 'align-items:flex-start' }, [svg, side]));
    el.appendChild(note);
    el.appendChild(h('div', { class: 'wrow', style: 'border-top:1px solid var(--line2);padding-top:12px' }, [h('span', { style: 'font:600 13.5px var(--font);color:var(--ink2)', text: '测试集（a b sel）' }), setRow, score]));
    el.appendChild(grid);

    function pickWire(p) {
      fault = !fault || fault.p !== p ? { p: p, v: 0 } : fault.v === 0 ? { p: p, v: 1 } : null;
      paint();
      var g = svg.querySelector('[data-p="' + p + '"]');
      if (g) g.focus();
    }
    function draw(good, bad) {
      svg.textContent = '';
      // 门
      svg.appendChild(node('path', { d: 'M168,110 V146 L198,128 Z', class: 'f-comb', 'stroke-width': 1.6 }));
      svg.appendChild(node('circle', { cx: 204, cy: 128, r: 5, class: 'f-comb', 'stroke-width': 1.6 }));
      [40, 178].forEach(function (y) { svg.appendChild(node('path', { d: 'M318,' + y + ' h30 a24,24 0 0 1 0,48 h-30 z', class: 'f-comb', 'stroke-width': 1.6 })); });
      svg.appendChild(node('path', { d: 'M466,109 q12,24 0,48 q36,0 58,-24 q-22,-24 -58,-24 z', class: 'f-comb', 'stroke-width': 1.6 }));
      svg.appendChild(node('circle', { cx: 122, cy: 128, r: 3.6, class: 'b-ink' }));
      [['a', 34, 52], ['b', 34, 214], ['sel', 28, 128], ['y', 620, 133]].forEach(function (x) { svg.appendChild(text(x[1], x[2], x[0], 'f-ink', 14)); });
      [['n', 279, 102], ['t', 442, 92], ['u', 442, 174]].forEach(function (x) { svg.appendChild(text(x[1], x[2], x[0], 'f-ink2', 13)); });
      PLACES.forEach(function (pl) {
        var p = pl[0], w = WIRE[p], g = good[p], b = bad[p], broken = fault && fault.p === p, differ = g !== b;
        var col = broken ? 'var(--hot)' : differ ? 'var(--hot)' : g ? 'var(--data)' : 'var(--ink3)';
        var t = differ ? g + '→' + b : String(g), wide = differ ? 40 : 20;
        var grp = node('g', { tabindex: 0, role: 'button', 'data-p': p, style: 'cursor:pointer', 'aria-label': pl[1] + '，现在是 ' + t + (broken ? '，固定为 ' + fault.v : '') + '。按回车换一种坏法' }, [
          node('path', { d: w[0], fill: 'none', stroke: 'transparent', 'stroke-width': 18, 'pointer-events': 'stroke' }),
          node('path', { d: w[0], fill: 'none', stroke: col, 'stroke-width': broken || differ ? 3.4 : 2.2, 'stroke-dasharray': broken ? '7 4' : 'none', 'pointer-events': 'none' }),
          node('rect', { x: w[1] - wide / 2, y: w[2] - 11, width: wide, height: 22, rx: 7, style: 'fill:var(--fig-bg);stroke:' + col + ';stroke-width:1.5' }),
          text(w[1], w[2] + 0.5, t, '', 12.5)
        ]);
        grp.lastChild.setAttribute('style', 'font-family:var(--mono);fill:' + col);
        if (broken) grp.appendChild(text(w[1] - (p === 'sn' ? 10 : 0), w[2] + (p === 'u' ? 22 : -20), '固定为 ' + fault.v, 't-hot', 12));      // u 的上方有竖线，写到下面
        grp.addEventListener('click', function () { pickWire(p); });
        grp.addEventListener('keydown', function (e) { if (e.key === 'Enter' || e.key === ' ') { e.preventDefault(); pickWire(p); } });
        svg.appendChild(grp);
      });
    }
    function say(good, bad) {
      var name = fault && label(fault.p), where;
      if (!fault) return '现在是一颗好芯片。点图上任意一根线，把它固定为 0；再点一下固定为 1；点第三下修好。';
      if (good[fault.p] === fault.v) return '没有激活：好芯片上，' + name + ' 本来就是 ' + fault.v + '，固定为 ' + fault.v + ' 看不出区别。换一组输入，让它本来是 ' + (1 - fault.v) + '。';
      if (good.y !== bad.y) return '测得出：好芯片的 y 是 ' + good.y + '，这一颗的 y 是 ' + bad.y + '。差别从坏的地方一路走到了输出。';
      where = M.blocked(good, bad).map(function (g) {
        var same = g.ins.filter(function (x) { return good[x] === bad[x]; });
        return same.length ? '差别走到' + g.name + '停住了：它的另一个输入是 ' + good[same[0]] + '，输出不管怎样都是 ' + good[g.out] + '。'
          : '或门的两个输入都变了，一个从 0 变 1，一个从 1 变 0，输出还是 ' + good.y + '。';
      });
      return '激活了，但没有传到输出。' + where.join('');
    }
    function paint() {
      var good = M.run(inp, null), bad = M.run(inp, fault), vecs = Object.keys(set).map(Number), hit = 0;
      draw(good, bad);
      note.textContent = say(good, bad);
      side.textContent = '';
      side.appendChild(h('div', { class: 'bitrow' }, ['a', 'b', 'sel'].map(function (k) {
        return h('div', { class: 'bitcell' }, [h('button', { type: 'button', class: 'bitbtn' + (inp[k] ? ' on' : ''), text: String(inp[k]), 'aria-label': '输入 ' + k + '，现在是 ' + inp[k], onclick: function () { inp[k] ^= 1; paint(); } }), h('small', { text: k })]);
      })));
      side.appendChild(h('button', { type: 'button', class: 'b primary', text: '把这组输入放进测试集', onclick: function () { set[inp.a << 2 | inp.b << 1 | inp.sel] = 1; paint(); } }));
      side.appendChild(h('button', { type: 'button', class: 'b', text: '修好', disabled: fault ? null : 'disabled', onclick: function () { fault = null; paint(); } }));
      setRow.textContent = '';
      for (var k = 0; k < 8; k++) (function (k) {
        var name = ('00' + k.toString(2)).slice(-3), on = !!set[k];
        setRow.appendChild(h('button', { type: 'button', class: 'bitbtn' + (on ? ' on' : ''), style: 'width:52px;height:32px;font-size:14px', text: name, 'aria-pressed': on ? 'true' : 'false', onclick: function () { if (set[k]) delete set[k]; else set[k] = 1; paint(); } }));
      })(k);
      var head = h('tr', {}, [h('th', { text: '固定为' })].concat(PLACES.map(function (p) { return h('th', { class: 'c', text: p[0] === 'sn' ? 'sel→n' : p[0] === 'su' ? 'sel→u' : p[0] }); })));
      var rows = [0, 1].map(function (v) {
        return h('tr', {}, [h('td', { text: String(v) })].concat(PLACES.map(function (p) {
          var ok = vecs.some(function (k) { return M.sees(M.vector(k), { p: p[0], v: v }); });
          if (ok) hit++;
          return h('td', { class: 'c', style: ok ? 'background:var(--mem-bg);color:var(--mem);font-weight:700' : 'color:var(--ink3)', text: ok ? '测出' : '·' });
        })));
      });
      grid.textContent = '';
      grid.appendChild(h('table', {}, [h('thead', {}, [head]), h('tbody', {}, rows)]));
      score.textContent = vecs.length + ' 组输入，测出 ' + hit + ' / 18' + (hit === 18 ? '，覆盖率 100%' : '');
      score.setAttribute('style', 'font:700 14.5px var(--font);color:' + (hit === 18 ? 'var(--mem)' : 'var(--ink)'));
    }
    paint();
  }
  faultlab.model = M;
  window.LAB_WIDGETS.faultlab = faultlab;
})();

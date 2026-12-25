/* 七颗核跑同一个程序，谁先跑完。选程序，拖每颗核的频率，换存储器的快慢。参数：p=一开始选哪个程序。
   数据是页面里 id="perf-data" 的那段 JSON（make widget）：每颗核、每个程序，在存储器要等 0、1、10、30、60 个周期时各用多少个周期，全是仿真量的。
   中间的值按直线插；60 以外按最后一段的斜率延长。model() 和另写的一份 Python 对过四百种随机的情形，生成器 perf_data 里还有一份同样的算法，正文里的名次由它核对。 */
(function () {
  'use strict';
  /* 存储器从收到地址到给出数据要 ns 纳秒：2 纳秒以内当个周期就到，再慢就要等这么多个周期 */
  function waits(ns, mhz) { return ns <= 2 ? 0 : Math.max(1, Math.ceil(ns * mhz / 1000 - 1e-9)); }
  function between(xs, ys, x) {
    var i = 0;
    while (i < xs.length - 2 && xs[i + 1] < x) i++;
    return ys[i] + (ys[i + 1] - ys[i]) * (x - xs[i]) / (xs[i + 1] - xs[i]);
  }
  /* 返回 {w, cycles, insns, ms}；存储器太慢而这颗核不会等，返回 null。prog 是程序的序号，−1 是全部程序的几何平均 */
  function model(d, core, prog, ns, mhz) {
    var c = d.cores[core], w = waits(ns, mhz), list = prog < 0 ? d.programs.map(function (_, i) { return i; }) : [prog], cyc = 0, ins = 0;
    if (c.kind === 'fixed' && w > 0) return null;
    list.forEach(function (p) {
      cyc += Math.log(c.kind === 'fixed' ? c.cycles[p][0] : between(d.waits, c.cycles[p], w));
      ins += Math.log(c.insns[p]);
    });
    cyc = Math.exp(cyc / list.length);
    return { w: w, cycles: cyc, insns: Math.exp(ins / list.length), ms: cyc / mhz / 1000 };
  }

  window.LAB_WIDGETS.corerace = function (el, args) {
    var h = LAB.h, d = JSON.parse(document.getElementById('perf-data').textContent), names = Object.keys(d.cores);
    var st = { p: d.programs.indexOf(args.p), ns: 2, on: {}, mhz: {} }, NS = [[2, '当个周期就给'], [20, '20 ns'], [50, '50 ns'], [100, '100 ns'], [200, '200 ns']];
    names.forEach(function (c) { st.on[c] = true; });
    function preset(k) { names.forEach(function (c) { st.mhz[c] = k === 'same' ? 50 : d.cores[c].mhz[k] || 50; }); st.top = k === 'sky130' ? 400 : 120; }
    preset('ecp5');

    var pick = h('select', { 'aria-label': '程序', onchange: function () { st.p = +pick.value; draw(); } }, [h('option', { value: -1, text: '十个程序，取几何平均' })].concat(d.programs.map(function (p, i) { return h('option', { value: i, text: p }); })));
    pick.value = st.p;
    var fs = h('span', { class: 'seg', role: 'group', 'aria-label': '频率' }, [['ecp5', 'ECP5 上量到的'], ['sky130', 'sky130 上量到的'], ['same', '都是 50 MHz']].map(function (x) {
      return h('button', { type: 'button', 'data-k': x[0], text: x[1], style: 'font-family:var(--font)', onclick: function () { preset(x[0]); st.k = x[0]; rows(); draw(); } });
    }));
    var ms = h('span', { class: 'seg', role: 'group', 'aria-label': '存储器' }, NS.map(function (x) { return h('button', { type: 'button', 'data-ns': x[0], text: x[1], style: 'font-family:var(--font)', onclick: function () { st.ns = x[0]; draw(); } }); }));
    var body = h('tbody', {}), say = h('div', { 'aria-live': 'polite', style: 'padding:8px 14px;border-radius:9px;background:var(--accent-bg);font-size:14.5px;min-height:1.6em;margin-top:12px' }), ui = {};
    st.k = 'ecp5';
    el.appendChild(h('div', { class: 'wrow' }, [h('label', {}, ['程序', pick]), h('label', {}, ['频率', fs])]));
    el.appendChild(h('div', { class: 'wrow' }, [h('label', {}, ['存储器多久给出数据', ms])]));
    el.appendChild(h('div', { style: 'overflow-x:auto' }, [h('table', { class: 'wtable' }, [h('thead', {}, [h('tr', {}, ['参加', '频率，可以拖', '等', '周期数', '用时', '速度，最快的画满'].map(function (t) { return h('th', { text: t, style: 'white-space:nowrap' }); }))]), body])]));
    el.appendChild(say);
    el.appendChild(h('div', { style: 'font-size:12.5px;color:var(--ink3);margin-top:8px', text: '多周期每次取指、每次读写都要等。双发射和乱序没有自己的 cache，测试台替它们假想了一块 4 KB 的数据 cache（直接映射，一行 32 字节），miss 时多等这么多个周期再加 9，取指总是当个周期到：它们占了一点便宜。' }));

    function rows() {
      body.textContent = '';
      names.forEach(function (c) {
        var r = h('input', { type: 'range', min: 5, max: st.top, step: 0.5, 'aria-label': d.cores[c].name + ' 的频率', style: 'width:140px', oninput: function () { st.mhz[c] = +r.value; draw(); } }), box = h('input', { type: 'checkbox', 'aria-label': d.cores[c].name + ' 参加', onchange: function () { st.on[c] = box.checked; draw(); } });
        var u = ui[c] = { r: r, f: h('b', { style: 'font:600 13px var(--mono);min-width:5.4em;display:inline-block' }), w: h('td', { style: 'white-space:nowrap' }), n: h('td', { style: 'font-family:var(--mono)' }), t: h('td', { style: 'font-family:var(--mono);white-space:nowrap' }), bar: h('div', { style: 'height:14px;border-radius:4px;flex:none' }), x: h('span', { style: 'font:600 13px var(--mono);white-space:nowrap' }) };
        box.checked = st.on[c]; r.value = st.mhz[c];
        u.row = h('tr', {}, [h('td', { style: 'white-space:nowrap' }, [h('label', { style: 'display:inline-flex;gap:7px;align-items:center;cursor:pointer' }, [box, d.cores[c].name]), h('small', { text: ' ' + d.cores[c].isa, style: 'color:var(--ink3);font-family:var(--mono)' })]),
          h('td', { style: 'white-space:nowrap' }, [r, ' ', u.f]), u.w, u.n, u.t, h('td', { style: 'width:32%;min-width:170px' }, [h('div', { style: 'display:flex;gap:8px;align-items:center' }, [u.bar, u.x])])]);
        body.appendChild(u.row);
      });
    }
    function draw() {
      var got = {}, best = null, order;
      LAB.$$('button', fs).forEach(function (b) { var on = b.getAttribute('data-k') === st.k; b.className = on ? 'on' : ''; b.setAttribute('aria-pressed', on); });
      LAB.$$('button', ms).forEach(function (b) { var on = +b.getAttribute('data-ns') === st.ns; b.className = on ? 'on' : ''; b.setAttribute('aria-pressed', on); });
      names.forEach(function (c) { got[c] = st.on[c] ? model(d, c, st.p, st.ns, st.mhz[c]) : null; });
      order = names.filter(function (c) { return got[c]; }).sort(function (a, b) { return got[a].ms - got[b].ms; });
      best = order[0];
      names.forEach(function (c) {
        var u = ui[c], g = got[c], no = st.on[c] && !g;
        u.f.textContent = st.mhz[c].toFixed(1) + ' MHz';
        u.row.style.opacity = st.on[c] ? 1 : 0.45;
        u.w.textContent = g ? (g.w || (d.cores[c].kind === 'cache' ? 1 : 0)) + ' 周期' : no ? '不会等' : '';
        u.w.style.color = no ? 'var(--hot)' : '';
        u.n.textContent = g ? Math.round(g.cycles).toLocaleString('en') : '';
        u.t.textContent = g ? (g.ms < 10 ? g.ms.toFixed(3) : g.ms.toFixed(1)) + ' ms' : '';
        u.bar.style.width = g ? Math.max(1.5, 62 * got[best].ms / g.ms) + '%' : '0';
        u.bar.style.background = c === best ? 'var(--gold)' : 'var(--data)';
        u.x.textContent = g ? (got[best].ms / g.ms).toFixed(2) : '';
      });
      var out = names.filter(function (c) { return st.on[c] && !got[c]; });
      say.textContent = !best ? (out.length ? '勾上的这几颗都要求存储器当个周期就给数据，这么慢的存储器它们一颗也接不上。' : '勾上几颗核，再比。') : '最快的是' + d.cores[best].name + '。' + (order.length > 1 ? '比第二名' + d.cores[order[1]].name + '快 ' + (100 * (got[order[1]].ms / got[best].ms - 1)).toFixed(0) + ' %。' : '')
        + (function () { var c = order.slice().sort(function (a, b) { return got[a].cycles / got[a].insns - got[b].cycles / got[b].insns; })[0]; return order.length > 1 && c !== best ? 'CPI 最低的是' + d.cores[c].name + '，它只排第 ' + (order.indexOf(c) + 1) + '。' : ''; })()
        + (out.length ? '有 ' + out.length + ' 颗核要求存储器当个周期就给数据，这么慢的存储器它们接不上。' : '');
    }
    rows();
    draw();
  };
  window.LAB_WIDGETS.corerace.model = model;
})();

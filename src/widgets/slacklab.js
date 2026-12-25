/* 一份会动的时序报告：周期、逻辑、时钟树、不确定度、片内差异、工艺角、多周期，拖哪个，看报告里哪一行变。
   一条从 A 到 B 的路，建立时间和保持时间并排算。算法和 OpenSTA 的 report_checks 相同（用它逐项对过）。单位 ns。 */
(function () {
  'use strict';
  var FF = { cq: 0.3, su: 0.1, hold: -0.03 };                 // sky130 dfxtp_1 在典型角的大致数
  var CORNER = [['慢角', 2.0], ['典型', 1.0], ['快角', 0.64]];
  function r(x) { return Math.round(x * 1e6) / 1e6; }
  var M = {
    FF: FF,
    /* p：T 周期；max、min 最慢和最快的逻辑；com 两边共用的时钟路；la、lb 各自的支路；unc 不确定度；ocv 片内差异（0.05 就是正负 5%）；
       crpr 是不是把共用的一段还回来；k 工艺角的倍数；n 建立时间给几个周期；m 保持时间往回搬几个周期 */
    calc: function (p) {
      var late = p.k * (1 + p.ocv), early = p.k * (1 - p.ocv), back = p.crpr ? r((late - early) * p.com) : 0;
      var S = [['发射沿', 0], ['时钟走到 A，按慢的算', late * (p.com + p.la)], ['时钟到输出 + 最慢的逻辑', late * (FF.cq + p.max)]];
      var Sr = [['捕获沿', p.n * p.T], ['时钟走到 B，按快的算', early * (p.com + p.lb)], ['共用的一段还回来', back], ['不确定度', -p.unc], ['建立时间', -p.k * FF.su]];
      var H = [['发射沿', 0], ['时钟走到 A，按快的算', early * (p.com + p.la)], ['时钟到输出 + 最快的逻辑', early * (FF.cq + p.min)]];
      var Hr = [['捕获沿', (p.n - 1 - p.m) * p.T], ['时钟走到 B，按慢的算', late * (p.com + p.lb)], ['共用的一段还回来', -back], ['不确定度', p.unc], ['保持时间', p.k * FF.hold]];
      var sum = function (a) { return a.reduce(function (s, x) { return s + x[1]; }, 0); };
      var sa = sum(S), sr = sum(Sr), ha = sum(H), hr = sum(Hr);
      return { setup: { at: S, req: Sr, arrival: r(sa), required: r(sr), slack: r(sr - sa) }, hold: { at: H, req: Hr, arrival: r(ha), required: r(hr), slack: r(ha - hr) } };
    }
  };

  function f3(x) { return (x < -0.0005 ? '−' : '') + Math.abs(x).toFixed(3); }

  function slacklab(el) {
    var h = window.LAB.h, W = 840;
    var BASE = { T: 3, max: 2.2, min: 0.1, com: 0.4, la: 0.2, lb: 0.2, unc: 0, ocv: 0, crpr: true, k: 1, n: 1, m: 0 };
    var p = {}, old = null, key;
    for (key in BASE) p[key] = BASE[key];
    var DEF = [['T', '周期', 1, 12, 0.1, ' ns'], ['max', '最慢的逻辑', 0, 12, 0.1, ' ns'], ['min', '最快的逻辑', 0, 3, 0.05, ' ns'], ['com', '时钟：共用的一段', 0, 2, 0.05, ' ns'], ['la', '时钟：去 A 的支路', 0, 1, 0.05, ' ns'],
               ['lb', '时钟：去 B 的支路', 0, 1, 0.05, ' ns'], ['unc', '不确定度', 0, 0.5, 0.01, ' ns'], ['ocv', '片内差异', 0, 0.15, 0.01, '']];
    var PRE = [['理想的时钟', { com: 0, la: 0, lb: 0 }], ['B 的支路长 0.35 ns', { la: 0.15, lb: 0.5, min: 0 }], ['片内差异 ±8%，共用的一段很长', { com: 1.5, ocv: 0.08, crpr: false }],
               ['两个周期的乘法，只写一半', { T: 4, max: 6.5, min: 0.3, n: 2, m: 0 }], ['两个周期的乘法，写全', { T: 4, max: 6.5, min: 0.3, n: 2, m: 1 }]];
    var inputs = {}, vals = {}, box = h('div', { style: 'display:grid;grid-template-columns:repeat(auto-fit,minmax(190px,1fr));gap:4px 20px;margin:10px 0 8px' });
    DEF.forEach(function (d) {
      vals[d[0]] = h('b', { style: 'font-family:var(--mono);color:var(--ink)' });
      inputs[d[0]] = h('input', { type: 'range', min: d[2], max: d[3], step: d[4], 'aria-label': d[1], style: 'width:100%', oninput: function () {
        p[d[0]] = parseFloat(this.value);
        if (d[0] === 'max' && p.min > p.max) p.min = p.max;
        if (d[0] === 'min' && p.min > p.max) p.max = p.min;
        paint();
      } });
      box.appendChild(h('label', { style: 'display:block;font-size:13.5px;color:var(--ink2)' }, [h('span', { style: 'display:flex;justify-content:space-between' }, [h('span', { text: d[1] }), vals[d[0]]]), inputs[d[0]]]));
    });
    function seg(label, items, get, set) {
      var s = h('div', { class: 'seg', role: 'group', 'aria-label': label });
      items.forEach(function (x) { s.appendChild(h('button', { type: 'button', style: 'font-family:var(--font)', text: x[0], onclick: function () { set(x[1]); paint(); } })); });
      s.show = function () { [].forEach.call(s.children, function (b, i) { var on = get() === items[i][1]; b.className = on ? 'on' : ''; b.setAttribute('aria-pressed', on); }); };
      return s;
    }
    var segs = [seg('工艺角', CORNER, function () { return p.k; }, function (v) { p.k = v; }),
                seg('建立时间给几个周期', [['1 个周期', 1], ['2 个周期', 2], ['3 个周期', 3]], function () { return p.n; }, function (v) { p.n = v; p.m = Math.min(p.m, v - 1); }),
                seg('保持时间往回搬几个周期', [['hold 不搬', 0], ['搬回 1 个', 1], ['搬回 2 个', 2]], function () { return p.m; }, function (v) { p.m = v; if (p.n < v + 1) p.n = v + 1; }),
                seg('共用的一段还回来', [['CRPR 开', true], ['关', false]], function () { return p.crpr; }, function (v) { p.crpr = v; })];
    var pre = h('div', { class: 'wrow', style: 'flex-wrap:wrap;gap:8px' });
    PRE.forEach(function (x) { pre.appendChild(h('button', { type: 'button', class: 'b', text: x[0], onclick: function () { for (var k in BASE) p[k] = BASE[k]; for (k in x[1]) p[k] = x[1][k]; paint(); } })); });
    var pic = h('div', { style: 'margin-top:6px' }), rep = h('div', { style: 'display:grid;grid-template-columns:repeat(auto-fit,minmax(300px,1fr));gap:12px 26px;margin-top:6px' });

    function txt(x, y, s, o) { o = o || {}; return h('text', { x: x, y: y, 'font-size': o.size || 12, 'text-anchor': o.anchor || 'middle', fill: 'var(--' + (o.c || 'ink') + ')', 'font-weight': o.w || 500, 'font-family': o.mono ? 'var(--mono)' : 'var(--font)', text: s }); }

    function report(title, d, prev) {
      var ok = d.slack >= -1e-9, rows = [];
      function line(name, v, cls, was) {
        var moved = was != null && Math.abs(was - v) > 5e-4;
        rows.push(h('div', { style: 'display:flex;justify-content:space-between;gap:12px;padding:1px 6px;border-radius:4px;' + (moved ? 'background:var(--gold-bg);' : '') + (cls === 'sum' ? 'border-top:1px solid var(--line);font-weight:650;' : '') },
          [h('span', { text: name }), h('span', { style: 'font-family:var(--mono)', text: f3(v) })]));
      }
      d.at.forEach(function (x, i) { line(x[0], x[1], '', prev && prev.at[i][1]); });
      line('数据到达', d.arrival, 'sum', prev && prev.arrival);
      d.req.forEach(function (x, i) { line(x[0], x[1], '', prev && prev.req[i][1]); });
      line(title === '建立时间' ? '最晚必须到' : '最早可以到', d.required, 'sum', prev && prev.required);
      return h('div', { style: 'font-size:13.5px;line-height:1.65' }, [h('div', { style: 'font-weight:700;margin-bottom:2px', text: title })].concat(rows).concat([
        h('div', { style: 'display:flex;justify-content:space-between;margin-top:4px;padding:3px 6px;border-radius:4px;font-weight:700;background:var(--' + (ok ? 'mem' : 'hot') + '-bg);color:var(--' + (ok ? 'mem' : 'hot') + ')' },
          [h('span', { text: 'slack（' + (ok ? '满足' : '违例') + '）' }), h('span', { style: 'font-family:var(--mono)', text: f3(d.slack) })])]));
    }

    function paint() {
      DEF.forEach(function (d) { inputs[d[0]].value = p[d[0]]; vals[d[0]].textContent = d[0] === 'ocv' ? '±' + Math.round(100 * p.ocv) + '%' : p[d[0]].toFixed(2) + d[5]; });
      segs.forEach(function (s) { s.show(); });
      var c = M.calc(p), kids = [], L = 74, R = 16, end = Math.max(p.n * p.T + 1.2 * p.k * (p.com + p.lb), c.setup.arrival) * 1.03 + 0.2;
      var X = function (t) { return L + (W - L - R) * t / end; };
      function clock(y, shift, name, c0) {                    // 一根时钟线：每个周期一个沿，整体晚 shift
        var d = 'M' + X(0) + ' ' + (y + 18), t;
        for (t = 0; t * p.T + shift < end; t++) { var a = X(t * p.T + shift), b = X(Math.min((t + 0.5) * p.T + shift, end)); d += 'H' + a + 'V' + y + 'H' + b + 'V' + (y + 18); }
        kids.push(h('path', { d: d + 'H' + X(end), fill: 'none', stroke: 'var(--' + c0 + ')', 'stroke-width': 1.6 }));
        kids.push(txt(L - 8, y + 14, name, { anchor: 'end', c: c0, w: 650 }));
      }
      var a0 = p.k * (p.com + p.la), b0 = p.k * (p.com + p.lb);
      clock(22, a0, 'A 的时钟', 'seq');
      clock(112, b0, 'B 的时钟', 'data');
      // 两支箭：建立时间看哪个沿，保持时间看哪个沿
      function arrow(x0, x1, y1, ok, name, dy) {
        var col = 'var(--' + (ok ? 'mem' : 'hot') + ')';
        kids.push(h('path', { d: 'M' + x0 + ' 42L' + x1 + ' ' + y1, stroke: col, 'stroke-width': 1.8, fill: 'none' }));
        kids.push(h('circle', { cx: x1, cy: y1, r: 3.4, fill: col }));
        kids.push(h('text', { x: (x0 + x1) / 2 + 8, y: 78 + dy, 'font-size': 12.5, fill: col, 'font-weight': 700, 'font-family': 'var(--font)', style: 'paint-order:stroke;stroke:var(--paper);stroke-width:6px;stroke-linejoin:round', text: name }));
      }
      var ha = (p.n - 1 - p.m) * p.T;
      arrow(X(a0), X(p.n * p.T + b0), 110, c.setup.slack >= -1e-9, '建立时间看这个沿', 0);
      arrow(X(a0), X(ha + b0), 110, c.hold.slack >= -1e-9, '保持时间看这个沿', ha > 0 ? 16 : 22);
      for (var t = 0; t <= end; t += end > 14 ? 2 : 1) kids.push(txt(X(t), 148, String(t), { size: 11, c: 'ink3', mono: true }));
      kids.push(txt(L - 8, 148, 'ns', { size: 11, c: 'ink3', anchor: 'end' }));
      pic.innerHTML = ''; rep.innerHTML = '';
      pic.appendChild(h('svg', { viewBox: '0 6 ' + W + ' 148', width: '100%', role: 'img', 'aria-label': '建立时间 slack ' + f3(c.setup.slack) + '，保持时间 slack ' + f3(c.hold.slack) }, kids));
      rep.appendChild(report('建立时间', c.setup, old && old.setup));
      rep.appendChild(report('保持时间', c.hold, old && old.hold));
      old = c;
    }
    var top = h('div', { class: 'wrow', style: 'flex-wrap:wrap;gap:8px 12px' }, segs);
    el.appendChild(pre); el.appendChild(box); el.appendChild(top); el.appendChild(pic); el.appendChild(rep);
    el.appendChild(h('div', { class: 'wnote', text: '黄底的是刚才那一下改动过的行。工艺角把所有的延迟一起乘上 2.0、1.0 或 0.64（core_trap 在三个角的实测比例）；片内差异让同一颗芯片里走得慢的更慢、走得快的更快。' }));
    paint();
  }
  slacklab.model = M;
  window.LAB_WIDGETS = window.LAB_WIDGETS || {};
  window.LAB_WIDGETS.slacklab = slacklab;
})();

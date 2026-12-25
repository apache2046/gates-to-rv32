/* 同步器平均多久出一次错：选一种触发器，拖动时钟频率和信号变化的快慢，看两级、三级、四级各能撑多久。
   sky130 的几个数来自页面里 id="mtbf-data" 的 JSON（labs/cdc/tau.json，用 ngspice 量的）。算法和 labs/cdc/mtbf.py 相同。 */
(function () {
  'use strict';
  var YEAR = 365.25 * 86400;
  var M = {
    /* 以 10 为底的 MTBF（秒）的对数。频率 MHz，时间 ps；over 是触发器自己每个周期要用掉的那一截 */
    lg: function (p) {
      var s = (p.stages - 1) * (1e6 / p.fc - p.over);
      return { s: s, k: s / p.tau, hits: p.tw * p.fc * p.fd, lg: s / p.tau * Math.LOG10E - Math.log10(p.tw * p.fc * p.fd * p.n) };
    }
  };

  function sup(n) { return String(n).replace('-', '⁻').replace(/\d/g, function (d) { return '⁰¹²³⁴⁵⁶⁷⁸⁹'[d]; }); }
  function sci(lg) { var e = Math.floor(lg), m = Math.pow(10, lg - e); if (m >= 9.95) { m = 1; e += 1; } return m.toFixed(1) + ' × 10' + sup(e); }
  function comma(x) { return Math.round(x).toString().replace(/\B(?=(\d{3})+(?!\d))/g, ','); }
  function num(x) { return x >= 1e6 ? sci(Math.log10(x)) : x >= 100 ? comma(x) : x >= 1 ? String(+x.toPrecision(3)) : String(+x.toPrecision(2)); }
  function say(lg) {
    if (lg < 5.4) {
      var s = Math.pow(10, lg);
      return s < 1e-9 ? '不到 1 纳秒' : s < 1e-6 ? (s * 1e9).toPrecision(2) + ' 纳秒' : s < 1e-3 ? num(s * 1e6) + ' 微秒' : s < 0.1 ? num(s * 1e3) + ' 毫秒' : s < 100 ? num(s) + ' 秒' : s < 7200 ? Math.round(s / 60) + ' 分钟' : Math.round(s / 3600) + ' 小时';
    }
    var y = lg - Math.log10(YEAR);
    return y < 0 ? Math.round(Math.pow(10, lg) / 86400) + ' 天' : y < 5 ? comma(Math.pow(10, y)) + ' 年' : sci(y) + ' 年';
  }
  M.say = say;

  function mtbf(el) {
    var h = window.LAB.h, d = JSON.parse(document.getElementById('mtbf-data').textContent);
    var FF = [['sky130，慢角', { tau: d.ss.tau, tw: d.ss.tw, over: d.ss.tcq + d.ss.tsu }], ['sky130，典型', { tau: d.tt.tau, tw: d.tt.tw, over: d.tt.tcq + d.tt.tsu }],
              ['65 nm，Golson 的例子', { tau: 44, tw: 350, over: 400 }], ['28 nm，Ginosar 的例子', { tau: 10, tw: 20, over: 0 }]];
    var st = { ff: 0, fc: 200, fd: 10, n: 1 };
    // 滑块按对数走；频率取两位有效数字
    function slider(name, key, lo, hi, fmt) {
      var out = h('b', { style: 'font-family:var(--mono);color:var(--ink)' });
      var inp = h('input', { type: 'range', min: 0, max: 1000, 'aria-label': name, style: 'width:100%', oninput: function () { st[key] = +(lo * Math.pow(hi / lo, this.value / 1000)).toPrecision(2); paint(); } });
      return { key: key, show: function () { inp.value = Math.round(1000 * Math.log(st[key] / lo) / Math.log(hi / lo)); out.textContent = fmt(st[key]); },
               el: h('label', { style: 'display:block;font-size:13.5px;color:var(--ink2)' }, [h('span', { style: 'display:flex;justify-content:space-between' }, [h('span', { text: name }), out]), inp]) };
    }
    var S = [slider('采样时钟 f_c', 'fc', 10, 2000, function (v) { return v + ' MHz'; }),
             slider('信号每秒变几次 f_d', 'fd', 0.001, 1000, function (v) { return v >= 1 ? v + ' 百万次' : comma(v * 1e6) + ' 次'; }),
             slider('芯片里有几个这样的同步器', 'n', 1, 100000, function (v) { return comma(v) + ' 个'; })];
    var seg = h('div', { class: 'seg', role: 'group', 'aria-label': '选触发器' });
    FF.forEach(function (x, i) { seg.appendChild(h('button', { type: 'button', style: 'font-family:var(--font)', text: x[0], onclick: function () { st.ff = i; paint(); } })); });
    var grid = h('div', { style: 'display:grid;grid-template-columns:repeat(auto-fit,minmax(220px,1fr));gap:6px 22px;margin:10px 0 4px' }, S.map(function (s) { return s.el; }));
    var pic = h('div', { style: 'margin-top:8px' }), note = h('div', { class: 'wnote', 'aria-live': 'polite' });

    var W = 840, L = 74, R = 24, LO = -6, HI = 36;
    function X(lg) { return L + (W - L - R) * (Math.min(Math.max(lg, LO), HI) - LO) / (HI - LO); }
    function txt(x, y, s, o) { o = o || {}; return h('text', { x: x, y: y, 'font-size': o.size || 12.5, 'text-anchor': o.anchor || 'middle', fill: 'var(--' + (o.c || 'ink') + ')', 'font-weight': o.w || 500, 'font-family': o.mono ? 'var(--mono)' : 'var(--font)', text: s }); }
    var MARKS = [[-3, '1 毫秒'], [0, '1 秒'], [Math.log10(86400), '1 天'], [Math.log10(10 * YEAR), '10 年'], [Math.log10(1.4e10 * YEAR), '宇宙的年龄']];

    function paint() {
      [].forEach.call(seg.children, function (b, i) { b.className = i === st.ff ? 'on' : ''; b.setAttribute('aria-pressed', i === st.ff); });
      S.forEach(function (s) { s.show(); });
      var f = FF[st.ff][1], T = 1e6 / st.fc, kids = [], ten = Math.log10(10 * YEAR);
      MARKS.forEach(function (m) {
        kids.push(h('line', { x1: X(m[0]), x2: X(m[0]), y1: 24, y2: 148, stroke: 'var(--' + (m[0] === ten ? 'gold' : 'fig-grid') + ')', 'stroke-width': m[0] === ten ? 1.8 : 1.2, 'stroke-dasharray': m[0] === ten ? '5 4' : null }));
        kids.push(txt(X(m[0]), 16, m[1], { size: 12, c: m[0] === ten ? 'gold' : 'ink3', w: m[0] === ten ? 700 : 500 }));
      });
      var res = [2, 3, 4].map(function (k) { return M.lg({ stages: k, fc: st.fc, fd: st.fd, n: st.n, tau: f.tau, tw: f.tw, over: f.over }); });
      res.forEach(function (r, i) {
        var y = 32 + i * 40, x1 = X(r.lg), c = r.lg < 0 ? 'hot' : r.lg < ten + 3 ? 'gold' : 'mem', s = r.s <= 0 ? '周期太短，什么也没留下' : say(r.lg);
        kids.push(txt(L - 10, y + 17, (i + 2) + ' 级', { anchor: 'end', w: 650 }));
        kids.push(h('rect', { x: L, y: y, width: Math.max(x1 - L, 2), height: 26, rx: 4, fill: 'var(--' + c + '-bg)', stroke: 'var(--' + c + ')', 'stroke-width': 1.3 }));
        var inside = x1 - L > 190;
        kids.push(txt(inside ? x1 - 10 : Math.max(x1, L) + 10, y + 17.5, s + (r.lg > HI ? ' →' : ''), { anchor: inside ? 'end' : 'start', c: c, w: 700, size: 13.5 }));
      });
      pic.innerHTML = '';
      pic.appendChild(h('svg', { viewBox: '0 0 ' + W + ' 154', width: '100%', role: 'img', 'aria-label': '两级 ' + say(res[0].lg) + '，三级 ' + say(res[1].lg) + '，四级 ' + say(res[2].lg) }, kids));
      note.innerHTML = '';
      note.appendChild(h('div', {}, ['τ = ' + f.tau + ' ps，T_W = ' + f.tw + ' ps。每个同步器每秒撞进窗口 ' + num(res[0].hits) + ' 次。周期 ' + num(T) + ' ps，去掉触发器自己的 ' + f.over + ' ps，每多一级多出 ' + num(Math.max(res[0].s, 0)) + ' ps 的稳定时间，是 τ 的 ',
        h('b', { text: num(Math.max(res[0].k, 0)) + ' 倍' }), '。']));
      note.appendChild(h('div', {}, ['黄线是 10 年。芯片要用的年数，除以“平均多久出一次错”，差不多就是这些年里出错的可能性。用 10 年、要小于 1%，就得在黄线右边再多出 100 倍。']));
    }
    el.appendChild(h('div', { class: 'wrow' }, [seg])); el.appendChild(grid); el.appendChild(pic); el.appendChild(note);
    paint();
  }
  mtbf.model = M;
  window.LAB_WIDGETS = window.LAB_WIDGETS || {};
  window.LAB_WIDGETS.mtbf = mtbf;
})();

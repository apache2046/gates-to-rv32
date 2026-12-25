/* 时空图试验台：同一段程序，换处理器、换存储器的快慢，看每条指令什么时候派遣、什么时候算、什么时候提交。
   数据由 @gen ooo_data 放进页面：cpu/ooo/labdata.py 把 54 种组合都真的仿真过一遍。这里只负责显示，不模拟。 */
window.LAB_WIDGETS.ooolab = function (el, args) {
  'use strict';
  var h = LAB.h, D = JSON.parse(document.getElementById('ooo-lab').textContent);
  var SAY = {
    gather: ['互不相关的取数', '每圈先取一个下标，再到表里取数。一圈和一圈没有关系。'], chase: ['链表', '下一次的地址，就是这一次取回来的数。'],
    copy4: ['抄四个字', '一圈四条取数、四条存数，谁也不等谁。'], alias: ['地址未知的存数', '前面有一条存数，地址要等除法算完才知道。'],
    wrong: ['猜错了方向', '分支要跳，取指时猜的是不跳；它前面还有一条慢的取数。'], precise: ['慢的在前，出错的在后', '取数的地址没有对齐，可是它前面有一条除法还没做完。']
  };
  var CORE = { dual: '双发射，按序', ooo16: '乱序，ROB 16 项', ooo64: '乱序，ROB 64 项' }, LAT = { 0: '当个周期就给', 6: '晚 6 个周期', 20: '晚 20 个周期' };
  var prog = SAY[args.p] ? args.p : 'gather', core = 'ooo16', lat = 6, sel = 2;
  el.appendChild(h('style', { text:
    '.olab .top{display:flex;flex-wrap:wrap;gap:7px 9px;align-items:center;margin-bottom:8px}.olab .top>span{font:600 13.5px var(--font);color:var(--ink2);min-width:3.6em}.olab .say{color:var(--ink2);font-size:14.5px;margin:6px 0 10px}' +
    '.olab .cmp{display:grid;grid-template-columns:max-content 1fr max-content;gap:5px 12px;align-items:center;font-size:13.6px;margin:4px 0 12px}.olab .cmp i{display:block;height:13px;border-radius:4px;background:var(--io-bg);border:1px solid var(--io)}' +
    '.olab .cmp .on{font-weight:700}.olab .cmp i.on{background:var(--accent-bg);border-color:var(--accent)}.olab .art{overflow-x:auto}.olab .art svg{display:block}.olab .row{cursor:pointer}' +
    '.olab .tell{margin-top:8px;padding:8px 14px;border-radius:9px;background:var(--accent-bg);font-size:14.6px;min-height:3em}.olab .tell code{font-size:13.2px}.olab .lgd{display:flex;flex-wrap:wrap;gap:4px 16px;font-size:12.8px;color:var(--ink2);margin-top:6px}' +
    '.olab .lgd b{display:inline-block;width:20px;height:11px;border-radius:3px;margin-right:6px;vertical-align:-1px}' }));
  var root = h('div', { class: 'olab', tabindex: '0', 'aria-label': '时空图试验台。上下方向键换一条指令' });
  function group(name, keys, zh, get, set) {
    var box = h('div', { class: 'top', role: 'group', 'aria-label': name }, [h('span', { text: name })]);
    var bs = keys.map(function (v) { var b = h('button', { type: 'button', class: 'b', text: zh(v), onclick: function () { set(v); paint(); } }); box.appendChild(b); return [v, b]; });
    root.appendChild(box);
    return function () { bs.forEach(function (x) { var on = x[0] === get(); x[1].classList.toggle('primary', on); x[1].setAttribute('aria-pressed', on); }); };
  }
  var g1 = group('程序', D.progs, function (v) { return SAY[v][0]; }, function () { return prog; }, function (v) { prog = v; sel = 0; });
  var g2 = group('处理器', D.cores, function (v) { return CORE[v]; }, function () { return core; }, function (v) { core = v; });
  var g3 = group('存储器', D.lat, function (v) { return LAT[v]; }, function () { return lat; }, function (v) { lat = v; });
  var say = h('div', { class: 'say' }), cmp = h('div', { class: 'cmp', 'aria-live': 'polite' }), art = h('div', { class: 'art' }), tell = h('div', { class: 'tell', 'aria-live': 'polite' }), key = h('div', { class: 'lgd' });
  [say, cmp, art, key, tell].forEach(function (n) { root.appendChild(n); });
  el.appendChild(root);
  root.addEventListener('keydown', function (e) {
    var n = D.runs[prog + '/' + core + '/' + lat].rows.length;
    if (e.altKey || e.metaKey || e.ctrlKey) return;
    if (e.key === 'ArrowDown' || e.key === 'ArrowUp') { e.preventDefault(); sel = Math.max(0, Math.min(n - 1, sel + (e.key === 'ArrowDown' ? 1 : -1))); paint(); }
  });

  /* 一行 → 画哪几条：[从哪个周期, 到哪个周期, 颜色, 字]。line 开头的是等待 */
  function parts(r) {
    var d = r[2], x = r[3], m = Math.max(r[4], 0), c, e, out = [[d, d, 'ctl', core === 'dual' ? 'ID' : 'DI']];
    if (core === 'dual') {
      e = r[5] || r[6];
      if (x) out.push([x, (m || e + 1) - 1, 'comb', 'EX']);
      if (m) out.push([m, (r[5] || e + 1) - 1, 'mem', 'MEM']);
      if (r[5]) out.push([r[5], r[5], r[7] ? 'hot' : 'seq', 'WB']);
      return { bars: out, dead: r[6], end: e };
    }
    e = r[6] || r[7]; c = r[5] || e - 1;
    out.push([d + 1, (x || e) - 1, 'line-gold', '']);
    if (x) {
      var ld = /^l[bhw]/.test(r[1]), st = /^s[bhw] /.test(r[1]), last = (m || c + 1) - 1, fw = r[4] < 0;
      if (ld || st) { out.push([x, x, 'comb', 'EX'], [x + 1, last - (fw ? 1 : 0), 'line-gold', '']); } else out.push([x, last, 'comb', 'EX']);
      if (m) out.push([m, c, 'mem', 'MEM']);
      if (fw) out.push([c, c, 'gold', 'FW']);
      out.push([c + 1, e - 1, 'line-ink3', '']);
    }
    if (r[6]) out.push([r[6], r[6], r[8] ? 'hot' : 'seq', 'CM']);
    return { bars: out, dead: r[7], end: e };
  }
  function story(r) {
    var d = r[2], x = r[3], m = Math.max(r[4], 0), c = r[5], e, s = '：第 ' + d + ' 个周期';
    if (core === 'dual') {
      s += '离开 ID 段' + (m && r[5] - m > 1 ? '，在 MEM 段等了 ' + (r[5] - m) + ' 个周期，后面的全都陪着等' : m && m - x > 1 ? '，在 EX 段算了 ' + (m - x) + ' 个周期，后面的全都陪着等' : '');
      return s + (r[7] ? '，引发异常。' : r[6] ? '，第 ' + r[6] + ' 个周期作废。' : '，第 ' + r[5] + ' 个周期写回。');
    }
    e = r[6];
    s += '派遣';
    if (!x) return s + '，操作数一直没有等到，第 ' + r[7] + ' 个周期作废。';
    s += x - d > 1 ? '，等了 ' + (x - d - 1) + ' 个周期操作数才齐，第 ' + x + ' 个周期开始算' : '，操作数都是现成的，下一个周期就开始算';
    var ld = /^l[bhw]/.test(r[1]), wait = (m || c) - x - 1;
    if (ld && c && wait > 0) s += '地址，又在访存队列里等了 ' + wait + ' 个周期';
    if (r[4] < 0) s += '，第 ' + c + ' 个周期从队列里拿到前面那条存数的值';
    else if (c && c > x) s += '，第 ' + c + ' 个周期有了结果';
    if (r[7]) return s + '。它在错的路上，或者前面有人引发了异常，第 ' + r[7] + ' 个周期作废，没有留下任何痕迹。';
    if (e - c > 1) s += '。算完以后又等了 ' + (e - c - 1) + ' 个周期，前面的都提交了才轮到它';
    return s + (r[8] ? '。轮到它的时候，才引发异常。' : '，第 ' + e + ' 个周期提交。');
  }

  function paint() {
    var run = D.runs[prog + '/' + core + '/' + lat], rows = run.rows, W = 850, L = 150, RH = 25, CH = 18, kids = [], n = 1, max = 0;
    [g1, g2, g3].forEach(function (f) { f(); });
    say.textContent = SAY[prog][1];
    sel = Math.min(sel, rows.length - 1);
    cmp.textContent = '';
    D.cores.forEach(function (c) { max = Math.max(max, D.runs[prog + '/' + c + '/' + lat].end); });
    D.cores.forEach(function (c) {
      var v = D.runs[prog + '/' + c + '/' + lat].end, on = c === core ? 'on' : '';
      cmp.appendChild(h('span', { class: on, text: CORE[c] })); cmp.appendChild(h('i', { class: on, style: 'width:' + Math.max(1, 100 * v / max) + '%' })); cmp.appendChild(h('span', { class: on, text: '整个程序 ' + v + ' 个周期' }));
    });
    var ps = rows.map(parts);
    ps.forEach(function (p) { n = Math.max(n, p.end); });
    var cw = Math.min(40, (W - L - 4) / n), H = 26 + rows.length * RH + 2, step = cw >= 17 ? 1 : cw >= 8 ? 5 : cw >= 4 ? 10 : 20;
    function X(t) { return L + (t - 1) * cw; }
    function txt(x, y, s, size, c, anchor, w) { return h('text', { x: x, y: y, dy: '.35em', 'font-size': size, 'text-anchor': anchor || 'middle', fill: 'var(--' + c + ')', 'font-weight': w || 600, style: 'font-family:var(--mono)', text: s }); }
    for (var t = 1; t <= n; t++) if (step === 1 || t % step === 0) kids.push(txt(X(t) + cw / 2, 11, String(t), 11.5, 'ink2'));
    rows.forEach(function (r, i) {
      var y = 24 + i * RH, mid = y + CH / 2, g = [];
      if (i === sel) g.push(h('rect', { x: 0, y: y - 3, width: W, height: RH, rx: 5, fill: 'var(--gold-bg)' }));
      g.push(txt(4, mid, r[1], 12, ps[i].dead ? 'ink3' : 'ink', 'start'));
      ps[i].bars.forEach(function (b) {
        if (b[1] < b[0]) return;
        var x = X(b[0]), w = (b[1] - b[0] + 1) * cw;
        if (b[2].slice(0, 5) === 'line-') { g.push(h('path', { d: 'M' + (x + 2) + ',' + mid + ' H' + (x + w - 2), stroke: 'var(--' + b[2].slice(5) + ')', 'stroke-width': 1.8, 'stroke-dasharray': b[2] === 'line-gold' ? '5 4' : null, fill: 'none' })); return; }
        g.push(h('rect', { x: x + .8, y: y, width: Math.max(1.5, w - 1.6), height: CH, rx: Math.min(4, cw / 3), fill: 'var(--' + b[2] + '-bg)', stroke: 'var(--' + b[2] + ')', 'stroke-width': 1.3, opacity: ps[i].dead ? .5 : null }));
        if (w > b[3].length * 7.4 + 3) g.push(txt(x + w / 2, mid, b[3], 10.5, b[2], 'middle', 700));
      });
      if (ps[i].dead) { var cx = X(ps[i].dead) + cw / 2, q = Math.min(5, Math.max(3, cw / 2)); g.push(h('path', { d: 'M' + (cx - q) + ',' + (mid - q) + ' l' + 2 * q + ',' + 2 * q + ' m0,' + -2 * q + ' l' + -2 * q + ',' + 2 * q, stroke: 'var(--hot)', 'stroke-width': 2.2, fill: 'none' })); }
      g.push(h('rect', { x: 0, y: y - 3, width: W, height: RH, fill: 'transparent' }));
      kids.push(h('g', { class: 'row', onclick: function () { sel = i; paint(); root.focus({ preventScroll: true }); } }, g));
    });
    art.textContent = '';
    art.appendChild(h('svg', { viewBox: '0 0 ' + W + ' ' + H, width: W, height: H, role: 'img', 'aria-label': '时空图：' + rows.length + ' 条指令，' + n + ' 个周期', style: 'max-width:100%;height:auto;min-width:640px' }, kids));
    key.textContent = '';
    var items = core === 'dual' ? [['ctl', 'ID'], ['comb', 'EX'], ['mem', 'MEM：访存'], ['seq', 'WB：写回']] :
      [['ctl', 'DI：派遣'], ['gold', '等操作数，或者在访存队列里等', 'dashed'], ['comb', 'EX：在算'], ['mem', '等存储器回信'], ['ink3', '算完了，等前面的提交', 'solid'], ['seq', 'CM：提交']];
    var has = function (f) { return ps.some(function (p) { return p.bars.some(f); }); };             // 图上有才写进图例
    if (has(function (b) { return b[3] === 'FW'; })) items.push(['gold', 'FW：从访存队列里拿到值']);
    if (has(function (b) { return b[2] === 'hot'; })) items.push(['hot', '引发异常']);
    if (ps.some(function (p) { return p.dead; })) items.push(['hot', '作废', 'x']);
    items.forEach(function (x) {
      var c = 'var(--' + x[0], k = x[2], css = k === 'x' ? 'width:auto;height:auto;font:700 17px/11px var(--font);color:' + c + ')' : k ? 'height:0;border-radius:0;border-top:2px ' + k + ' ' + c + ');vertical-align:4px' : 'background:' + c + '-bg);border:1px solid ' + c + ')';
      key.appendChild(h('span', {}, [h('b', { style: css, text: k === 'x' ? '×' : '' }), x[1]]));
    });
    tell.textContent = '';
    tell.appendChild(h('code', { text: rows[sel][1] }));
    tell.appendChild(document.createTextNode(story(rows[sel])));
  }
  paint();
};

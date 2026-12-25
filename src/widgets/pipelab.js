/* 五级流水线试验台：选一段短程序，拨 forwarding、stall、flush 三个开关，
   看每个周期五段里各是谁、哪里用错了值、停机时寄存器对不对。
   数据由 @gen pipe2_lab 在构建时放进页面：cpu/pipe/labdata.py 把每一种组合都真的仿真过一遍。这里只负责显示，不模拟。 */
window.LAB_WIDGETS.pipelab = function (el) {
  'use strict';
  var h = LAB.h, D = JSON.parse(document.getElementById('pipe2-lab').textContent);
  var ST = { F: ['IF', 'io'], D: ['ID', 'ctl'], X: ['EX', 'comb'], M: ['MEM', 'mem'], W: ['WB', 'seq'] }, ORDER = ['F', 'D', 'X', 'M', 'W'];
  var SW = ['forwarding', 'stall', 'flush'], sw = [1, 1, 1], prog = 0, cyc = 1;
  el.appendChild(h('style', { text:
    '.plab:focus-visible{outline-offset:6px}.plab .top{display:flex;flex-wrap:wrap;gap:8px 26px;align-items:center}.plab .top>span{font:600 13.5px var(--font);color:var(--ink2);margin-right:2px}' +
    '.plab .grp{display:flex;flex-wrap:wrap;gap:6px 7px;align-items:center}.plab .tog{display:inline-flex;align-items:center;gap:7px}.plab .tog i{width:9px;height:9px;border-radius:50%;border:1.6px solid currentColor;display:inline-block}' +
    '.plab .tog[aria-pressed=true] i{background:currentColor}.plab .say{margin:10px 0 2px;color:var(--ink2);font-size:14.4px}' +
    '.plab .verdict{margin:10px 0 6px;padding:7px 13px;border-radius:9px;border:1px solid var(--mem);background:var(--mem-bg);font-size:14.6px}.plab .verdict.bad{border-color:var(--hot);background:var(--hot-bg)}' +
    '.plab .verdict b{margin-right:12px}.plab .art{overflow-x:auto}.plab .art svg{display:block;margin:4px 0}.plab .col{cursor:pointer}' +
    '.plab .now{display:flex;flex-wrap:wrap;gap:6px 8px;align-items:center;margin-top:8px}.plab .now h4{margin:0 6px 0 0;font:700 15px var(--font)}' +
    '.plab .st{flex:1 1 118px;min-width:0;border-radius:8px;border:1.4px solid var(--line);padding:4px 9px 5px;background:var(--paper)}.plab .st small{display:block;font:700 11.5px var(--mono)}.plab .st span{font:600 12.6px var(--mono);white-space:nowrap}' +
    '.plab .st.none span{color:var(--ink3);font-weight:500}.plab ul{margin:9px 0 0;padding-left:1.25em}.plab li{margin:3px 0;font-size:14.4px}.plab li.bad{color:var(--hot);font-weight:600}.plab li code{font-size:13px}' +
    '.plab .regs{display:flex;flex-wrap:wrap;gap:5px 7px;margin-top:10px;align-items:center;font-size:13.6px;color:var(--ink2)}.plab .regs span{font:650 12.6px var(--mono);border:1px solid var(--line);border-radius:20px;padding:1px 10px;color:var(--ink)}' +
    '.plab .regs span.bad{border-color:var(--hot);color:var(--hot);background:var(--hot-bg)}' }));

  function num(v) {                                       // 八位十六进制 → 好读的数；不确定的写 x
    if (/[xz]/i.test(v)) return 'x';
    var s = parseInt(v, 16) | 0;
    return Math.abs(s) < 10000 ? String(s) : '0x' + (s >>> 0).toString(16);
  }
  function hex(n) { return '0x' + (n < 16 ? '0' : '') + n.toString(16); }
  function nice(t) {                                      // 反汇编换回源程序里的写法
    return t.replace(/^addi zero, zero, 0$/, 'nop').replace(/^addi (\w+), zero, (-?\w+)$/, 'li $1, $2').replace(/^jalr zero, 0\(ra\)$/, 'ret').replace(/^\.word.*$/, '（数据）');
  }
  function run() { return D.runs[D.progs[prog].id][sw.join('')]; }
  function at(row, t) { var k = t - row[2]; return k >= 0 && k < row[3].length ? row[3][k] : ''; }
  function code(s) { return h('code', { text: s }); }

  var root = h('div', { class: 'plab', tabindex: '0', 'aria-label': '流水线试验台。左右方向键换一个时钟周期' });
  var gProg = h('div', { class: 'grp', role: 'group', 'aria-label': '选一段程序' }), gSw = h('div', { class: 'grp', role: 'group', 'aria-label': '三个开关' });
  var bProg = D.progs.map(function (p, i) { var b = h('button', { type: 'button', class: 'b', text: p.name, onclick: function () { prog = i; pick(); } }); gProg.appendChild(b); return b; });
  var bSw = SW.map(function (s, i) { var b = h('button', { type: 'button', class: 'b tog', onclick: function () { sw[i] ^= 1; pick(); } }, [h('i'), s]); gSw.appendChild(b); return b; });
  var say = h('div', { class: 'say' }), verdict = h('div', { class: 'verdict', 'aria-live': 'polite' }), art = h('div', { class: 'art' });
  var title = h('h4'), prev = h('button', { type: 'button', class: 'b', text: '◀', 'aria-label': '前一个周期', onclick: function () { go(cyc - 1); } });
  var next = h('button', { type: 'button', class: 'b', text: '▶', 'aria-label': '后一个周期', onclick: function () { go(cyc + 1); } });
  var strip = h('div', { class: 'now' }), list = h('ul', { 'aria-live': 'polite' }), regs = h('div', { class: 'regs' });
  [h('div', { class: 'top' }, [h('span', { text: '程序' }), gProg]), h('div', { class: 'top', style: 'margin-top:8px' }, [h('span', { text: '开关' }), gSw]), say, verdict, art,
    h('div', { class: 'now' }, [title, prev, next]), strip, list, regs].forEach(function (n) { root.appendChild(n); });
  el.appendChild(root);
  root.addEventListener('keydown', function (e) {
    if (e.altKey || e.metaKey || e.ctrlKey) return;
    if (e.key === 'ArrowRight') { e.preventDefault(); go(cyc + 1); } else if (e.key === 'ArrowLeft') { e.preventDefault(); go(cyc - 1); }
  });

  /* 换了程序或开关：先停在最值得看的那个周期。用错值的 → 改向 → stall → forwarding 的 */
  function pick() {
    var r = run(), best = 0, i;
    r.rows.forEach(function (row) { row[6].forEach(function (o) { if (!o[7] && (!best || o[0] < best)) best = o[0]; }); });
    if (!best) best = r.r[0] || r.s[0] || 0;
    if (!best) for (i = 0; i < r.rows.length && !best; i++) r.rows[i][6].forEach(function (o) { if (!best && (o[4] === 'MEM' || o[4] === 'WB')) best = o[0]; });
    cyc = best || 5;
    paint();
  }
  function go(t) { cyc = Math.max(1, Math.min(run().c, t)); paint(); }

  function paint() {
    var p = D.progs[prog], r = run(), W = 840, L = 156, RH = 31, CH = 22, cw = Math.min(48, (W - L - 4) / r.c), kids = [], H = 30 + r.rows.length * RH + 2;
    bProg.forEach(function (b, i) { b.classList.toggle('primary', i === prog); b.setAttribute('aria-pressed', i === prog); });
    bSw.forEach(function (b, i) { b.classList.toggle('primary', !!sw[i]); b.setAttribute('aria-pressed', !!sw[i]); });
    say.textContent = p.say;
    function X(t) { return L + (t - 1) * cw; }
    function txt(x, y, s, o) { return h('text', { x: x, y: y, dy: '.35em', 'font-size': o.size || 12, 'text-anchor': o.anchor || 'middle', fill: 'var(--' + (o.c || 'ink') + ')', 'font-weight': o.w || 600, style: 'font-family:var(--' + (o.sans ? 'font' : 'mono') + ')', text: s }); }
    kids.push(h('rect', { x: X(cyc), y: 2, width: cw, height: H - 4, rx: 5, fill: 'var(--gold-bg)', stroke: 'var(--gold)', 'stroke-width': 1.4 }));
    kids.push(txt(L - 10, 13, '周期', { size: 11.5, c: 'ink3', anchor: 'end', sans: true, w: 500 }));
    for (var t = 1; t <= r.c; t++) kids.push(txt(X(t) + cw / 2, 13, String(t), { c: t === cyc ? 'ink' : 'ink2', w: t === cyc ? 750 : 600 }));
    r.rows.forEach(function (row, k) {
      var y = 28 + k * RH, last = '', name = nice(row[1]);
      kids.push(txt(2, y + 11, hex(row[0]).slice(2), { size: 11, c: 'ink3', anchor: 'start', w: 500 }));
      kids.push(txt(24, y + 11, name, { anchor: 'start', c: row[5] ? 'hot' : row[4] ? 'ink3' : 'ink', sans: name === '（数据）' }));
      for (var i = 0; i < row[3].length; i++) {
        var s = row[3][i], tt = row[2] + i, wrong = s === 'X' && row[6].some(function (o) { return o[0] === tt && !o[7]; }), role = wrong ? 'hot' : ST[s][1];
        kids.push(h('rect', { x: X(tt) + 1.5, y: y, width: cw - 3, height: CH, rx: 5, fill: 'var(--' + role + '-bg)', stroke: 'var(--' + role + ')', 'stroke-width': wrong ? 2 : 1.3, 'stroke-dasharray': s === last ? '4 3' : null, opacity: row[4] ? .5 : null }));
        kids.push(txt(X(tt) + cw / 2, y + 11, ST[s][0] + (wrong && cw > 36 ? '!' : ''), { size: cw > 34 ? 11.5 : 10.5, c: role, w: 700 }));
        last = s;
      }
      if (row[4] && row[4] < r.c) {
        var cx = X(row[4] + 1) + cw / 2, cy = y + 11;
        kids.push(h('path', { d: 'M' + (cx - 5) + ',' + (cy - 5) + ' l10,10 m0,-10 l-10,10', stroke: 'var(--hot)', 'stroke-width': 2.2, fill: 'none' }));
      }
    });
    r.rows.forEach(function (row, k) {                      // forwarding：从给的那一格指到用的那一格
      row[6].forEach(function (o) {
        if (o[4] === 'RF' || o[5] < 0) return;
        var tt = o[4] === 'BYP' ? o[0] - 1 : o[0], far = k - o[5] > 1, x = X(tt) + (far ? cw - 6 : cw / 2), y0 = 28 + o[5] * RH + CH, y1 = 28 + k * RH, c = o[4] === 'BYP' ? 'seq' : 'gold';
        kids.push(h('path', { d: 'M' + x + ',' + y0 + ' V' + (y1 - 1), stroke: 'var(--paper)', 'stroke-width': 5, fill: 'none' }));
        kids.push(h('path', { d: 'M' + x + ',' + y0 + ' V' + (y1 - .5), stroke: 'var(--' + c + ')', 'stroke-width': 2.2, fill: 'none', 'marker-end': 'url(#ah-' + c + ')' }));
      });
    });
    for (t = 1; t <= r.c; t++) (function (n) { kids.push(h('rect', { class: 'col', x: X(n), y: 0, width: cw, height: H, fill: 'transparent', onclick: function () { go(n); root.focus({ preventScroll: true }); } })); })(t);
    art.textContent = '';
    art.appendChild(h('svg', { viewBox: '0 0 ' + W + ' ' + H, width: W, height: H, role: 'img', 'aria-label': '时空图：' + r.rows.length + ' 条指令，' + r.c + ' 个周期', style: 'max-width:100%;height:auto' }, kids));

    /* 停机时的寄存器：处理器的，和模拟器算出来的比 */
    var names = [], bad = [];
    Object.keys(p.want).concat(Object.keys(r.regs)).forEach(function (n) { if (names.indexOf(n) < 0) names.push(n); });
    regs.textContent = '';
    regs.appendChild(document.createTextNode('停机时的寄存器：'));
    names.sort(function (a, b) { return a < b ? -1 : 1; }).forEach(function (n) {
      var got = r.regs[n] || '', want = p.want[n] || '00000000', ok = got === want;
      if (!ok) bad.push(n);
      regs.appendChild(h('span', { class: ok ? '' : 'bad', text: n + ' = ' + (got ? num(got) : '没写过') + (ok ? '' : '，应当是 ' + num(want)) }));
    });
    verdict.classList.toggle('bad', bad.length > 0);
    verdict.textContent = '';
    verdict.appendChild(h('b', { text: bad.length ? '✗ 结果不对' : '✓ 结果正确' }));
    verdict.appendChild(document.createTextNode('执行了 ' + r.n + ' 条指令' + (r.n === p.insns ? '' : '（应当是 ' + p.insns + ' 条）') + '，' + r.c + ' 个周期；stall ' + r.s.length + ' 次，改向 ' + r.r.length + ' 次' +
      (r.n === p.insns ? '。' + r.n + ' + 4 + ' + r.s.length + ' + 2 × ' + (r.k.length ? r.r.length : 0) + ' = ' + (r.n + 4 + r.s.length + 2 * (r.k.length ? r.r.length : 0)) : '')));

    /* 选中的这个周期 */
    title.textContent = '第 ' + cyc + ' 个周期';
    prev.disabled = cyc <= 1; next.disabled = cyc >= r.c;
    strip.textContent = ''; list.textContent = '';
    var who = {};
    r.rows.forEach(function (row) { var s = at(row, cyc); if (s) who[s] = row; });
    ORDER.forEach(function (s) {
      var row = who[s], role = ST[s][1];
      strip.appendChild(h('div', { class: 'st' + (row ? '' : ' none'), style: row ? 'border-color:var(--' + role + ');background:var(--' + role + '-bg)' : '' },
        [h('small', { text: ST[s][0], style: 'color:var(--' + (row ? role : 'ink3') + ')' }), h('span', { text: row ? nice(row[1]) : '空' })]));
    });
    function line(parts, bad) { list.appendChild(h('li', { class: bad ? 'bad' : '' }, parts)); }
    var x = who.X;
    if (x) x[6].forEach(function (o) {
      if (o[0] !== cyc) return;
      var maker = o[5] >= 0 ? r.rows[o[5]] : null, load = maker && /^l[bhw]/.test(maker[1]);
      var from = { MEM: '，来自 MEM 段那条还没写回的结果（forwarding）', WB: '，来自 WB 段那条还没写回的结果（forwarding）', BYP: '，寄存器堆同一个周期先写后读', RF: '，从寄存器堆正常读到' }[o[4]];
      if (o[7]) line(['EX：', code(nice(x[1])), ' 用的 ' + o[2] + ' = ' + num(o[3]) + from]);
      else line(['EX：', code(nice(x[1])), ' 用的 ' + o[2] + ' = ' + num(o[3]) + (o[4] === 'MEM' && load ? '，那是取数的地址，不是取到的数' : num(o[3]) === 'x' ? '，读得太早，寄存器还没写过' : '，读得太早，是旧值') + '；应当是 ' + num(o[6])], true);
    });
    if (r.s.indexOf(cyc) >= 0) line(['stall：', code(nice(who.D[1])), ' 在 ID 多等一个周期，IF 也跟着等；下个周期 EX 里是 bubble']);
    if (r.r.indexOf(cyc) >= 0) {
      var killed = r.k.indexOf(cyc) >= 0;
      line(['改向：', code(nice(x[1])), ' 让 PC 换到别处；' + (killed ? 'ID、IF 里的两条作废（flush）' : 'ID、IF 里的两条没有人拦，会接着执行')], !killed);
    } else if (r.k.indexOf(cyc) >= 0) line([code('ebreak'), ' 到了 EX：后面取进来的作废']);
    if (who.W && who.W[7]) line(['WB：', code(nice(who.W[1])), ' 写 ' + who.W[7] + ' = ' + num(who.W[8])]);
    if (!list.firstChild) line(['没有要特别留意的事，每条指令往前挪一段']);
  }
  pick();
};

/* 锁存器与触发器：三个门级电路，每个门 1 ns。点输入，一纳秒一纳秒地看值怎样沿着线传过去，波形跟着往右长。
   网表和 labs/latchff 的 sr_latch.sv、d_latch.sv、dff_ms.sv 一样；计算部分在 .model 里，和 Icarus 逐纳秒对照过。 */
window.LAB_WIDGETS.latchlab = function (el, args) {
  var h = LAB.h, M = window.LAB_WIDGETS.latchlab.model;
  var TABS = [['sr', 'SR 锁存器'], ['dlatch', 'D 锁存器'], ['dff', 'D 触发器']];
  var which = args.circuit || 'sr', fb = false, auto = true, timer = 0, queue = [], S, since = 0, saved = null, note = '';

  el.appendChild(h('style', { text:
    '.ll svg text{font-family:var(--font);dominant-baseline:central}.ll svg .m{font-family:var(--mono)}' +
    '.ll-pic,.ll-wave{overflow-x:auto}.ll-pic svg,.ll-wave svg{display:block;max-width:100%;height:auto;margin:4px auto}' +
    '.ll-in{align-items:flex-end;gap:12px 14px;margin:14px 0 2px}.ll-in .b{height:44px}.ll .bitbtn:disabled{opacity:.45;cursor:default}' +
    '.ll-ctl{margin:10px 0 0;padding-top:10px;border-top:1px dashed var(--line)}' }));
  var box = h('div', { class: 'll' });
  var seg = h('span', { class: 'seg', role: 'group', 'aria-label': '选电路' });
  TABS.forEach(function (t) { seg.appendChild(h('button', { type: 'button', 'data-c': t[0], text: t[1], style: 'font-family:var(--font)', onclick: function () { pick(t[0], false); } })); });
  var fbBox = h('input', { type: 'checkbox', onchange: function () { pick(which, fbBox.checked); } });
  var fbLab = h('label', null, [fbBox, '把 qn 接回 d']);
  var ins = h('div', { class: 'wrow ll-in' }), pic = h('div', { class: 'll-pic' }), wav = h('div', { class: 'll-wave' });
  var msg = h('div', { class: 'wnote', 'aria-live': 'polite', style: 'min-height:3.4em' });
  var pace = h('span', { class: 'seg', role: 'group', 'aria-label': '快慢' });
  [['1', '自动走到稳定'], ['', '我来一步一步走']].forEach(function (p) {
    pace.appendChild(h('button', { type: 'button', 'data-p': p[0], text: p[1], style: 'font-family:var(--font)', onclick: function () { auto = !!p[0]; stop(); if (auto) go([]); paint(); } }));
  });
  var stepBtn = h('button', { type: 'button', class: 'b primary', text: '走 1 ns', onclick: function () { stop(); tick(); paint(); } });
  var moreBtn = h('button', { type: 'button', class: 'b', text: '再走 12 ns', onclick: function () { go([{ wait: 12 }]); } });
  var resetBtn = h('button', { type: 'button', class: 'b', text: '重新上电', onclick: function () { pick(which, fb); } });
  box.appendChild(h('div', { class: 'wrow' }, [seg, fbLab]));
  box.appendChild(ins); box.appendChild(pic); box.appendChild(msg); box.appendChild(wav);
  box.appendChild(h('div', { class: 'wrow ll-ctl' }, [pace, stepBtn, moreBtn, resetBtn]));
  box.appendChild(h('div', { class: 'hint', text: '粗的青绿线是 1，灰线是 0，红虚线是 x（还不知道）。黄色的门，下一纳秒输出要变。' }));
  el.appendChild(box);

  /* ── 时间往前走 ── */
  function sig(k) { return S.hist[k][S.t]; }
  function put(vals) { Object.keys(vals).forEach(function (k) { S.inp[k] = vals[k]; S.hist[k][S.t] = vals[k]; }); if (fb) S.hist.d[S.t] = S.st.qn; }
  function tick() {                                 // 1 ns：所有的门按此刻的值各算一次
    S.st = M.step(which, S.st, S.inp, fb); S.t++;
    Object.keys(S.hist).forEach(function (k) { S.hist[k][S.t] = k in S.inp ? S.inp[k] : k === 'd' ? S.st.qn : S.st[k]; });
  }
  function flips(k, from) { var n = 0, a = S.hist[k], i; for (i = from + 1; i <= S.t; i++) if (a[i] !== a[i - 1]) n++; return n; }
  function stop() { if (timer) clearInterval(timer); timer = 0; queue = []; }
  /* 依次做几件事：{set: {…}} 改输入，{wait: n} 走 n 纳秒，{settle: 1} 走到稳定，{say: '…'} 改说明 */
  function go(list) {
    stop();
    queue = list.concat([{ settle: 1 }, { wait: 2 }]);
    var slow = !(window.matchMedia && window.matchMedia('(prefers-reduced-motion: reduce)').matches);
    if (!slow) { while (queue.length) one(); paint(); return; }
    one(); paint();
    timer = setInterval(function () { if (!queue.length) { stop(); paint(); return; } one(); paint(); }, 170);
  }
  function one() {                                  // 往前走 1 ns；不花时间的事一并做掉
    while (queue.length) {
      var q = queue[0];
      if (q.set) { if (q.what) mark(q.what); put(q.set); queue.shift(); continue; }       // 不写 what：算在上一件事里
      if (q.settle) { q.n = (q.n || 0) + 1; if (!M.pending(which, S.st, S.inp, fb).length || q.n > 22) { queue.shift(); continue; } tick(); return; }
      if (q.wait > 0) { q.wait--; tick(); if (!q.wait) queue.shift(); return; }
      queue.shift();
    }
  }
  function mark(what) { since = S.t; saved = { q: S.st.q, what: what }; }
  function change(vals, what) {
    stop();
    if (auto) go([{ set: vals, what: what }]);
    else { mark(what); put(vals); paint(); }
  }

  /* ── 说明文字 ── */
  function say() {
    var pend = M.pending(which, S.st, S.inp, fb), n = flips('q', since), q = S.st.q, busy = pend.length > 0;
    if (!saved) return M.hello(which, fb);
    var s = saved.what + '。';
    if (n > 4) return s + '已经过了 ' + (S.t - since) + ' ns，q 来回翻了 ' + n + ' 次，还停不下来。' + M.why(which, S.inp, fb, S.st, true);
    if (busy) return s + '第 ' + S.t + ' ns，下一纳秒要变的门输出：' + pend.join('、') + '（图上黄色的门）。';
    s += n > 1 ? 'q 一共翻了 ' + n + ' 次，现在是 ' + q + '。' : n ? 'q 从 ' + saved.q + ' 变成 ' + q + '，在 ' + last('q') + ' ns 之后。' : 'q 没有动，还是 ' + q + '。';
    return s + M.why(which, S.inp, fb, S.st, false);
  }
  function last(k) { var a = S.hist[k], i = S.t; while (i > since && a[i] === a[i - 1]) i--; return i - since; }

  /* ── 画电路 ── */
  function col(v) { return v === 1 ? 'var(--data)' : v === 0 ? 'var(--io)' : 'var(--hot)'; }
  function wire(d, v) {
    return '<path d="' + d + '" fill="none" stroke="' + col(v) + '" stroke-width="' + (v === 1 ? 3 : v === 0 ? 2 : 2.4) + '"' + (v === 'x' ? ' stroke-dasharray="6 4"' : '') + ' stroke-linecap="round" stroke-linejoin="round"/>';
  }
  function dot(x, y, v) { return '<circle cx="' + x + '" cy="' + y + '" r="3.6" fill="' + col(v) + '"/>'; }
  function text(x, y, s, o) {
    o = o || {};
    return '<text x="' + x + '" y="' + y + '" text-anchor="' + (o.a || 'middle') + '" font-size="' + (o.s || 13) + '" font-weight="' + (o.w || 600) + '" fill="' + (o.c || 'var(--ink)') + '"' + (o.m ? ' class="m"' : '') + '>' + s + '</text>';
  }
  function tag(x, y, name, v, a) { return text(x, y, name + ' <tspan fill="' + col(v) + '">' + v + '</tspan>', { a: a || 'start', m: 1, s: 14.5, w: 700 }); }
  var hot = {};
  function gate(kind, x, y, out, s) {               // 一个门；马上要变的涂成黄色
    s = s || 1.08;
    var w = 46 * s, hh = 34 * s, bw = w - 8 * s, d, on = hot[out], c = on ? 'var(--gold)' : 'var(--comb)', f = on ? 'var(--gold-bg)' : 'var(--comb-bg)';
    if (kind === 'nand') d = 'M' + x + ',' + y + ' H' + (x + bw - hh / 2) + ' A' + hh / 2 + ',' + hh / 2 + ' 0 0 1 ' + (x + bw - hh / 2) + ',' + (y + hh) + ' H' + x + ' Z';
    else if (kind === 'nor') d = 'M' + x + ',' + y + ' Q' + (x + bw * .55) + ',' + y + ' ' + (x + bw) + ',' + (y + hh / 2) + ' Q' + (x + bw * .55) + ',' + (y + hh) + ' ' + x + ',' + (y + hh) + ' Q' + (x + 9 * s) + ',' + (y + hh / 2) + ' ' + x + ',' + y + ' Z';
    else d = 'M' + x + ',' + y + ' L' + (x + bw) + ',' + (y + hh / 2) + ' L' + x + ',' + (y + hh) + ' Z';
    var st = 'fill="' + f + '" stroke="' + c + '" stroke-width="' + (on ? 2.4 : 1.6) + '" stroke-linejoin="round"', dx = kind === 'nor' ? 4 * s : 0;
    return { s: '<path d="' + d + '" ' + st + '/><circle cx="' + (x + bw + 4 * s) + '" cy="' + (y + hh / 2) + '" r="' + 3.6 * s + '" ' + st + '/>',
      a: [x + dx, y + hh * .28], b: [x + dx, y + hh * .72], i: [x, y + hh / 2], o: [x + w, y + hh / 2] };
  }
  function svg(w, hh, body, label, x0) { return '<svg viewBox="' + (x0 || 0) + ' 0 ' + w + ' ' + hh + '" width="' + w + '" height="' + hh + '" role="img" aria-label="' + label + '">' + body + '</svg>'; }
  /* 两个首尾相接的门：上面输出 p，下面输出 n。(x, y) 是上面那个门的左上角 */
  function pair(kind, x, y, p, n, dy) {
    var g1 = gate(kind, x, y, p), g2 = gate(kind, x, y + dy, n), xr = g1.o[0], v = S.st, m = (g1.o[1] + g2.o[1]) / 2;
    var o = wire('M' + g1.o + ' H' + (xr + 16) + ' V' + (m - 9) + ' H' + (x - 16) + ' V' + g2.a[1] + ' H' + g2.a[0], v[p]) +
      wire('M' + g2.o + ' H' + (xr + 26) + ' V' + (m + 9) + ' H' + (x - 26) + ' V' + g1.b[1] + ' H' + g1.b[0], v[n]) +
      dot(xr + 16, g1.o[1], v[p]) + dot(xr + 26, g2.o[1], v[n]);
    return { s: o + g1.s + g2.s, a: g1.a, b: g2.b, p: g1.o, n: g2.o };
  }
  function latch(ox, oy, pre, dSig, enSig, p, n) {  // 一个 D 锁存器：左边管放行，右边管记住
    var v = S.st, y3 = oy, nd = gate('nand', ox + 92, y3, pre + 'sn'), ne = gate('nand', ox + 92, y3 + 84, pre + 'rn'), pr = pair('nand', ox + 214, y3 + 8.1, p, n, 67.8);
    var dv = dSig === 'd' && fb ? S.st.qn : val(dSig), ev = val(enSig), ni = gate('not', ox + 22, ne.b[1] - 14.7, pre + 'dn', .86);
    var o = wire('M' + ox + ',' + nd.a[1] + ' H' + nd.a[0] + ' M' + (ox + 8) + ',' + nd.a[1] + ' V' + ni.i[1] + ' H' + ni.i[0], dv) + dot(ox + 8, nd.a[1], dv) +
      wire('M' + ni.o + ' H' + ne.b[0], v[pre + 'dn']) +
      wire('M' + (ox + 76) + ',' + nd.b[1] + ' H' + nd.b[0] + ' M' + (ox + 76) + ',' + nd.b[1] + ' V' + ne.a[1] + ' H' + ne.a[0], ev) +
      wire('M' + nd.o + ' H' + pr.a[0], v[pre + 'sn']) + wire('M' + ne.o + ' H' + pr.b[0], v[pre + 'rn']);
    return { s: o + ni.s + nd.s + ne.s + pr.s, d: [ox, nd.a[1]], en: [ox + 76, ne.a[1]], p: pr.p, n: pr.n, sn: [ox + 168, nd.o[1]], rn: [ox + 168, ne.o[1]] };
  }
  function val(k) { return k in S.inp ? S.inp[k] : S.st[k]; }
  function drawSR() {
    var p = pair('nor', 250, 24, 'q', 'qn', 96), v = S.st, o = p.s;
    o += wire('M130,' + p.a[1] + ' H' + p.a[0], S.inp.r) + tag(120, p.a[1], 'r', S.inp.r, 'end') + wire('M130,' + p.b[1] + ' H' + p.b[0], S.inp.s) + tag(120, p.b[1], 's', S.inp.s, 'end');
    o += wire('M' + p.p + ' H400', v.q) + tag(410, p.p[1], 'q', v.q) + wire('M' + p.n + ' H400', v.qn) + tag(410, p.n[1], 'qn', v.qn);
    return svg(520, 176, o, 'SR 锁存器的电路图');
  }
  function back(xr, yq, yb, xl, yd, xd) {            // 把 qn 绕回 d；d 的名字写在线的上方
    return wire('M' + xr + ',' + yq + ' V' + yb + ' H' + xl + ' V' + yd + ' H' + xd, S.st.qn) + dot(xr, yq, S.st.qn) + tag(xl + 12, yd - 12, 'd', S.st.qn);
  }
  function drawLatch() {
    var L = latch(150, 24, '', 'd', 'en', 'q', 'qn'), v = S.st, o = '', open = S.inp.en === 1, d = fb ? v.qn : S.inp.d;
    o += '<rect x="142" y="8" width="180" height="160" rx="10" fill="' + (open ? 'var(--data-bg)' : 'var(--paper2)') + '" opacity=".75"/>' + text(312, 158, open ? '门开着' : '门关着', { a: 'end', s: 12.5, c: open ? 'var(--data)' : 'var(--ink3)' });
    o += wire('M96,' + L.d[1] + ' H' + L.d[0], d) + (fb ? '' : tag(88, L.d[1], 'd', d, 'end')) + wire('M96,82 H' + L.en[0], S.inp.en) + dot(L.en[0], 82, S.inp.en) + tag(88, 82, 'en', S.inp.en, 'end');
    o += L.s + text(L.sn[0], L.sn[1] - 11, 'sn', { m: 1, s: 11.5, c: 'var(--ink3)' }) + text(L.rn[0], L.rn[1] + 12, 'rn', { m: 1, s: 11.5, c: 'var(--ink3)' });
    o += wire('M' + L.p + ' H520', v.q) + tag(530, L.p[1], 'q', v.q) + wire('M' + L.n + ' H520', v.qn) + tag(530, L.n[1], 'qn', v.qn);
    if (fb) o += back(496, L.n[1], 184, 36, L.d[1], 96);
    return svg(620, fb ? 196 : 178, o, 'D 锁存器的电路图');
  }
  function drawFF() {
    var v = S.st, inp = S.inp, d = fb ? v.qn : inp.d, y = 40, A = latch(86, y, 'm_', 'd', 'clkn', 'm', 'mn'), B = latch(436, y + 8.1 + 18.4 - 10.3, 's_', 'm', 'clk', 'q', 'qn'), o = '';
    function room(x, name, open) {
      return '<rect x="' + x + '" y="24" width="322" height="164" rx="12" fill="' + (open ? 'var(--data-bg)' : 'var(--paper2)') + '" stroke="' + (open ? 'var(--data)' : 'var(--line)') + '" stroke-width="1.4"/>' +
        text(x + 4, 12, name + '：' + (open ? '开着，跟着输入走' : '关着，记住'), { a: 'start', s: 13, w: 700, c: open ? 'var(--data)' : 'var(--ink2)' });
    }
    o += room(80, '主锁存器', v.clkn === 1) + room(430, '从锁存器', inp.clk === 1);
    o += wire('M58,' + A.d[1] + ' H' + A.d[0], d) + (fb ? '' : tag(52, A.d[1], 'd', d, 'end'));
    var yc = 216, nc = gate('not', 104, yc - 14.7, 'clkn', .86);
    o += wire('M58,' + yc + ' H' + nc.i[0] + ' M76,' + yc + ' V240 H' + B.en[0] + ' V' + B.en[1], inp.clk) + dot(76, yc, inp.clk) + tag(52, yc, 'clk', inp.clk, 'end');
    o += dot(A.en[0], A.en[1], v.clkn) + dot(B.en[0], B.en[1], inp.clk) + wire('M' + nc.o + ' H' + A.en[0] + ' V' + A.en[1], v.clkn) + nc.s + text(nc.o[0] + 34, yc, 'clkn', { m: 1, s: 11.5, c: 'var(--ink3)', a: 'start' });
    o += wire('M' + A.p + ' H' + B.d[0], v.m) + text(418, A.p[1] - 13, 'm', { m: 1, s: 14, w: 700, c: col(v.m) });
    o += A.s + B.s + wire('M' + B.p + ' H770', v.q) + tag(778, B.p[1], 'q', v.q) + wire('M' + B.n + ' H770', v.qn) + tag(778, B.n[1], 'qn', v.qn);
    if (fb) o += back(760, B.n[1], 258, -6, A.d[1], 58);
    return svg(840, fb ? 270 : 252, o, '主从 D 触发器的电路图', fb ? -14 : 0);
  }

  /* ── 波形：最近 48 ns ── */
  var ROWS = { sr: ['s', 'r', 'q', 'qn'], dlatch: ['en', 'd', 'q'], dff: ['clk', 'd', 'm', 'q'] };
  function drawWave() {
    var rows = ROWS[which], N = 48, px = 16, x0 = 46, rh = 27, t0 = Math.max(0, S.t - N + 2), o = '', H = rows.length * rh + 24, i, X = function (t) { return x0 + (t - t0) * px; };
    for (i = Math.ceil(t0 / 4) * 4; i <= t0 + N; i += 4) o += '<path d="M' + X(i) + ',18 V' + (H - 4) + '" stroke="var(--fig-grid)"/>' + text(X(i), 9, i, { m: 1, s: 10.5, w: 500, c: 'var(--ink3)' });
    rows.forEach(function (k, r) {
      var y = 22 + r * rh, a = S.hist[k], t = t0, hi = y + 3, lo = y + rh - 7, prev = null;
      o += text(x0 - 9, (hi + lo) / 2, k, { a: 'end', m: 1, s: 12.5, w: 700 });
      while (t <= S.t) {
        var v = a[t], e = t; while (e <= S.t && a[e] === v) e++;
        var xa = X(t), xb = X(Math.min(e, S.t + (S.t === t0 ? 1 : 0) || e)), lv = v === 1 ? hi : lo;
        if (xb < xa + 2) xb = xa + 2;
        if (v === 'x') o += '<rect x="' + xa + '" y="' + hi + '" width="' + (xb - xa) + '" height="' + (lo - hi) + '" fill="var(--hot-bg)" stroke="var(--hot)" stroke-dasharray="4 3"/>';
        else {
          if (v === 1) o += '<rect x="' + xa + '" y="' + hi + '" width="' + (xb - xa) + '" height="' + (lo - hi) + '" fill="var(--data-bg)"/>';
          o += '<path d="M' + xa + ',' + (prev === null || prev === 'x' ? lv : prev === 1 ? hi : lo) + ' V' + lv + ' H' + xb + '" fill="none" stroke="' + (v === 1 ? 'var(--data)' : 'var(--io)') + '" stroke-width="2.2"/>';
        }
        prev = v; t = e;
      }
    });
    o += '<path d="M' + X(S.t) + ',16 V' + (H - 2) + '" stroke="var(--wave-mark)" stroke-width="1.6" stroke-dasharray="4 3"/>' + text(X(S.t) + 5, H - 9, '现在', { a: 'start', s: 11, c: 'var(--wave-mark)' });
    return svg(x0 + N * px + 26, H, o, '最近的波形，横轴是纳秒');
  }

  /* ── 换电路、刷新 ── */
  function pick(c, back) {
    stop(); which = c; fb = back && c !== 'sr'; saved = null; since = 0;
    var r = M.reset(c, fb);
    S = { t: 0, st: r.st, inp: r.inp, hist: {} };
    Object.keys(r.st).concat(Object.keys(r.inp)).concat(['d']).forEach(function (k) { if (k !== 'd' || c !== 'sr') S.hist[k] = [k in r.inp ? r.inp[k] : k === 'd' ? r.st.qn : r.st[k]]; });
    for (var i = 0; i < 8 && (i < 2 || M.pending(c, S.st, S.inp, fb).length); i++) tick();
    build(); paint();
  }
  function bit(k) {
    return h('div', { class: 'bitcell' }, [h('small', { text: k }), h('button', { type: 'button', class: 'bitbtn', 'data-in': k, 'aria-label': '输入 ' + k + '，点一下翻转', onclick: function () {
      var n = {}; n[k] = S.inp[k] ^ 1; change(n, k + ' 从 ' + S.inp[k] + ' 变成 ' + n[k]);
    } })]);
  }
  function act(label, list) { return h('button', { type: 'button', class: 'b', text: label, onclick: function () { go(list()); } }); }
  function build() {
    LAB.$$('button', seg).forEach(function (b) { var on = b.getAttribute('data-c') === which; b.className = on ? 'on' : ''; b.setAttribute('aria-pressed', on); });
    fbLab.style.display = which === 'sr' ? 'none' : ''; fbBox.checked = fb;
    ins.innerHTML = '';
    if (which === 'sr') {
      ['s', 'r'].forEach(function (k) { ins.appendChild(bit(k)); });
      ins.appendChild(act('两个一起按下', function () { return [{ set: { s: 1, r: 1 }, what: 's、r 一起变成 1' }]; }));
      ins.appendChild(act('两个一起松开', function () { return [{ set: { s: 0, r: 0 }, what: 's、r 一起变成 0' }]; }));
    } else {
      var ck = which === 'dff' ? 'clk' : 'en';
      ins.appendChild(bit(ck));
      if (!fb) ins.appendChild(bit('d'));
      ins.appendChild(act(ck + ' 来一个脉冲', function () {
        var a = {}, b = {}; a[ck] = 1; b[ck] = 0;
        return [{ set: b, what: ck + ' 先回到 0' }, { settle: 1 }, { wait: 1 }, { set: a, what: ck + ' 来了一个 12 ns 宽的脉冲' }, { wait: 12 }, { set: b }];
      }));
      if (which === 'dff' && !fb) ins.appendChild(act('d 变得太晚：沿之前 1 ns 才从 1 变 0', function () {
        return [{ set: { d: 1, clk: 0 }, what: '先把 1 存进去' }, { wait: 7 }, { set: { clk: 1 }, what: '先把 1 存进去' }, { wait: 6 }, { set: { clk: 0 }, what: 'clk 回到 0' }, { wait: 7 },
          { set: { d: 0 }, what: 'd 在沿之前 1 ns 从 1 变成 0' }, { wait: 1 }, { set: { clk: 1 }, what: 'd 在沿之前 1 ns 从 1 变成 0，紧接着就是上升沿' }];
      }));
    }
  }
  function paint() {
    hot = {}; M.pending(which, S.st, S.inp, fb).forEach(function (k) { hot[k] = 1; });
    LAB.$$('[data-in]', ins).forEach(function (b) { var v = S.inp[b.getAttribute('data-in')]; b.textContent = v; b.classList.toggle('on', !!v); });
    LAB.$$('button', pace).forEach(function (b) { var on = !!b.getAttribute('data-p') === auto; b.className = on ? 'on' : ''; b.setAttribute('aria-pressed', on); });
    pic.innerHTML = which === 'sr' ? drawSR() : which === 'dlatch' ? drawLatch() : drawFF();
    wav.innerHTML = drawWave();
    note = say(); msg.textContent = note;
  }
  pick(which, false);
};

window.LAB_WIDGETS.latchlab.model = (function () {
  function not(a) { return a === 'x' ? 'x' : 1 - a; }
  function nand(a, b) { return a === 0 || b === 0 ? 1 : a === 1 && b === 1 ? 0 : 'x'; }
  function nor(a, b) { return a === 1 || b === 1 ? 0 : a === 0 && b === 0 ? 1 : 'x'; }
  /* 每一行：输出的名字、门、输入 */
  var C = {
    sr: { ins: ['s', 'r'], gates: [['q', nor, 'r', 'qn'], ['qn', nor, 's', 'q']] },
    dlatch: { ins: ['en', 'd'], gates: [['dn', not, 'd'], ['sn', nand, 'd', 'en'], ['rn', nand, 'dn', 'en'], ['q', nand, 'sn', 'qn'], ['qn', nand, 'rn', 'q']] },
    dff: { ins: ['clk', 'd'], gates: [['clkn', not, 'clk'],
      ['m_dn', not, 'd'], ['m_sn', nand, 'd', 'clkn'], ['m_rn', nand, 'm_dn', 'clkn'], ['m', nand, 'm_sn', 'mn'], ['mn', nand, 'm_rn', 'm'],
      ['s_dn', not, 'm'], ['s_sn', nand, 'm', 'clk'], ['s_rn', nand, 's_dn', 'clk'], ['q', nand, 's_sn', 'qn'], ['qn', nand, 's_rn', 'q']] }
  };
  /* 走 1 ns：所有的门同时按此刻的值算出下一刻的输出。fb 为真时 d 不是输入，接在 qn 上 */
  function step(name, st, inp, fb) {
    var next = {};
    function v(k) { return k === 'd' && fb ? st.qn : k in inp ? inp[k] : st[k]; }
    C[name].gates.forEach(function (g) { next[g[0]] = g[1](v(g[2]), g[3] === undefined ? undefined : v(g[3])); });
    return next;
  }
  function pending(name, st, inp, fb) {
    var n = step(name, st, inp, fb);
    return C[name].gates.map(function (g) { return g[0]; }).filter(function (k) { return n[k] !== st[k]; });
  }
  function reset(name, fb) {                        // 刚上电：输入都是 0，线都是 x。接回去的电路要有个起点，从 q = 0 开始
    var st = {}, inp = {}, i;
    C[name].gates.forEach(function (g) { st[g[0]] = 'x'; });
    C[name].ins.forEach(function (k) { if (!(fb && k === 'd')) inp[k] = 0; });
    if (fb) for (i = 0; i < 12; i++) { st.q = 0; st.qn = 1; st = step(name, st, inp, fb); }
    return { st: st, inp: inp };
  }
  return {
    circuits: C, step: step, pending: pending, reset: reset,
    hello: function (name, fb) {
      if (fb) return 'qn 接到了 d 上：“下一个值”永远是现在的反。从 q = 0 开始，给 ' + (name === 'dff' ? 'clk' : 'en') + ' 一个脉冲，数一数 q 翻几次。';
      return name === 'sr' ? '刚上电：q 和 qn 都是 x，电路还不知道该记住什么。点一下 s 或 r。'
        : name === 'dlatch' ? '刚上电：q 是 x。把 en 点成 1，门就开了，q 跟着 d 走。'
          : '刚上电：q 是 x。先设好 d，再把 clk 从 0 点成 1：q 只在这一下换值。';
    },
    why: function (name, inp, fb, st, wild) {
      if (name === 'sr') {
        if (wild) return '两个门同时看到对方是 0，一起变 1；又同时看到对方是 1，一起变 0。真实的门总有一个快一点，最后会倒向某一边，倒向哪边说不准。';
        if (inp.s && inp.r) return '两个都按着，q 和 qn 都被压成 0，不再是一对相反的值。这种用法要避开。';
        return inp.s || inp.r ? '' : 's 和 r 都是 0：两个门互相维持，这就是“记住”。';
      }
      if (name === 'dlatch') {
        if (fb) return inp.en ? (wild ? 'en 一直开着，新的 q 绕回来又把自己翻过去。en 开得越久，翻得越多。' : '') : '门关上了，停在最后那个值上。';
        return inp.en ? '门开着：d 一变，q 就跟着变。' : '门关着：d 怎么变都进不来，q 保持关门那一刻的值。';
      }
      if (wild) return '主锁存器正翻到一半，门就关上了，环里留下一个半截的状态，来回振荡。真实的触发器过一段说不准的时间会停到某一边，这叫亚稳态。';
      if (fb) return inp.clk ? '新的 q 绕回到 d，可是主锁存器已经关门，要等下一个上升沿才进得来。每个脉冲只翻一次。' : '主锁存器开着，m 已经换成下一个值，等着上升沿。';
      return inp.clk ? 'clk 停在 1：主锁存器关着，d 的变化进不来。' : 'clk 停在 0：从锁存器关着，q 不动；主锁存器开着，m 正跟着 d 走。';
    }
  };
})();

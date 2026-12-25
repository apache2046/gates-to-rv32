/* 位宽显微镜：写一个式子，先猜它按几位算、y 得到多少，再一步一步看工具怎样算。
   .model 里是一个小小的表达式求值器，照 SystemVerilog 的位宽和符号规则做：先从下往上定出位宽和读法，
   再从上往下传给每个操作数，扩展之后才开始算。和 Icarus 用大量随机式子对照过。 */
window.LAB_WIDGETS.widthlab = function (el, args) {
  var h = LAB.h, M = window.LAB_WIDGETS.widthlab.model;
  var EX = [
    ['a + b', 4, '9 + 9，y 只有 4 位'], ['a + b', 5, '9 + 9，y 有 5 位'], ['(a + b) >> 1', 4, '求平均值，写法一'], ["({1'b0, a} + b) >> 1", 4, '求平均值，写法二'],
    ['{a + b}', 8, '套上花括号'], ['~a', 8, '取反，放进 8 位'], ['a << 1', 8, '左移，放进 8 位'], ['a + 1', 4, '1 没有写位宽'], ["a + 1'b1", 4, '1 写了位宽'],
    ['$signed(a)', 8, '当有符号数，放进 8 位'], ['$signed(a) + b', 8, '一个有符号，一个无符号'], ['$signed(a) + $signed(b)', 8, '两个都有符号'],
    ['$signed(a) < b', 4, '比较，混着来'], ['a > b && a != 0', 4, '比较的结果是 1 位'], ['{a, b}', 8, '拼接'], ["5'(a + b) >> 1", 4, '尺寸转换']
  ];
  var a = 9, b = 9, yw = 4, shown = false, pick = 2;

  el.appendChild(h('style', { text:
    '.wl-line{font:600 14.5px var(--mono);display:flex;flex-wrap:wrap;gap:8px 12px;align-items:center;margin:8px 0}' +
    '.wl-line input[type=text]{font-size:15px;padding:6px 11px}.wl .bitbtn{width:30px;height:32px;font-size:15px;border-radius:6px}' +
    '.wl-tab{width:100%;border-collapse:collapse;font-size:13.5px;margin:8px 0 2px}.wl-tab th{font:600 12.5px var(--font);color:var(--ink2);text-align:left;padding:4px 10px 5px 0;border-bottom:1px solid var(--line)}' +
    '.wl-tab td{padding:4px 10px 4px 0;border-bottom:1px solid var(--line2);vertical-align:baseline}.wl-tab .m{font-family:var(--mono);font-weight:650;white-space:nowrap}' +
    '.wl-tab .ext{color:var(--seq)}.wl-tab .cut{color:var(--hot);text-decoration:line-through}.wl-tab .bad{color:var(--hot);font-weight:650}.wl-tab .fin td{border-bottom:0;padding-top:8px;font-weight:650}' +
    '.wl-ok{color:var(--mem);font-weight:650}.wl-no{color:var(--hot);font-weight:650}' }));
  var box = h('div', { class: 'wl' });
  var sel = h('select', { 'aria-label': '选一个例子', onchange: function () { pick = +sel.value; load(); } });
  EX.forEach(function (e, i) { sel.appendChild(h('option', { value: i, text: e[0] + '　（' + e[2] + '）' })); });
  sel.appendChild(h('option', { value: -1, text: '自己写一个' }));
  function num(name, get, set) {
    var bits = h('span', { class: 'bitrow', style: 'gap:3px' }), val = h('span', { style: 'color:var(--ink3);font-size:13px;min-width:13em' }), bs = [];
    [3, 2, 1, 0].forEach(function (k) {
      var bt = h('button', { type: 'button', class: 'bitbtn', 'aria-label': name + ' 的第 ' + k + ' 位', onclick: function () { set(get() ^ 1 << k); hide(); } });
      bs.push([k, bt]); bits.appendChild(bt);
    });
    return { el: [h('span', { text: name + ' =' }), bits, val], paint: function () {
      var v = get();
      bs.forEach(function (p) { var on = v >> p[0] & 1; p[1].textContent = on; p[1].classList.toggle('on', !!on); });
      val.textContent = v > 7 ? v + '，有符号读是 ' + String(v - 16).replace('-', '−') : String(v);
    } };
  }
  var na = num('a', function () { return a; }, function (v) { a = v; }), nb = num('b', function () { return b; }, function (v) { b = v; });
  var wseg = h('span', { class: 'seg', role: 'group', 'aria-label': 'y 的位宽' });
  [4, 5, 8].forEach(function (w) { wseg.appendChild(h('button', { type: 'button', 'data-w': w, text: w + ' 位', style: 'font-family:var(--font)', onclick: function () { yw = w; hide(); } })); });
  var expr = h('input', { type: 'text', size: 30, spellcheck: 'false', autocapitalize: 'off', 'aria-label': '式子', oninput: function () { sel.value = -1; pick = -1; hide(); } });
  var gw = h('input', { type: 'text', size: 4, inputmode: 'numeric', 'aria-label': '猜：按几位算' }), gy = h('input', { type: 'text', size: 9, 'aria-label': '猜：y 是多少' });
  [expr, gw, gy].forEach(function (i) { i.addEventListener('keydown', function (e) { if (e.key === 'Enter') show(true); }); });
  var out = h('div', { 'aria-live': 'polite' });
  box.appendChild(h('div', { class: 'wrow' }, [h('label', null, ['例子', sel])]));
  box.appendChild(h('div', { class: 'wl-line' }, na.el.concat(nb.el)));
  box.appendChild(h('div', { class: 'wl-line' }, [h('span', { text: 'y 有' }), wseg, h('span', { text: 'assign y =' }), expr, h('span', { text: ';' })]));
  box.appendChild(h('div', { class: 'wrow' }, [h('label', null, ['我猜：按', gw, '位算，']), h('label', null, ['y =', gy]), h('button', { type: 'button', class: 'b primary', text: '核对', onclick: function () { show(true); } }),
    h('button', { type: 'button', class: 'b', text: '直接看', onclick: function () { show(false); } })]));
  box.appendChild(out);
  el.appendChild(box);

  function load() { if (pick >= 0) { expr.value = EX[pick][0]; yw = EX[pick][1]; } gw.value = gy.value = ''; hide(); }
  function hide() {
    shown = false; na.paint(); nb.paint();
    LAB.$$('button', wseg).forEach(function (b2) { var on = +b2.getAttribute('data-w') === yw; b2.className = on ? 'on' : ''; b2.setAttribute('aria-pressed', on); });
    var r = M.run(expr.value, { a: a, b: b }, yw);
    out.innerHTML = '';
    out.appendChild(h('div', { class: 'hint', text: r.error ? r.error : 'a、b 都是 4 位的无符号数。先想好两个数再揭晓：整个式子按几位算，y 最后是多少。' }));
  }
  function bitsOf(v, w) { return M.bin(v, w); }
  function show(check) {
    var r = M.run(expr.value, { a: a, b: b }, yw);
    out.innerHTML = '';
    if (r.error) { out.appendChild(h('div', { class: 'wnote wl-no', text: r.error })); return; }
    shown = true;
    if (check) {
      var okW = +gw.value === r.width, g = M.readNumber(gy.value), okY = g !== null && (g === r.y || g === M.signed(r.y, yw)), empty = !gw.value && !gy.value;
      out.appendChild(h('div', { class: 'wnote' }, empty ? ['还没有写猜的数。先写，再核对；不想猜就点“直接看”。'] : [
        h('span', { class: okW ? 'wl-ok' : 'wl-no', text: okW ? '位宽猜对了。' : '位宽没猜对：按 ' + r.width + ' 位算。' }),
        h('span', { class: okY ? 'wl-ok' : 'wl-no', text: okY ? 'y 猜对了。' : 'y 没猜对：是 ' + r.y + '（' + bitsOf(r.y, yw) + '）。' })]));
      if (empty) return;
    }
    var head = h('tr', null, ['从里往外算', '自己几位', '按几位算', '读法', '值', ''].map(function (t) { return h('th', { text: t }); })), tb = h('tbody');
    r.steps.forEach(function (s) {
      var v = bitsOf(s.v, s.w), cell = h('td', { class: 'm' });
      if (s.w > s.own) { cell.appendChild(h('span', { class: 'ext', text: v.slice(0, s.w - s.own) })); cell.appendChild(document.createTextNode(v.slice(s.w - s.own))); }
      else cell.textContent = v;
      if (s.w > 12) cell.textContent = '…' + v.slice(-8);
      cell.appendChild(document.createTextNode('　' + M.show(s.v, s.w, s.s)));
      tb.appendChild(h('tr', null, [h('td', { class: 'm', text: s.text }), h('td', { text: s.own + ' 位' }), h('td', { text: s.w + ' 位' }), h('td', { text: s.s ? '有符号' : '无符号' }), cell,
        h('td', { class: s.bad ? 'bad' : '', text: s.note || '' })]));
    });
    var fv = bitsOf(r.full, r.width), fc = h('td', { class: 'm' });
    if (r.width > yw) { fc.appendChild(h('span', { class: 'cut', text: (r.width > 12 ? '…' : '') + fv.slice(r.width > 12 ? -8 : 0, -yw) })); fc.appendChild(document.createTextNode(fv.slice(-yw))); }
    else fc.textContent = bitsOf(r.y, yw);
    var sy = M.signed(r.y, yw);
    tb.appendChild(h('tr', { class: 'fin' }, [h('td', { class: 'm', text: 'y' }), h('td', { text: yw + ' 位' }), h('td'), h('td'), fc,
      h('td', { class: r.cut ? 'bad' : '', text: 'y = ' + r.y + (sy < 0 ? '（有符号读是 ' + String(sy).replace('-', '−') + '）' : '') + (r.cut ? '，装不下的高位截掉了' : '') })]));
    out.appendChild(h('table', { class: 'wl-tab' }, [h('thead', null, [head]), tb]));
    out.appendChild(h('div', { class: 'hint', text: r.why + (r.steps.some(function (s) { return s.w > s.own && s.w <= 12; }) ? '橙色的位是扩展时补上的。' : '') }));
  }
  sel.value = pick; load();
};

window.LAB_WIDGETS.widthlab.model = (function () {
  var B = BigInt, ONE = B(1), ZERO = B(0);
  function mask(w) { return (ONE << B(w)) - ONE; }
  function wrap(v, w) { return v & mask(w); }                       // BigInt 的 & 对负数也按补码来
  function sgn(v, w) { return v >> B(w - 1) & ONE ? v - (ONE << B(w)) : v; }
  function ext(v, from, to, s) { return to <= from ? wrap(v, to) : wrap(s ? sgn(v, from) : v, to); }

  /* ── 读式子 ── */
  function lex(src) {
    var re = /\s*(?:(\d*)\s*'(s?)([bdhBDH])\s*([0-9a-fA-F_]+)|'([01])(?![0-9a-zA-Z_])|(\d+)\s*'\s*\(|(\d[\d_]*)|(\$signed|\$unsigned)|([A-Za-z_]\w*)|(>>>|<<<|===|!==|<<|>>|<=|>=|==|!=|&&|\|\||~&|~\||~\^|\^~|[-+*\/%&|^~!<>?:(){},\[\]]))/y, out = [], m, at = 0;
    while (at < src.length) {
      if (/^\s*$/.test(src.slice(at))) break;
      re.lastIndex = at; m = re.exec(src);
      if (!m) return { error: '看不懂“' + src.slice(at).trim().slice(0, 6) + '”这里' };
      var t = { at: at + m[0].length - m[0].replace(/^\s+/, '').length, end: re.lastIndex };
      if (m[3] !== undefined) {
        var base = { b: 2, d: 10, h: 16 }[m[3].toLowerCase()], ds = m[4].replace(/_/g, ''), pre = { 2: '0b', 10: '', 16: '0x' }[base];
        if (base === 2 && /[^01]/.test(ds) || base === 10 && /\D/.test(ds)) return { error: '“' + m[0].trim() + '”里有这个进制没有的数字' };
        var w = m[1] ? +m[1] : 32;
        if (w < 1 || w > 64) return { error: '常数的位宽写 1 – 64' };
        t.t = 'num'; t.w = w; t.s = !!m[2]; t.v = wrap(B(pre + ds), w);
      } else if (m[5] !== undefined) { t.t = 'fill'; t.v = B(m[5]); }
      else if (m[6] !== undefined) { t.t = 'cast'; t.n = +m[6]; if (t.n < 1 || t.n > 64) return { error: '尺寸转换的位宽写 1 – 64' }; }
      else if (m[7] !== undefined) { t.t = 'num'; t.w = 32; t.s = true; t.v = wrap(B(m[7].replace(/_/g, '')), 32); t.plain = 1; }
      else if (m[8]) { t.t = 'sys'; t.op = m[8]; }
      else if (m[9]) { t.t = 'id'; t.name = m[9]; }
      else { t.t = m[10] === '^~' ? '~^' : m[10]; }
      out.push(t); at = re.lastIndex;
    }
    return { toks: out };
  }
  var PREC = [['||'], ['&&'], ['|'], ['^', '~^'], ['&'], ['==', '!=', '===', '!=='], ['<', '<=', '>', '>='], ['<<', '>>', '<<<', '>>>'], ['+', '-'], ['*', '/', '%']];
  var UNARY = ['~', '-', '+', '!', '&', '|', '^', '~&', '~|', '~^'];
  function parse(src, decl) {
    var L = lex(src), T, i = 0;
    if (L.error) return L;
    T = L.toks;
    if (!T.length) return { error: '写一个用到 a、b 的式子，例如 (a + b) >> 1' };
    function fail(msg) { throw { msg: msg }; }
    function peek(t) { return i < T.length && T[i].t === t; }
    function need(t, what) { if (!peek(t)) fail(i < T.length ? '“' + src.slice(T[i].at, T[i].end) + '”之前少了' + what : '写到一半就没有了，少了' + what); return T[i++]; }
    function node(o, from) { o.text = src.slice(from, T[i - 1].end).trim(); return o; }
    function cond() {
      var from = i < T.length ? T[i].at : 0, c = bin(0);
      if (!peek('?')) return c;
      i++; var t = cond(); need(':', '冒号'); var f = cond();
      return node({ k: 'cond', c: c, t: t, f: f }, from);
    }
    function bin(p) {
      if (p === PREC.length) return un();
      var from = i < T.length ? T[i].at : 0, l = bin(p + 1);
      while (i < T.length && PREC[p].indexOf(T[i].t) >= 0) { var op = T[i++].t, r = bin(p + 1); l = node({ k: 'bin', op: op === '===' ? '==' : op === '!==' ? '!=' : op === '<<<' ? '<<' : op, l: l, r: r }, from); }
      return l;
    }
    function un() {
      if (i >= T.length) fail('写到一半就没有了');
      var from = T[i].at, t = T[i].t;
      if (UNARY.indexOf(t) < 0) return prim();
      i++;
      if (i < T.length && UNARY.indexOf(T[i].t) >= 0) fail(t + ' 后面不能直接跟 ' + T[i].t + '，中间加括号：' + t + '(' + T[i].t + '…)');
      if (i >= T.length) fail('写到一半就没有了');
      return node({ k: t === '!' ? 'lnot' : t === '~' || t === '-' || t === '+' ? 'un' : 'red', op: t, x: prim() }, from);
    }
    function constant() { var t = need('num', '一个数'); return Number(t.v); }
    function prim() {
      var t = T[i], from = t.at, x;
      if (t.t === 'num') { i++; return node({ k: 'num', w: t.w, s: t.s, v: t.v, plain: t.plain }, from); }
      if (t.t === 'fill') { i++; return node({ k: 'fill', v: t.v }, from); }
      if (t.t === 'id') {
        i++;
        if (!(t.name in decl)) fail('没有叫 ' + t.name + ' 的信号，这里有 ' + Object.keys(decl).join('、'));
        if (peek('[')) {
          i++; var hi = constant(), lo = hi;
          if (peek(':')) { i++; lo = constant(); }
          need(']', '右方括号');
          if (hi < lo || hi >= decl[t.name].w) fail(t.name + ' 的下标写 ' + (decl[t.name].w - 1) + ' 到 0，大的在前');
          return node({ k: 'sel', name: t.name, hi: hi, lo: lo }, from);
        }
        return node({ k: 'id', name: t.name }, from);
      }
      if (t.t === '(') { i++; x = cond(); need(')', '右括号'); x = Object.assign({}, x); x.text = src.slice(from, T[i - 1].end).trim(); return x; }
      if (t.t === 'sys') { i++; need('(', '左括号'); x = cond(); need(')', '右括号'); return node({ k: 'sign', s: t.op === '$signed', x: x }, from); }
      if (t.t === 'cast') { i++; x = cond(); need(')', '右括号'); return node({ k: 'cast', n: t.n, x: x }, from); }
      if (t.t === '{') {
        i++; x = cond();
        if (peek('{')) {
          if (x.k !== 'num') fail('重复几遍要写成一个常数，例如 {4{a[3]}}');
          i++; var y = cond(); need('}', '右花括号'); need('}', '右花括号');
          var n = Number(x.v); if (n < 1 || n > 16) fail('重复 1 – 16 遍');
          return node({ k: 'rep', n: n, x: y }, from);
        }
        var parts = [x];
        while (peek(',')) { i++; parts.push(cond()); }
        need('}', '右花括号');
        parts.forEach(function (p) { if (p.k === 'num' && p.plain) fail('花括号里的常数一定要写位宽，例如 1\'b0'); });
        return node({ k: 'cat', parts: parts }, from);
      }
      fail('“' + src.slice(t.at, t.end) + '”放在这里不对');
    }
    try { var e = cond(); if (i < T.length) fail('“' + src.slice(T[i].at, T[i].end) + '”之前少了一个运算符'); return { ast: e }; } catch (x) { if (x.msg) return { error: x.msg }; throw x; }
  }

  /* ── 自己有几位、怎么读（从下往上）── */
  var CMP = { '<': 1, '<=': 1, '>': 1, '>=': 1, '==': 1, '!=': 1 }, SH = { '<<': 1, '>>': 1, '>>>': 1 };
  function size(n, D) {
    switch (n.k) {
      case 'id': return D[n.name].w;
      case 'num': return n.w;
      case 'sel': return n.hi - n.lo + 1;
      case 'un': case 'sign': return size(n.x, D);
      case 'cond': return Math.max(size(n.t, D), size(n.f, D));
      case 'cat': return n.parts.reduce(function (s, p) { return s + size(p, D); }, 0);
      case 'rep': return n.n * size(n.x, D);
      case 'cast': return n.n;
      case 'bin': return CMP[n.op] || n.op === '&&' || n.op === '||' ? 1 : SH[n.op] ? size(n.l, D) : Math.max(size(n.l, D), size(n.r, D));
      default: return 1;                                            // fill、red、lnot
    }
  }
  function isSigned(n, D) {
    switch (n.k) {
      case 'id': return !!D[n.name].s;
      case 'num': return n.s;
      case 'un': case 'cast': return isSigned(n.x, D);
      case 'cond': return isSigned(n.t, D) && isSigned(n.f, D);
      case 'sign': return n.s;
      case 'bin': return CMP[n.op] || n.op === '&&' || n.op === '||' ? false : SH[n.op] ? isSigned(n.l, D) : isSigned(n.l, D) && isSigned(n.r, D);
      default: return false;                                        // 切片、拼接、复制、缩减、逻辑非、'0 '1
    }
  }

  /* ── 按 W 位、读法 S 算（从上往下传，扩展在最底层做）── */
  function evaluate(n, W, S, D, V, log) {
    var own = size(n, D), v, a, b, note = '', bad = false, x;
    function self(m) { return evaluate(m, size(m, D), isSigned(m, D), D, V, log); }
    /* 有符号的操作数被迫按无符号读：原来是负数才真的读错了，这时说明白错成了几 */
    function misread(m) {
      if (!isSigned(m, D)) return '';
      var w = size(m, D), r = evaluate(m, w, true, D, V, []);
      return r !== null && sgn(r, w) < ZERO ? show0(sgn(r, w)) + ' 被当成了 ' + show0(r) : '';
    }
    function put(val, o) { log.push({ text: n.text, own: o || own, w: W, s: S, v: val, note: note, bad: bad }); return val; }
    switch (n.k) {
      case 'id': return put(ext(V[n.name], own, W, S));
      case 'sel': return put(ext(V[n.name] >> B(n.lo) & mask(own), own, W, S));
      case 'num': if (n.plain && W >= 32) note = '没有写位宽，就是 32 位'; return put(ext(n.v, own, W, S));
      case 'fill': note = '填满整个位宽'; return put(n.v ? mask(W) : ZERO, W);
      case 'sign': x = self(n.x); if (x === null) return put(null); return put(ext(x, own, W, S));
      case 'cast':
        var iw = Math.max(n.n, size(n.x, D)), is = isSigned(n.x, D);
        x = evaluate(n.x, iw, is, D, V, log); if (x === null) return put(null);
        v = wrap(x, n.n); if (v !== x && ext(v, n.n, iw, is) !== x) { note = '截掉了高位'; bad = true; }
        return put(ext(v, own, W, S));
      case 'cat':
        v = ZERO;
        for (var i = 0; i < n.parts.length; i++) { x = self(n.parts[i]); if (x === null) return put(null); v = v << B(size(n.parts[i], D)) | x; }
        note = '花括号里各算各的，外面的位宽传不进来'; return put(ext(v, own, W, S));
      case 'rep': x = self(n.x); if (x === null) return put(null); v = ZERO; for (i = 0; i < n.n; i++) v = v << B(size(n.x, D)) | x; return put(ext(v, own, W, S));
      case 'red':
        x = self(n.x); if (x === null) return put(null);
        var w = size(n.x, D), ones = 0, k; for (k = 0; k < w; k++) if (x >> B(k) & ONE) ones++;
        v = { '&': ones === w, '|': ones > 0, '^': ones % 2 === 1, '~&': ones !== w, '~|': ones === 0, '~^': ones % 2 === 0 }[n.op];
        return put(v ? ONE : ZERO);
      case 'lnot': x = self(n.x); return put(x === null ? null : x === ZERO ? ONE : ZERO);
      case 'un':
        x = evaluate(n.x, W, S, D, V, log); if (x === null) return put(null);
        if (n.op === '~' && W > size(n.x, D)) note = '先扩展，再取反，所以补上的位也翻了';
        return put(wrap(n.op === '~' ? ~x : n.op === '-' ? -x : x, W));
      case 'cond':
        x = self(n.c); a = evaluate(n.t, W, S, D, V, log); b = evaluate(n.f, W, S, D, V, log);
        if (x === null) return put(a !== null && a === b ? a : null);
        return put(x !== ZERO ? a : b);
    }
    /* 剩下的都是两个操作数的 */
    if (n.op === '&&' || n.op === '||') {
      a = self(n.l); b = self(n.r);
      if (n.op === '&&') v = a === ZERO || b === ZERO ? ZERO : a === null || b === null ? null : ONE;
      else v = a !== null && a !== ZERO || b !== null && b !== ZERO ? ONE : a === null || b === null ? null : ZERO;
      return put(v);
    }
    if (CMP[n.op]) {
      var cw = Math.max(size(n.l, D), size(n.r, D)), cs = isSigned(n.l, D) && isSigned(n.r, D);
      a = evaluate(n.l, cw, cs, D, V, log); b = evaluate(n.r, cw, cs, D, V, log);
      if (a === null || b === null) return put(null);
      if (cs) { a = sgn(a, cw); b = sgn(b, cw); }
      v = { '<': a < b, '<=': a <= b, '>': a > b, '>=': a >= b, '==': a === b, '!=': a !== b }[n.op];
      note = '两边按' + (cs ? '有' : '无') + '符号数比';
      if (!cs && (isSigned(n.l, D) || isSigned(n.r, D))) {
        var mc = misread(n.l) || misread(n.r);
        note = '有一边是无符号数，两边都按无符号数比' + (mc ? '：' + mc : ''); bad = !!mc;
      }
      return put(v ? ONE : ZERO);
    }
    if (SH[n.op]) {
      a = evaluate(n.l, W, S, D, V, log); b = self(n.r);
      if (a === null || b === null) return put(null);
      if (b > B(4096)) b = B(4096);
      if (n.op === '<<') { v = wrap(a << b, W); if (v >> b !== a) { note = '最高位被移出去丢了'; bad = true; } }
      else if (n.op === '>>>' && S) { v = wrap(sgn(a, W) >> b, W); note = '左边补符号位'; }
      else { v = a >> b; if (n.op === '>>>') note = '无符号数，左边补 0'; }
      return put(v);
    }
    a = evaluate(n.l, W, S, D, V, log); b = evaluate(n.r, W, S, D, V, log);
    if (a === null || b === null) return put(null);
    var x1 = S ? sgn(a, W) : a, x2 = S ? sgn(b, W) : b, full;
    switch (n.op) {
      case '&': v = a & b; break;
      case '|': v = a | b; break;
      case '^': v = a ^ b; break;
      case '~^': v = wrap(~(a ^ b), W); break;
      case '+': full = x1 + x2; break;
      case '-': full = x1 - x2; break;
      case '*': full = x1 * x2; break;
      case '/': if (x2 === ZERO) { note = '除数是 0，结果是 x'; bad = true; return put(null); } full = x1 / x2; break;
      case '%': if (x2 === ZERO) { note = '除数是 0，结果是 x'; bad = true; return put(null); } full = x1 % x2; break;
    }
    if (full !== undefined) {
      v = wrap(full, W);
      if ((S ? sgn(v, W) : v) !== full) { bad = true; note = S ? '溢出了，真正的结果是 ' + show0(full) : full < ZERO ? '不够减，绕回去了' : W + ' 位装不下 ' + show0(full) + '，进位丢了'; }
    }
    if (!S && isSigned(n.l, D) !== isSigned(n.r, D)) {
      var ma = misread(n.l) || misread(n.r);
      note = '有一边是无符号数，都按无符号算' + (ma ? '：' + ma : '') + (note ? '；' + note : ''); bad = bad || !!ma;
    }
    return put(v);
  }
  function show0(v) { return String(v).replace('-', '−'); }
  function bin(v, w) { return v === null ? 'x'.repeat(w) : B(v).toString(2).padStart(w, '0'); }

  return {
    parse: parse, size: size, isSigned: isSigned, bin: bin,
    signed: function (v, w) { return v === null ? null : Number(sgn(B(v), w)); },
    show: function (v, w, s) { return v === null ? 'x' : show0(s ? sgn(v, w) : v); },
    readNumber: function (t) {                                       // 猜的数：十进制（可以是负的），或者 0b…、4'b…
      t = t.trim().replace(/−/g, '-').replace(/_/g, '');
      var m = /^(?:\d*'?b|0b)([01]+)$/i.exec(t) || /^b([01]+)$/i.exec(t);
      return m ? parseInt(m[1], 2) : /^-?\d+$/.test(t) ? parseInt(t, 10) : null;
    },
    /* 整条 assign y = 式子：返回按几位算、每一步、y 的值 */
    run: function (src, vals, yw, decl) {
      var D = decl || { a: { w: 4, s: false }, b: { w: 4, s: false } }, p = parse(src, D), V = {}, log = [];
      if (p.error) return p;
      Object.keys(D).forEach(function (k) { V[k] = wrap(B(vals[k]), D[k].w); });
      var own = size(p.ast, D), W = Math.max(own, yw), S = isSigned(p.ast, D), full = evaluate(p.ast, W, S, D, V, log), y = full === null ? null : wrap(full, yw);
      return { own: own, width: W, s: S, full: full, y: y === null ? null : Number(y), steps: log, cut: full !== null && W > yw && ext(y, yw, W, S) !== full,
        why: '式子自己是 ' + own + ' 位，y 是 ' + yw + ' 位，取大的一个：按 ' + W + ' 位算。' };
    }
  };
})();

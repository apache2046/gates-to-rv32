/* fp32lab：拆开一个单精度浮点数，点任何一位都能翻转；同一个数存成 fp16、bf16 会变成什么。
   算术都放在 LAB.fp 里，和界面分开，方便用 node 单独核对。 */
(function () {
  var FMT = { fp32: [8, 23], fp16: [5, 10], bf16: [8, 7] };
  var fp = LAB.fp = {};
  function info(name) { var E = FMT[name][0]; return { E: E, M: FMT[name][1], bias: (1 << E - 1) - 1, top: (1 << E) - 1 }; }

  /* 一个 double 换成某种格式：向最近的数舍入，正好一半取偶数。返回 {s 符号, e 阶码, m 尾数} */
  fp.encode = function (x, name) {
    var f = info(name), s = x < 0 || Object.is(x, -0) ? 1 : 0, a = Math.abs(x);
    if (x !== x) return { s: 0, e: f.top, m: Math.pow(2, f.M - 1) };
    if (a === 0) return { s: s, e: 0, m: 0 };
    if (a === Infinity) return { s: s, e: f.top, m: 0 };
    var ex = Math.floor(Math.log2(a));
    while (Math.pow(2, ex) > a) ex--;
    while (Math.pow(2, ex + 1) <= a) ex++;
    ex = Math.max(ex, 1 - f.bias);                    /* 非规格化数和最小的规格化数用同一个指数 */
    var q = a / Math.pow(2, ex - f.M), n = Math.floor(q), r = q - n;      /* 除以 2 的幂没有误差 */
    if (r > 0.5 || r === 0.5 && n % 2) n++;
    if (n >= Math.pow(2, f.M + 1)) { n /= 2; ex++; }
    var e = n < Math.pow(2, f.M) ? 0 : ex + f.bias;
    return e >= f.top ? { s: s, e: f.top, m: 0 } : { s: s, e: e, m: n % Math.pow(2, f.M) };
  };
  fp.decode = function (p, name) {
    var f = info(name), v = p.m / Math.pow(2, f.M);
    if (p.e === f.top) v = p.m ? NaN : Infinity;
    else v = p.e ? (1 + v) * Math.pow(2, p.e - f.bias) : v * Math.pow(2, 1 - f.bias);
    return p.s ? -v : v;
  };
  fp.word = function (p, name) { var f = info(name); return ((p.s * Math.pow(2, f.E) + p.e) * Math.pow(2, f.M)) + p.m; };
  fp.fields = function (w, name) { var f = info(name), t = Math.pow(2, f.M); return { m: w % t, e: Math.floor(w / t) % (f.top + 1), s: Math.floor(w / t / (f.top + 1)) }; };
  fp.hex = function (p, name) { var f = info(name); return ('00000000' + fp.word(p, name).toString(16)).slice(-(1 + f.E + f.M) / 4); };
  fp.kind = function (p, name) { var f = info(name); return p.e === f.top ? (p.m ? 'nan' : 'inf') : p.e ? 'normal' : p.m ? 'sub' : 'zero'; };
  /* 相邻两个数隔多远 */
  fp.gap = function (p, name) { var f = info(name); return Math.pow(2, Math.max(p.e, 1) - f.bias - f.M); };
  /* 绝对值的精确十进制写法：整数 × 2 的 k 次方，k 为负时乘 5 的幂再点小数点 */
  fp.decimal = function (p, name) {
    var f = info(name), n = BigInt(p.m) + (p.e ? BigInt(1) << BigInt(f.M) : BigInt(0)), k = Math.max(p.e, 1) - f.bias - f.M;
    if (k >= 0) return (n << BigInt(k)).toString();
    var t = (n * BigInt(5) ** BigInt(-k)).toString();
    while (t.length <= -k) t = '0' + t;
    t = t.slice(0, k) + '.' + t.slice(k);
    return t.replace(/\.?0+$/, '');
  };

  window.LAB_WIDGETS.fp32lab = function (el) {
    var h = LAB.h, f = info('fp32'), st = { p: fp.encode(-6.5, 'fp32'), typed: -6.5 };
    var SETS = [['1', '1'], ['−6.5', '-6.5'], ['0.1', '0.1'], ['1/3', '1/3'], ['16777217', '16777217'], ['最大的数', 0x7F7FFFFF], ['最小的规格化数', 0x00800000], ['最小的正数', 1], ['无穷大', 0x7F800000], ['NaN', 0x7FC00000]];
    var ROLE = [['hot', '符号'], ['ctl', '阶码 8 位'], ['data', '尾数 23 位']];
    /* 只写几位有效数字；写不全就加省略号，免得看上去像精确值 */
    function brief(x, digits) { var y = +x.toPrecision(digits); return y + (y === x ? '' : '…'); }
    function minus(s) { return String(s).replace(/-/g, '−'); }
    /* 好读的近似值（HTML）：不大不小的直接写，其余写成 × 10 的几次方 */
    function show(x, digits) {
      if (x !== x) return 'NaN';
      if (Math.abs(x) === Infinity) return x > 0 ? '+∞' : '−∞';
      var a = Math.abs(x);
      if (a === 0 || a >= 1e-4 && a < 1e10) return minus(String(+x.toPrecision(digits)));
      var t = x.toExponential(digits - 1).split('e');
      return minus(String(+t[0])) + ' × 10<sup>' + minus(String(+t[1])) + '</sup>';
    }
    function parse(s) {
      s = s.trim().replace(/−/g, '-').toLowerCase();
      if (/^[-+]?inf(inity)?$/.test(s)) return s[0] === '-' ? -Infinity : Infinity;
      if (s === 'nan') return NaN;
      var m = s.match(/^([-+]?[\d.]+(?:e[-+]?\d+)?)(?:\/([\d.]+))?$/);
      if (!m || isNaN(+m[1]) || m[2] !== undefined && !(+m[2])) return null;
      return m[2] === undefined ? +m[1] : +m[1] / +m[2];
    }

    var box = h('input', { type: 'text', size: 18, value: '-6.5', 'aria-label': '输入一个十进制数', spellcheck: 'false' }), msg = h('span', { class: 'hint' });
    var sets = h('div', { class: 'wrow', style: 'gap:6px' }), bits = h('div', { style: 'display:flex;flex-wrap:wrap;gap:10px;margin:12px 0 4px' });
    var line = h('div', { style: 'font-size:17px;margin:10px 0 2px' }), out = h('div', { class: 'readouts' }), tab = h('div', { class: 'tbl' });
    box.addEventListener('input', function () {
      var v = parse(box.value);
      msg.textContent = v === null ? '还不是一个数' : '';
      if (v !== null) { st.typed = v; st.p = fp.encode(v, 'fp32'); draw(); }
    });
    SETS.forEach(function (x) {
      sets.appendChild(h('button', { type: 'button', class: 'b', text: x[0], onclick: function () {
        msg.textContent = '';
        if (typeof x[1] === 'string') { box.value = x[1]; st.typed = parse(x[1]); st.p = fp.encode(st.typed, 'fp32'); }
        else { st.p = fp.fields(x[1], 'fp32'); st.typed = null; box.value = ''; }
        draw();
      } }));
    });
    var btn = [];
    [[31, 31], [30, 23], [22, 0]].forEach(function (g, k) {
      var row = h('div', { style: 'display:flex;gap:2px' });
      for (var i = g[0]; i >= g[1]; i--) (function (b) {
        var e = h('button', { type: 'button', style: 'width:20px;height:32px;padding:0;border-radius:5px;border:1.4px solid var(--line);font:700 14px var(--mono);cursor:pointer', 'aria-label': '第 ' + b + ' 位', title: '第 ' + b + ' 位', onclick: function () {
          var w = fp.word(st.p, 'fp32'), v = Math.pow(2, b);
          st.p = fp.fields(Math.floor(w / v) % 2 ? w - v : w + v, 'fp32');
          st.typed = null; box.value = ''; msg.textContent = ''; draw();
        } });
        btn.push([b, ROLE[k][0], e]);
        row.appendChild(e);
      })(i);
      bits.appendChild(h('div', { style: 'display:grid;justify-items:center;gap:4px' }, [row, h('small', { style: 'font-size:12px;font-weight:650;color:var(--' + ROLE[k][0] + ')', text: ROLE[k][1] })]));
    });
    el.appendChild(h('div', { class: 'wrow' }, [h('label', {}, ['十进制', box]), msg]));
    el.appendChild(sets); el.appendChild(bits); el.appendChild(line); el.appendChild(out); el.appendChild(tab);

    function draw() {
      var p = st.p, w = fp.word(p, 'fp32'), kind = fp.kind(p, 'fp32'), v = fp.decode(p, 'fp32'), T = Math.pow(2, f.M);
      btn.forEach(function (x) {
        var on = Math.floor(w / Math.pow(2, x[0])) % 2, c = 'var(--' + x[1];
        x[2].textContent = on; x[2].setAttribute('aria-pressed', on ? 'true' : 'false');
        x[2].style.background = on ? c + '-bg)' : 'var(--paper2)'; x[2].style.borderColor = on ? c + ')' : 'var(--line)'; x[2].style.color = on ? c + ')' : 'var(--ink3)';
      });
      var sg = '(−1)<sup>' + p.s + '</sup>', man = brief(p.m / T, 8);
      line.innerHTML = kind === 'normal' ? sg + ' × <b style="color:var(--data)">' + brief(1 + p.m / T, 8) + '</b> × 2<sup>' + p.e + ' − 127</sup> = ' + show(v, 9)
        : kind === 'sub' ? sg + ' × <b style="color:var(--data)">' + man + '</b> × 2<sup>−126</sup> = ' + show(v, 9)
        : kind === 'zero' ? '阶码和尾数全是 0，就是 ' + (p.s ? '−0' : '0')
        : kind === 'inf' ? '阶码全是 1、尾数全是 0：' + (p.s ? '负' : '正') + '无穷大' : '阶码全是 1、尾数不是 0：NaN，不是一个数';
      var names = { normal: '规格化数', sub: '非规格化数', zero: '零', inf: '无穷大', nan: 'NaN（不是一个数）' };
      var dec = kind === 'inf' || kind === 'nan' ? '' : (p.s ? '−' : '') + fp.decimal(p, 'fp32'), frac = (dec.split('.')[1] || '').length;
      out.innerHTML = '';
      [['种类', names[kind]], ['十六进制', fp.hex(p, 'fp32')],
        ['阶码', kind === 'normal' ? p.e + ' − 127 = ' + minus(p.e - 127) : kind === 'sub' || kind === 'zero' ? '0，按 −126 算' : '255，留给特殊值'],
        ['尾数', kind === 'normal' ? '1 + ' + man : kind === 'sub' ? '0 + ' + man : p.m ? '不是 0' : '0'],
        ['到下一个数隔', kind === 'inf' || kind === 'nan' ? '—' : show(fp.gap(p, 'fp32'), 4)]].forEach(function (x) {
        var b = h('b', { style: 'font-size:15px' }); b.innerHTML = x[1];
        out.appendChild(h('div', { class: 'readout' }, [h('small', { text: x[0] }), b]));
      });
      if (dec) out.appendChild(h('div', { class: 'readout', style: 'grid-column:1/-1' }, [h('small', { text: '精确的十进制值' }),
        h('span', { style: 'font:600 14px var(--mono);overflow-wrap:anywhere', text: dec.length > 90 ? dec.slice(0, 84) + '…（小数点后一共 ' + frac + ' 位）' : dec })]));

      /* 三种格式各存一次。直接点位的时候没有“输入”，就拿 fp32 的值当输入 */
      var x0 = st.typed === null ? v : st.typed, rows = '';
      ['fp32', 'fp16', 'bf16'].forEach(function (n) {
        var q = fp.encode(x0, n), u = fp.decode(q, n), d;
        if (x0 !== x0 || Math.abs(x0) === Infinity) d = '—';
        else if (Math.abs(u) === Infinity) d = '超出范围';
        else if (u === x0) d = '一点不差';
        else if (u === 0) d = '太小，变成 0';
        else d = '相对误差 ' + show(Math.abs((u - x0) / x0), 2);
        rows += '<tr><td><code>' + n + '</code></td><td><code>' + fp.hex(q, n) + '</code></td><td>' + show(u, 9) + '</td><td>' + d + '</td></tr>';
      });
      tab.innerHTML = '<table><thead><tr><th>同一个数存成</th><th>十六进制</th><th>存下来的值</th><th>和原来的数比</th></tr></thead><tbody>' + rows + '</tbody></table>';
    }
    draw();
  };
})();

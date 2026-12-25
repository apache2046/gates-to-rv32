/* 公式旁边的小计算器：改一个输入，下面的结果马上重算。
   公式的数据在每张卡片的 data-fx 里：{in: [[变量名, 例子里的值], …], out: [[表达式, 格式, 单位, 小于 0 时说什么], …]}，
   由 src/gens/formulas.py 从 labs/formulas/formulas.py 生成。函数和格式要与那边一模一样（FUNCS、sig、show）。 */
(function () {
  'use strict';
  var FN = {
    log2: Math.log2, ln: Math.log, exp: Math.exp, sqrt: Math.sqrt, ceil: Math.ceil, floor: Math.floor, min: Math.min, max: Math.max,
    rnd: function (x) { return Math.floor(x + 0.5); },
    hamming: function (k) { var r = 0; while (Math.pow(2, r) < k + r + 1) r++; return r; },
    xor: function (a, b) { return Math.trunc(a) ^ Math.trunc(b); }
  };
  var TIMES = [['年', 31557600], ['天', 86400], ['小时', 3600], ['分钟', 60], ['秒', 1], ['ms', 1e-3], ['µs', 1e-6], ['ns', 1e-9], ['ps', 1e-12]];

  function trim(s) { return s.indexOf('.') < 0 ? s : s.replace(/0+$/, '').replace(/\.$/, ''); }
  /* n 位有效数字；太大或太小时写成 1.2 × 10^9 */
  function sig(v, n) {
    if (v === 0) return '0';
    if (!isFinite(v)) return v > 0 ? '∞' : '−∞';
    var a = Math.abs(v) * (1 + 1e-12), parts = a.toExponential(n - 1).split('e'), e = parseInt(parts[1], 10), s;
    s = e >= 7 || e < -3 ? trim(parts[0]) + ' × 10^' + String(e).replace('-', '−') : trim(a.toFixed(Math.max(0, n - 1 - e)));
    return (v < 0 ? '−' : '') + s;
  }
  function show(v, fmt, unit) {
    var s, k;
    if (fmt === 'time') {
      if (!isFinite(v)) return '∞';
      k = TIMES.filter(function (t) { return v >= t[1] * (1 - 1e-12); })[0] || TIMES[TIMES.length - 1];
      s = sig(v / k[1], 3); unit = k[0];
    } else if (fmt === 'pct') return sig(v * 100, 3) + '%';
    else if (fmt === 'int') s = Math.abs(v) < 1e15 ? String(Math.floor(v + 0.5)) : sig(v, 4);
    else if (fmt === 'bin') s = Math.trunc(v).toString(2);
    else s = sig(v, parseInt(fmt.slice(1), 10));
    return s + (unit ? ' ' + unit : '');
  }
  function evaluate(expr, values) {
    var names = Object.keys(FN).concat(Object.keys(values)), args = names.map(function (n) { return n in values ? values[n] : FN[n]; });
    return Function.apply(null, names.concat('return (' + expr + ');')).apply(null, args);      /* 表达式是构建时写进页面的，不来自输入框 */
  }

  function formcalc() {
    var h = LAB.h;
    /* 10^9 → 上标 */
    function put(el, text) {
      el.textContent = '';
      text.split(/10\^(−?\d+)/).forEach(function (s, i) { el.appendChild(i % 2 ? h('sup', { text: s }) : document.createTextNode(s + (i % 2 === 0 && /× $/.test(s) ? '10' : ''))); });
    }
    LAB.$$('.fx[data-fx]').forEach(function (card) {
      var fx = JSON.parse(card.getAttribute('data-fx')), inputs = LAB.$$('input', card), outs = LAB.$$('.out b', card);
      function calc() {
        var values = {}, ok = true, touched = false;
        inputs.forEach(function (inp, i) {
          var v = inp.value.trim() === '' ? NaN : Number(inp.value), good = isFinite(v);
          inp.classList.toggle('bad', !good); ok = ok && good; touched = touched || v !== fx.in[i][1];
          values[fx.in[i][0]] = v;
        });
        card.classList.toggle('touched', touched);
        fx.out.forEach(function (o, i) {
          var v = NaN;
          if (ok) try { v = evaluate(o[0], values); } catch (e) { v = NaN; }
          if (typeof v !== 'number' || isNaN(v)) { outs[i].textContent = '—'; outs[i].className = ''; return; }
          put(outs[i], show(v, o[1], o[2]) + (o[3] && v < 0 ? '（' + o[3] + '）' : ''));
          outs[i].className = o[3] && v < 0 ? 'neg' : '';
        });
      }
      inputs.forEach(function (inp) { inp.addEventListener('input', calc); });
      LAB.$('button', card).addEventListener('click', function () { inputs.forEach(function (inp, i) { inp.value = String(fx.in[i][1]); }); calc(); });
    });
  }
  formcalc.show = show; formcalc.evaluate = evaluate;            /* 给测试用 */
  LAB_WIDGETS.formcalc = formcalc;
})();

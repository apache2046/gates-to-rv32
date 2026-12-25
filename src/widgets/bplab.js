/* 给一串 T（跳）和 N（不跳），看四种预测器一步一步怎样猜。
   规则和 labs/bpred/predict.py 里的一样：两位计数器从 1 开始，2 和 3 猜跳；带历史的那种，每一种前文各有一个两位计数器，
   历史一开始当作全是 N，和硬件复位之后一样。 */
(function () {
  'use strict';
  var M = {
    /* kind：always / one / two / hist。返回每一步 {guess, ok, before, after, key}；before、after 是用到的那一格的状态 */
    run: function (kind, seq, bits) {
      var one = 0, two = 1, table = {}, past = rep('N', bits), out = [], i, t, g, s, a, key;
      for (i = 0; i < seq.length; i++) {
        t = seq[i] === 'T' ? 1 : 0; key = '';
        if (kind === 'always') { g = 1; s = a = ''; }
        else if (kind === 'one') { s = one; g = one; a = one = t; }
        else if (kind === 'two') { s = two; g = two > 1 ? 1 : 0; a = two = t ? Math.min(3, two + 1) : Math.max(0, two - 1); }
        else {
          key = past; s = table[key] === undefined ? 1 : table[key]; g = s > 1 ? 1 : 0;
          a = table[key] = t ? Math.min(3, s + 1) : Math.max(0, s - 1);
          past = bits ? (past + seq[i]).slice(-bits) : '';
        }
        out.push({ guess: g, ok: g === t, before: s, after: a, key: key });
      }
      return out;
    },
    wrong: function (r) { return r.filter(function (x) { return !x.ok; }).length; }
  };
  function rep(s, n) { return new Array(n + 1).join(s); }
  var KINDS = [['always', '总猜跳'], ['one', '一位'], ['two', '两位计数器'], ['hist', '两位 + 历史']];
  var SETS = [['循环，每次转 5 圈', rep('TTTTN', 8)], ['循环，每次转 3 圈', rep('TTN', 13)], ['一次跳、一次不跳', rep('TN', 20)], ['转很多圈的循环', rep('T', 19) + 'N' + rep('T', 19) + 'N'],
    ['一轮 8 次，没有规律的样子', rep('TNNTTTNT', 5)], ['先一种习惯，再换一种', rep('T', 14) + rep('N', 13) + rep('T', 13)], ['扔硬币', 'NTTNTTNNTNTTTNNNTNTTNNTNNNTTTNTNNTTNTNNT']];

  function bplab(el, args) {
    var h = window.LAB.h, seq = args.seq || SETS[0][1], bits = +(args.bits || 3), at = -1;
    var W = 840, L = 118, R = 92;
    var pic = h('div'), say = h('div', { 'aria-live': 'polite', style: 'min-height:3.2em;margin-top:8px;color:var(--ink2);font-size:14.5px' });
    function txt(x, y, s, o) { o = o || {}; return h('text', { x: x, y: y, dy: '.35em', 'font-size': o.size || 12.5, 'text-anchor': o.anchor || 'middle', fill: 'var(--' + (o.c || 'ink') + ')', 'font-weight': o.w || 600, 'font-family': o.mono ? 'var(--mono)' : 'var(--font)', text: s }); }
    function explain(k, runs) {
      var t = seq[k] === 'T', r2 = runs[2][k], r3 = runs[3][k];
      return '第 ' + (k + 1) + ' 次，真的' + (t ? '跳了' : '没有跳') + '。一位：上次' + (k === 0 ? '还没有记录，当作没跳' : seq[k - 1] === 'T' ? '跳了' : '没跳') + '，就猜' + (runs[1][k].guess ? '跳' : '不跳') + '，' + (runs[1][k].ok ? '对' : '错') +
        '。两位：计数器是 ' + r2.before + '，猜' + (r2.guess ? '跳' : '不跳') + '，' + (r2.ok ? '对' : '错') + '，变成 ' + r2.after +
        '。带历史：' + (bits ? '前文是 ' + r3.key + '，' : '') + '这种前文的计数器是 ' + r3.before + '，猜' + (r3.guess ? '跳' : '不跳') + '，' + (r3.ok ? '对' : '错') + '，变成 ' + r3.after + '。';
    }
    function draw() {
      var n = seq.length, cw = Math.min(26, (W - L - R) / Math.max(n, 1)), runs = KINDS.map(function (k) { return M.run(k[0], seq, bits); }), kids = [], i, k, y, x, r;
      kids.push(txt(4, 20, '真的去向', { anchor: 'start', w: 700 }));
      for (i = 0; i < n; i++) {
        x = L + i * cw;
        (function (j) {
          kids.push(h('g', { role: 'button', tabindex: 0, 'data-at': j, 'aria-label': '第 ' + (j + 1) + ' 次：' + (seq[j] === 'T' ? '跳' : '不跳') + '，点一下翻转', style: 'cursor:pointer',
            onclick: function () { flip(j); }, onmouseenter: function () { point(j); }, onfocus: function () { point(j); },
            onkeydown: function (e) { if (e.key === 'Enter' || e.key === ' ') { e.preventDefault(); flip(j); } } }, [
            h('rect', { x: x + 1, y: 8, width: Math.max(cw - 2, 1), height: 24, rx: 4, fill: 'var(--' + (seq[j] === 'T' ? 'seq' : 'io') + '-bg)', stroke: 'var(--' + (j === at ? 'hot' : seq[j] === 'T' ? 'seq' : 'io') + ')', 'stroke-width': j === at ? 2.2 : 1.2 }),
            txt(x + cw / 2, 20.5, seq[j], { size: cw > 17 ? 13 : 11, mono: true, w: 700, c: seq[j] === 'T' ? 'seq' : 'io' })]));
        })(i);
      }
      for (k = 0; k < KINDS.length; k++) {
        y = 48 + k * 32; r = runs[k];
        kids.push(txt(4, y + 12, KINDS[k][1] + (k === 3 ? '（' + bits + ' 位）' : ''), { anchor: 'start', w: 700 }));
        for (i = 0; i < n; i++) {
          x = L + i * cw;
          kids.push(h('rect', { x: x + 1, y: y, width: Math.max(cw - 2, 1), height: 24, rx: 4, fill: 'var(--' + (r[i].ok ? 'mem' : 'hot') + '-bg)', stroke: 'var(--' + (r[i].ok ? 'mem' : 'hot') + ')', 'stroke-width': i === at ? 2.2 : 1, opacity: r[i].ok ? 0.75 : 1 }));
          kids.push(txt(x + cw / 2, y + 12.5, r[i].guess ? 'T' : 'N', { size: cw > 17 ? 12.5 : 10.5, mono: true, w: 700, c: r[i].ok ? 'mem' : 'hot' }));
        }
        kids.push(txt(W - 2, y + 12, '错 ' + M.wrong(r) + ' 次', { anchor: 'end', w: 700, c: M.wrong(r) ? 'ink' : 'mem' }));
      }
      pic.innerHTML = '';
      pic.appendChild(h('svg', { viewBox: '0 0 ' + W + ' 178', width: '100%', role: 'group', 'aria-label': '每种预测器每一步的猜测' }, kids));
      if (at >= 0 && at < n) say.textContent = explain(at, runs);
      else say.textContent = '绿的是猜对，红的是猜错，格子里写的是它猜什么。指着某一列，看它为什么这样猜；点最上面一行，可以改掉那一次的去向。';
    }
    function point(j) { if (at === j) return; at = j; var a = document.activeElement, keep = a && a.getAttribute && a.getAttribute('data-at'); draw(); if (keep !== null && keep !== undefined) focus(keep); }
    function focus(j) { var g = pic.querySelector('[data-at="' + j + '"]'); if (g) g.focus({ preventScroll: true }); }
    function flip(j) { seq = seq.slice(0, j) + (seq[j] === 'T' ? 'N' : 'T') + seq.slice(j + 1); box.value = seq; sel.value = '-1'; at = j; draw(); focus(j); }
    var sel = h('select', { 'aria-label': '挑一串', onchange: function () { if (+sel.value >= 0) { seq = SETS[+sel.value][1]; box.value = seq; at = -1; draw(); } } },
      SETS.map(function (s, i) { return h('option', { value: i, text: s[0] }); }).concat([h('option', { value: -1, text: '自己写的' })]));
    var box = h('input', { type: 'text', 'aria-label': '自己写一串 T 和 N', style: 'width:380px', maxlength: 60, value: seq, spellcheck: 'false', oninput: function () { seq = box.value.toUpperCase().replace(/[^TN]/g, ''); sel.value = '-1'; at = -1; draw(); } });
    var knob = h('input', { type: 'range', min: 0, max: 6, value: bits, 'aria-label': '历史记几次', oninput: function () { bits = +knob.value; num.textContent = bits + ' 次'; draw(); } }), num = h('span', { style: 'font:650 14px var(--mono)', text: bits + ' 次' });
    el.appendChild(h('div', { class: 'wrow' }, [h('label', {}, ['挑一串', sel]), h('label', {}, ['或者自己写', box])]));
    el.appendChild(h('div', { class: 'wrow' }, [h('label', {}, ['历史记最近', knob, num])]));
    el.appendChild(pic); el.appendChild(say);
    sel.value = '-1'; SETS.forEach(function (s, i) { if (s[1] === seq) sel.value = String(i); });
    draw();
  }
  bplab.model = M; bplab.sets = SETS;
  window.LAB_WIDGETS.bplab = bplab;
})();

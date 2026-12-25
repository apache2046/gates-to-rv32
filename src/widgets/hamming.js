/* 4 位数据的纠错码：点一位把它翻过来，看哪几组不对，怎样凑出坏的那一位的号码。
   计算都在 model 里，和“离哪个码字最近”的穷举逐个对过。 */
window.LAB_WIDGETS.hamming = function (el) {
  'use strict';
  var h = LAB.h, M = window.LAB_WIDGETS.hamming.model;
  var d = 11, flip = 1 << 5;
  function bin(v, n) { return ('0000000' + v.toString(2)).slice(-n); }
  var WHO = ['总校验', '校验', '校验', '数据', '校验', '数据', '数据', '数据'];

  var tab = h('div', { class: 'tbl' }), note = h('div', { class: 'wnote', 'aria-live': 'polite' });
  function preset(t, f) { return h('button', { type: 'button', class: 'b', text: t, onclick: function () { flip = f; paint(); } }); }
  el.appendChild(h('div', { class: 'wrow' }, [h('span', { class: 'hint', text: '点“存着的”那一行里的任何一位，或者：' }),
    preset('没有错', 0), preset('错一位', 1 << 5), preset('错两位', 1 << 5 | 1 << 3),
    h('button', { type: 'button', class: 'b', text: '换一个数据', onclick: function () { d = (d * 5 + 3) & 15; paint(); } })]));
  el.appendChild(tab); el.appendChild(note);

  function paint() {
    var good = M.encode(d), c = good ^ flip, r = M.decode(c), i, body = h('tbody'), head = [h('th', { text: '号码' })], who = [h('td', { text: '放的是' })], row = [h('td', { text: '存着的', style: 'vertical-align:middle' })];
    for (i = 7; i >= 0; i--) (function (i) {
      var v = c >> i & 1, bad = flip >> i & 1;
      head.push(h('th', { class: 'c', text: String(i) }));
      who.push(h('td', { class: 'c', text: WHO[i], style: 'font-size:12.5px;color:var(--ink2)' }));
      row.push(h('td', { class: 'c' }, [h('button', { type: 'button', class: 'bitbtn' + (v ? ' on' : ''), text: String(v), 'aria-label': i + ' 号，现在是 ' + v + (bad ? '，被翻过' : '') + '，点一下翻过来',
        style: bad ? 'border-color:var(--hot);background:var(--hot-bg);color:var(--hot)' : '', onclick: function () { flip ^= 1 << i; paint(); } })]));
    })(i);
    head.push(h('th', { text: '' })); who.push(h('td')); row.push(h('td', { text: flip ? '红的被翻过' : '点一位，把它翻过来', style: 'vertical-align:middle' }));
    body.appendChild(h('tr', {}, who)); body.appendChild(h('tr', {}, row));
    [4, 2, 1, 0].forEach(function (g) {
      var tr = [h('td', { text: g ? g + ' 号管的组' : '0 号管全部' })], n = 0;
      for (var k = 7; k >= 0; k--) {
        var mine = !g || k & g, v = c >> k & 1;
        if (mine) n += v;
        tr.push(h('td', { class: 'c' }, mine ? [h('code', { text: String(v), style: v ? 'font-weight:700;background:var(--mem-bg)' : 'color:var(--ink3)' })] : []));
      }
      tr.push(h('td', { style: n & 1 ? 'color:var(--hot);font-weight:650' : 'color:var(--ink2)', text: n + ' 个 1，' + (n & 1 ? '不对' : '对') }));
      body.appendChild(h('tr', {}, tr));
    });
    var t = h('table'); t.appendChild(h('thead', {}, [h('tr', {}, head)])); t.appendChild(body);
    tab.textContent = ''; tab.appendChild(t);

    var list = [4, 2, 1].filter(function (g) { return r.s & g; }), n = M.ones(flip), say = '原来的数据是 ' + bin(d, 4) + '。';
    if (r.verdict === 'ok') say += '四个校验都对，照用。';
    else if (r.verdict === 'two') say += '分组有不对的，总数却是偶数：错了两位。' + (list.length > 1 ? list.join(' + ') + ' = ' : '') + r.s + ' 不是坏的那一位，照着去翻会越改越错，只能报告。';
    else say += '总数是奇数：错了一位。' + (list.length > 1 ? '不对的组加起来，' + list.join(' + ') + ' = ' + r.s + '，把 ' + r.s + ' 号翻回来，'
      : list.length ? '不对的只有 ' + r.s + ' 号管的组，坏的是 ' + r.s + ' 号校验自己，' : '三组都对，坏的是总校验自己，') + '数据是 ' + bin(r.d, 4) + '。';
    if (n > 2) say += '　可是你翻了 ' + n + ' 位，' + (r.verdict === 'one' ? (r.d === d ? '它碰巧没有改坏数据。' : '它以为只错一位，改出来的数是错的。') : r.verdict === 'ok' ? '它什么也没有发现。' : '它也看得出来。') + '这种码只管到两位。';
    note.textContent = say;
  }
  paint();
};
window.LAB_WIDGETS.hamming.model = {
  ones: function (v) { var n = 0; while (v) { n += v & 1; v >>= 1; } return n; },
  /* 校验坐 0、1、2、4 号，数据从低到高坐 3、5、6、7 号 */
  encode: function (d) {
    var c = (d & 1) << 3 | (d & 14) << 4, g = [1, 2, 4], self = this;
    g.forEach(function (p) { var n = 0; for (var i = 1; i < 8; i++) if (i & p) n += c >> i & 1; if (n & 1) c |= 1 << p; });
    return self.ones(c) & 1 ? c | 1 : c;
  },
  data: function (c) { return c >> 3 & 1 | c >> 4 & 14; },
  decode: function (c) {
    var s = 0, i;
    for (i = 1; i < 8; i++) if (c >> i & 1) s ^= i;
    if (this.ones(c) & 1) return { s: s, verdict: 'one', d: this.data(c ^ 1 << s) };
    return { s: s, verdict: s ? 'two' : 'ok', d: this.data(c) };
  }
};

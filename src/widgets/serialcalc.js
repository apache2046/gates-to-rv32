/* 串口计算器：做好的样子。在输入框里打字，每个字符就是送进去的一个字节；下面是解析器此刻记着的东西。
   算法在 .model 里，按状态机写；和 labs/uartcalc/model.py（正则表达式写的标准答案）拿随机字符串对照过，见 tools/tests/test_models.py。 */
window.LAB_WIDGETS.serialcalc = function (el) {
  'use strict';
  var h = LAB.h, M = window.LAB_WIDGETS.serialcalc.model, S = M.fresh(), log = [], now = '', bytes = 0;
  el.appendChild(h('style', { text:
    '.sc-term{background:var(--term-bg);color:var(--term-ink);border-radius:9px;padding:12px 16px;font:14px/1.75 var(--mono);height:238px;overflow-y:auto}' +
    '.sc-term .row{display:flex;gap:14px}.sc-term .row span:first-child{flex:1;white-space:pre-wrap;word-break:break-all}.sc-term .dim{color:var(--term-dim);font-size:12px;white-space:nowrap}' +
    '.sc-term .ans{color:var(--term-ok);font-weight:700}.sc-term .err{color:var(--term-cmd);font-weight:700}.sc-term .cur{background:var(--term-ink);color:var(--term-bg);padding:0 1px}' +
    '.sc-st{display:grid;grid-template-columns:repeat(auto-fit,minmax(120px,1fr));gap:8px;margin-top:12px}.sc-st div{border:1px solid var(--line);border-radius:8px;padding:5px 11px;background:var(--paper2)}' +
    '.sc-st small{display:block;font-size:12px;color:var(--ink3)}.sc-st b{font:700 15px var(--mono)}.sc-st .on{border-color:var(--hot);background:var(--hot-bg)}' }));
  var term = h('div', { class: 'sc-term', role: 'log', 'aria-label': '串口上的对话' }), st = h('div', { class: 'sc-st' });
  var box = h('input', { type: 'text', style: 'width:210px', placeholder: '在这里打字，= 就回答', 'aria-label': '送进串口的字符', autocomplete: 'off', spellcheck: 'false' });
  var quick = h('span', { class: 'seg', role: 'group', 'aria-label': '现成的例子' });
  ['12*34=', '3-7=', '7/2=', '5/0=', '65536+1=', '1+2+3=', ' 1 0 + 007 ='].forEach(function (s) {
    quick.appendChild(h('button', { type: 'button', text: s.trim(), onclick: function () { feed(s); } }));
  });
  function feed(s, bad) {
    for (var i = 0; i < s.length; i++) {
      var c = s.charCodeAt(i) & 255, r = M.push(S, c, !!bad);
      bytes++;
      now += bad ? '▯' : c < 32 ? '␣' : String.fromCharCode(c);
      if (c === 61 && !bad) { log.push([now, r, bytes]); now = ''; bytes = 0; if (log.length > 40) log.shift(); }
    }
    paint();
  }
  box.addEventListener('input', function () { feed(box.value); box.value = ''; });
  box.addEventListener('keydown', function (e) { if (e.key === 'Enter') { feed('\r\n'); e.preventDefault(); } });
  function cell(name, val, on) { return h('div', { class: on ? 'on' : null }, [h('small', { text: name }), h('b', { text: val })]); }
  function paint() {
    term.innerHTML = '';
    log.forEach(function (r) {
      term.appendChild(h('div', { class: 'row' }, [h('span', { text: r[0] }), h('span', { class: 'dim', text: '问 ' + r[2] + ' 个字节，答 ' + r[1].length + ' 个' })]));
      if (r[1]) term.appendChild(h('div', { class: /^-?\d/.test(r[1]) ? 'ans' : 'err', text: r[1].trim() }));
    });
    term.appendChild(h('div', { class: 'row' }, [h('span', {}, [now, h('span', { class: 'cur', text: ' ' })])]));
    term.scrollTop = term.scrollHeight;
    st.innerHTML = '';
    st.appendChild(cell('正在读', S.second ? '第二个数' : '第一个数'));
    st.appendChild(cell('第一个数', S.second ? String(S.a) : S.digits ? String(S.num) : '—'));
    st.appendChild(cell('运算', S.second ? String.fromCharCode(S.op) : '—'));
    st.appendChild(cell('第二个数', S.second && S.digits ? String(S.num) : '—'));
    st.appendChild(cell('看不懂', S.bad ? '记下了' : '没有', S.bad));
    st.appendChild(cell('太大', S.big ? '记下了' : '没有', S.big));
  }
  el.appendChild(h('div', { class: 'wrow' }, [box, quick]));
  el.appendChild(term);
  el.appendChild(st);
  el.appendChild(h('div', { class: 'wrow' }, [
    h('button', { type: 'button', class: 'b', text: '送一个坏掉的字节', onclick: function () { feed('?', true); } }),
    h('button', { type: 'button', class: 'b', text: '从头来', onclick: function () { S = M.fresh(); log = []; now = ''; bytes = 0; paint(); } }),
    h('span', { class: 'hint', text: '计算和写成字符都只要几十个周期，比一个字节的时间还短' })]));
  feed('12*34=3-7=1+');
};
window.LAB_WIDGETS.serialcalc.model = {
  fresh: function () { return { second: false, digits: false, any: false, bad: false, big: false, num: 0, a: 0, op: 0 }; },
  /* 送进一个字节，返回这时候发出去的回答（没有就是空串） */
  push: function (s, c, broken) {
    var out = '', space = c === 32 || c === 13 || c === 10;
    if (broken) { s.bad = s.any = true; return ''; }            // 坏掉的字节不知道是什么，只记下来
    if (c === 61) {
      if (s.any) {
        if (s.bad || !s.second || !s.digits) out = '?\n';
        else if (s.big) out = '!\n';
        else if (s.op === 47 && s.num === 0) out = '/\n';
        else out = String(s.op === 43 ? s.a + s.num : s.op === 45 ? s.a - s.num : s.op === 42 ? s.a * s.num : Math.floor(s.a / s.num)) + '\n';
      }
      var f = this.fresh(), k;
      for (k in f) s[k] = f[k];
      return out;
    }
    if (space) return '';
    s.any = true;
    if (c >= 48 && c <= 57) {
      s.digits = true;
      s.num = Math.min(s.num * 10 + c - 48, 999999);            // 够大就不再长
      if (s.num > 65535) s.big = true;
    } else if ((c === 43 || c === 45 || c === 42 || c === 47) && !s.second && s.digits) {
      s.second = true; s.digits = false; s.a = s.num; s.op = c; s.num = 0;
    } else s.bad = true;
    return '';
  }
};

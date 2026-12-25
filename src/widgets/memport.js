/* 单口 RAM 的四种读法：同一个时钟沿上又写又读，异步读、写优先、读优先、不变各给出什么。
   计算都在 model 里，和 labs/mem 里的 ram_async、bram_wf、bram_rf、bram_nc 逐周期对过。 */
window.LAB_WIDGETS.memport = function (el) {
  'use strict';
  var h = LAB.h, M = window.LAB_WIDGETS.memport.model;
  var s, inp, hist;
  var ROWS = [['as', '异步读', '地址一变就变'], ['wf', '写优先', '写的沿给新值'], ['rf', '读优先', '写的沿给旧值'], ['nc', '不变', '写的沿保持上次']];
  function reset() { s = M.init(); inp = { we: 1, a: 5, d: 0x33 }; hist = []; }
  function hex(v) { return v === null ? 'xx' : (v < 16 ? '0' : '') + v.toString(16); }

  var cells = h('div', { class: 'bitrow', role: 'group', 'aria-label': '存储单元，点一下选地址' });
  var seg = h('span', { class: 'seg' });
  [[0, '读'], [1, '写']].forEach(function (m) {
    seg.appendChild(h('button', { type: 'button', text: m[1], 'data-m': m[0], onclick: function () { inp.we = m[0]; paint(); } }));
  });
  var data = h('input', { type: 'text', size: 4, maxlength: 2, spellcheck: 'false', 'aria-label': '要写的数，十六进制' });
  data.addEventListener('input', function () { var v = parseInt(data.value, 16); if (!isNaN(v)) { inp.d = v & 255; paint(true); } });
  var out = h('div', { class: 'readouts' }), log = h('div', { class: 'tbl' }), note = h('div', { class: 'wnote', 'aria-live': 'polite' });

  el.appendChild(h('div', { class: 'wrow' }, [h('span', { class: 'hint', text: '点一个单元选地址：' }), cells]));
  el.appendChild(h('div', { class: 'wrow' }, [
    h('label', {}, ['这个周期', seg]), h('label', {}, ['wdata', data]),
    h('button', { type: 'button', class: 'b primary', text: '来一个时钟沿 ↑', onclick: step }),
    h('button', { type: 'button', class: 'b', text: '重来', onclick: function () { reset(); paint(); } })
  ]));
  el.appendChild(out);
  el.appendChild(note);
  el.appendChild(log);

  function step() {
    var before = { as: M.async(s, inp), wf: s.wf, rf: s.rf, nc: s.nc }, old = s.mem[inp.a];
    s = M.edge(s, inp);
    hist.push({ we: inp.we, a: inp.a, d: inp.d, as: M.async(s, inp), wf: s.wf, rf: s.rf, nc: s.nc });
    if (hist.length > 8) hist.shift();
    note.textContent = inp.we
      ? '这个沿把 ' + hex(inp.d) + ' 写进单元 ' + inp.a + '（原来是 ' + hex(old) + '）。写优先给新的 ' + hex(s.wf) + '，读优先给旧的 ' + hex(s.rf) + '，不变的那个还是 ' + hex(before.nc) + '。'
      : '这个沿读单元 ' + inp.a + '：三种同步读都给出 ' + hex(old) + '。没有写的时候，它们没有区别。';
    if (inp.we) inp.d = (inp.d + 0x11) & 255;
    paint();
  }

  function paint(typing) {
    cells.textContent = '';
    s.mem.forEach(function (v, i) {
      var on = i === inp.a;
      cells.appendChild(h('span', { class: 'bitcell' }, [
        h('button', { type: 'button', class: 'bitbtn' + (on ? (inp.we ? ' sign on' : ' on') : ''), style: 'width:48px;height:38px;font-size:15px', text: hex(v),
          'aria-label': '单元 ' + i + '，内容 ' + hex(v), 'aria-pressed': on ? 'true' : 'false', onclick: function () { inp.a = i; paint(); } }),
        h('small', { text: String(i) })]));
    });
    Array.prototype.forEach.call(seg.children, function (b) { b.className = +b.getAttribute('data-m') === inp.we ? 'on' : ''; });
    if (!typing) data.value = hex(inp.d);
    data.disabled = !inp.we;
    out.textContent = '';
    ROWS.forEach(function (r) {
      var v = r[0] === 'as' ? M.async(s, inp) : s[r[0]];
      out.appendChild(h('div', { class: 'readout' }, [h('small', { text: r[1] + '：' + r[2] }), h('b', { text: hex(v) })]));
    });
    if (!hist.length) note.textContent = '现在要' + (inp.we ? '把 ' + hex(inp.d) + ' 写进' : '读') + '单元 ' + inp.a + '。先猜一猜沿之后四个读口各是什么，再点“来一个时钟沿”。';
    log.textContent = '';
    if (!hist.length) { log.style.display = 'none'; return; }
    log.style.display = '';
    var t = h('table'), head = h('tr', {}, [h('th', { text: '沿之后' })]);
    hist.forEach(function (e) { head.appendChild(h('th', { class: 'c', text: e.we ? '写 [' + e.a + '] ← ' + hex(e.d) : '读 [' + e.a + ']' })); });
    t.appendChild(h('thead', {}, [head]));
    var body = h('tbody');
    ROWS.forEach(function (r) {
      var tr = h('tr', {}, [h('td', { text: r[1] })]);
      hist.forEach(function (e) {
        var differ = !(e.wf === e.rf && e.rf === e.nc);
        tr.appendChild(h('td', { class: 'c' }, [h('code', { text: hex(e[r[0]]), style: differ && r[0] !== 'as' ? 'background:var(--gold-bg)' : '' })]));
      });
      body.appendChild(tr);
    });
    t.appendChild(body);
    log.appendChild(t);
  }
  reset();
  paint();
};
window.LAB_WIDGETS.memport.model = {
  /* 单元里先放好 a0 … a7；三个同步读口上一次读的都是单元 6 */
  init: function () { return { mem: [0xa0, 0xa1, 0xa2, 0xa3, 0xa4, 0xa5, 0xa6, 0xa7], wf: 0xa6, rf: 0xa6, nc: 0xa6 }; },
  async: function (s, i) { return s.mem[i.a]; },
  edge: function (s, i) {
    var old = s.mem[i.a], mem = s.mem.slice();
    if (i.we) mem[i.a] = i.d;
    return { mem: mem, wf: i.we ? i.d : old, rf: old, nc: i.we ? s.nc : old };
  }
};

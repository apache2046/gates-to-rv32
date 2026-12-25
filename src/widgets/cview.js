/* C 和指令对照：左边是 C，右边是 GCC 给出的指令，同一行 C 和它变成的指令用同一种颜色。
   数据由 @gen iss_cview 在构建时编译得到，行号是编译器自己写进调试信息里的。 */
window.LAB_WIDGETS.cview = function (el) {
  var h = LAB.h, M = window.LAB_WIDGETS.cview.model, data = JSON.parse(document.getElementById('iss-cview').textContent);
  var fn = data[0], opt = '-O1', held = null, ROLE = ['data', 'gold', 'ctl', 'mem', 'seq', 'comb'];
  var WHAT = { if_else: 'if … else', for_loop: 'for', array: '数组', field: '结构体', call: '函数调用', logic: '|| 和 !=' };
  el.appendChild(h('style', { text:
    '.cvw .g{display:grid;grid-template-columns:minmax(0,1fr) minmax(0,1fr);gap:16px;margin-top:10px;align-items:start}.cvw .p{border:1px solid var(--line);border-radius:9px;background:var(--code-bg);padding:7px 0;font:13px/1.66 var(--mono);overflow-x:auto}' +
    '.cvw .p div{white-space:pre;padding:0 12px 0 9px;border-left:4px solid transparent;min-width:max-content;cursor:default}.cvw .p div.m{border-left-color:var(--r)}.cvw .p div.lit{background:var(--rb)}.cvw .p i{display:inline-block;width:2.6em;font-style:normal;color:var(--p);font-weight:600}' +
    '.cvw .t{font-size:13px;font-weight:650;color:var(--ink2);margin-bottom:5px}@media (max-width:860px){.cvw .g{grid-template-columns:minmax(0,1fr)}}' }));
  var fseg = h('span', { class: 'seg', role: 'group', 'aria-label': '选一种写法', style: 'flex-wrap:wrap' }), oseg = h('span', { class: 'seg', role: 'group', 'aria-label': '优化级别' });
  data.forEach(function (d) { fseg.appendChild(h('button', { type: 'button', 'data-k': d.name, text: WHAT[d.name] || d.name, style: 'font-family:var(--font)', onclick: function () { fn = d; held = null; paint(); } })); });
  ['-O0', '-O1', '-O2'].forEach(function (o) { oseg.appendChild(h('button', { type: 'button', 'data-k': o, text: o, onclick: function () { opt = o; held = null; paint(); } })); });
  var left = h('div', { class: 'p' }), right = h('div', { class: 'p' }), lt = h('div', { class: 't', text: 'C（鼠标放上去，或用 Tab 键选一行）' }), rt = h('div', { class: 't' }), note = h('div', { class: 'wnote', 'aria-live': 'polite' });
  el.appendChild(h('div', { class: 'cvw' }, [h('div', { class: 'wrow' }, [fseg, oseg]), h('div', { class: 'g' }, [h('div', null, [lt, left]), h('div', null, [rt, right])]), note]));

  function light(n) {
    LAB.$$('[data-n]', left).concat(LAB.$$('[data-n]', right)).forEach(function (d) { d.classList.toggle('lit', n !== null && d.getAttribute('data-n') === String(n)); });
    if (n === null) { note.textContent = '同样的颜色是同一行 C。对应关系来自编译器记录的行号，优化之后只是大致如此。'; return; }
    var k = M.count(fn.views[opt], n);
    note.textContent = fn.c[n].trim() + '　→　' + (k ? k + ' 条指令' : '没有指令：编译器把它并进了别的行，或者根本用不着');
  }
  function row(text, n, color, mark) {
    var d = h('div', { 'data-n': n, class: color ? 'm' : '', style: color ? '--r:var(--' + color + ');--rb:var(--' + color + '-bg)' : '--rb:var(--paper2)' }, [mark !== undefined ? h('i', { text: mark ? mark + ':' : '' }) : '', text || ' ']);
    d.addEventListener('mouseenter', function () { light(n); }); d.addEventListener('mouseleave', function () { light(held); });
    d.addEventListener('click', function () { held = held === n ? null : n; light(held); });
    return d;
  }
  function paint() {
    [[fseg, fn.name], [oseg, opt]].forEach(function (s) { LAB.$$('button', s[0]).forEach(function (b) { var on = b.getAttribute('data-k') === s[1]; b.className = on ? 'on' : ''; b.setAttribute('aria-pressed', on); }); });
    var asm = fn.views[opt], color = M.colors(asm, ROLE);
    left.textContent = ''; right.textContent = '';
    fn.c.forEach(function (t, n) {
      var d = row(t, n, color[n]);
      if (color[n]) { d.tabIndex = 0; d.addEventListener('focus', function () { light(n); }); d.addEventListener('blur', function () { light(held); }); }
      left.appendChild(d);
    });
    asm.forEach(function (a) { right.appendChild(row(a[1], a[2], color[a[2]], a[0])); });
    rt.textContent = '指令：' + asm.length + ' 条';
    light(null);
  }
  paint();
};

/* 纯函数部分：每一行 C 用哪种颜色，变成了几条指令。 */
window.LAB_WIDGETS.cview.model = {
  colors: function (asm, roles) {
    var seen = [];
    asm.forEach(function (a) { if (seen.indexOf(a[2]) < 0) seen.push(a[2]); });
    var out = {};
    seen.sort(function (a, b) { return a - b; }).forEach(function (n, k) { out[n] = roles[k % roles.length]; });
    return out;
  },
  count: function (asm, n) { return asm.filter(function (a) { return a[2] === n; }).length; }
};

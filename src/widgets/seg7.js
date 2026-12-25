/* 七段数码管：选一个十六进制数字，按参考答案仿真出来的 seg[6:0] 点亮各段。
   也可以反过来：点数码管上的某一段，看拼出来的图案是哪个数字。 */
window.LAB_WIDGETS.seg7 = function (el) {
  var h = LAB.h, table = JSON.parse(document.getElementById('data-seg7').textContent);   // 'a' → 'gfedcba'
  var ORDER = 'gfedcba', bits = table['5'];
  var shapes = {
    a: '24,10 30,4 78,4 84,10 78,16 30,16', b: '86,12 92,18 92,62 86,68 80,62 80,18', c: '86,72 92,78 92,122 86,128 80,122 80,78',
    d: '24,130 30,124 78,124 84,130 78,136 30,136', e: '22,72 28,78 28,122 22,128 16,122 16,78', f: '22,12 28,18 28,62 22,68 16,62 16,18',
    g: '24,70 30,64 78,64 84,70 78,76 30,76'
  };
  var svg = h('svg', { viewBox: '0 0 108 140', width: 130, height: 168, role: 'group', 'aria-label': '七段数码管' }), segs = {}, marks = {};
  function flip(k) { var i = ORDER.indexOf(k); bits = bits.slice(0, i) + (bits[i] === '1' ? '0' : '1') + bits.slice(i + 1); paint(); }
  'abcdefg'.split('').forEach(function (k) {
    var p = h('polygon', { points: shapes[k], tabindex: 0, role: 'button', 'aria-label': k + ' 段', onclick: function () { flip(k); },
      onkeydown: function (e) { if (e.key === 'Enter' || e.key === ' ') { e.preventDefault(); flip(k); } } });
    var c = shapes[k].split(' ').map(function (s) { return s.split(',').map(Number); });
    var t = h('text', { x: (c[0][0] + c[3][0]) / 2, y: (c[0][1] + c[3][1]) / 2 + 3.5, 'text-anchor': 'middle', 'font-size': 9, class: 'm', text: k });
    svg.appendChild(p); svg.appendChild(t); segs[k] = p; marks[k] = t;
  });
  var keys = h('div', { class: 'wrow', style: 'gap:6px' }), btns = {};
  '0123456789abcdef'.split('').forEach(function (d) {
    btns[d] = h('button', { type: 'button', class: 'b', text: d.toUpperCase(), onclick: function () { bits = table[d]; paint(); } });
    keys.appendChild(btns[d]);
  });
  var row = h('div', { class: 'bitrow' }), cells = {}, line = h('div', { class: 'insn-asm', hidden: true }), note = h('div', { class: 'wnote' });
  var ask = h('button', { type: 'button', class: 'b', text: '看这一行代码', onclick: function () { line.hidden = !line.hidden; ask.textContent = line.hidden ? '看这一行代码' : '收起代码'; } });
  ORDER.split('').forEach(function (k) { cells[k] = h('span', { class: 'vchip' }); row.appendChild(h('div', { class: 'bitcell' }, [h('small', { text: k }), cells[k]])); });
  el.appendChild(keys);
  el.appendChild(h('div', { class: 'wrow', style: 'gap:32px;align-items:center' }, [svg, h('div', {}, [row, h('div', { style: 'margin-top:12px' }, [ask]), h('div', { style: 'margin-top:8px' }, [line]), note])]));
  function paint() {
    var hit = null;
    Object.keys(table).forEach(function (d) { if (table[d] === bits) hit = d; btns[d].classList.toggle('primary', table[d] === bits); });
    ORDER.split('').forEach(function (k, i) {
      var on = bits[i] === '1';
      segs[k].setAttribute('style', 'cursor:pointer;' + (on ? 'fill:var(--hot);stroke:var(--hot)' : 'fill:var(--line2);stroke:var(--line)'));
      segs[k].setAttribute('aria-pressed', on ? 'true' : 'false');
      marks[k].setAttribute('style', 'pointer-events:none;fill:' + (on ? 'var(--paper)' : 'var(--ink3)'));
      cells[k].textContent = bits[i]; cells[k].className = 'vchip v' + bits[i];
    });
    line.textContent = (hit === null ? '' : "4'h" + hit.toUpperCase() + ':  ') + "seg = 7'b" + bits.slice(0, 3) + '_' + bits.slice(3) + ';';
    note.textContent = hit === null ? '这个图案不是 0 到 F 里的任何一个。点某一段可以点亮或熄灭它。' : '这是数字 ' + hit.toUpperCase() + ' 的字形。点某一段可以点亮或熄灭它。';
  }
  paint();
};

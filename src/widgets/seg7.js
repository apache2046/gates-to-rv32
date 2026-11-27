/* 七段数码管：选一个十六进制数字，按参考答案仿真出的 seg[6:0] 点亮各段。 */
window.SVLAB_WIDGETS.seg7 = function (el) {
  var h = window.SVLAB_H;
  var table = JSON.parse(document.getElementById('data-seg7').textContent);   // 'a' -> 'gfedcba'
  var cur = '5';
  var NS = 'http://www.w3.org/2000/svg';
  // 每一段是一个六边形条，顺序 a b c d e f g
  var shapes = {
    a: '24,10 30,4 78,4 84,10 78,16 30,16', b: '86,12 92,18 92,62 86,68 80,62 80,18', c: '86,72 92,78 92,122 86,128 80,122 80,78',
    d: '24,130 30,124 78,124 84,130 78,136 30,136', e: '22,72 28,78 28,122 22,128 16,122 16,78', f: '22,12 28,18 28,62 22,68 16,62 16,18',
    g: '24,70 30,64 78,64 84,70 78,76 30,76'
  };
  var svg = document.createElementNS(NS, 'svg');
  svg.setAttribute('viewBox', '0 0 108 140'); svg.setAttribute('width', '108'); svg.setAttribute('height', '140');
  var segs = {};
  'abcdefg'.split('').forEach(function (k) {
    var p = document.createElementNS(NS, 'polygon');
    p.setAttribute('points', shapes[k]);
    svg.appendChild(p); segs[k] = p;
    var c = shapes[k].split(' ').map(function (s) { return s.split(',').map(Number); });
    var t = document.createElementNS(NS, 'text');
    t.setAttribute('x', (c[0][0] + c[3][0]) / 2); t.setAttribute('y', (c[0][1] + c[3][1]) / 2 + 3.5);
    t.setAttribute('text-anchor', 'middle'); t.setAttribute('font-size', '9'); t.setAttribute('class', 'm');
    t.textContent = k; svg.appendChild(t); segs[k + 't'] = t;
  });
  var keys = h('div', { class: 'wrow' });
  var btns = [];
  '0123456789abcdef'.split('').forEach(function (d) {
    var b = h('button', { type: 'button', class: 'b', text: d.toUpperCase(), onclick: function () { cur = d; paint(); } });
    btns.push([d, b]); keys.appendChild(b);
  });
  var bits = h('div', { class: 'bitrow' });
  var cells = [];
  'gfedcba'.split('').forEach(function (k) {
    var v = h('span', { class: 'vchip' });
    cells.push(v);
    bits.appendChild(h('div', { class: 'bitcell' }, [h('small', { text: k }), v]));
  });
  var label = h('code');
  el.appendChild(keys);
  el.appendChild(h('div', { class: 'wrow', style: 'gap:28px;align-items:center' }, [svg, h('div', {}, [h('div', { class: 'hint', style: 'margin-bottom:6px' }, [label]), bits])]));
  el.appendChild(h('div', { class: 'hint', text: '译码表取自参考答案的仿真输出（make seg7table）。' }));
  function paint() {
    var pat = table[cur];
    'gfedcba'.split('').forEach(function (k, i) {
      var on = pat[i] === '1';
      segs[k].setAttribute('style', on ? 'fill:var(--hot);stroke:var(--hot)' : 'fill:var(--line2);stroke:var(--line)');
      segs[k + 't'].setAttribute('style', 'fill:' + (on ? 'var(--paper)' : 'var(--ink3)'));
      cells[i].textContent = pat[i]; cells[i].className = 'vchip v' + pat[i];
    });
    label.textContent = "hex = 4'h" + cur.toUpperCase() + "  →  seg = 7'b" + pat.slice(0, 3) + '_' + pat.slice(3);
    btns.forEach(function (p) { p[1].classList.toggle('primary', p[0] === cur); });
  }
  paint();
};

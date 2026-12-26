// 搭一摞存储器：层数、每层多厚、用微凸点还是混合键合，看高度过不过线、最底下多热。侧视图里高度照比例画。
// 公式和 asic/advpkg/stack.py 一样，常数抄自 asic/advpkg/data/inputs.csv；asic/advpkg/widgets.py 用 node 比对。
(function () {
  var BASE = { n: 16, base: 100, die: 30, bump: 13, hybrid: 1.3, rbump: 4.2, rhybrid: 1.2, wiring: 5, kwiring: 1.5, ksi: 120, pbase: 10, pdram: 20, h: 10000, area: 140.8, limit: 775 };
  function height(p, joint) { return p.base + p.n * (p.die + p[joint]); }
  // 每一层的温度（比冷却水高多少），从最底下的逻辑裸片数起；第 0 个是逻辑裸片，后面是第 1、2 … n 层存储裸片
  function temps(p, joint) {
    var one = p.pdram / p.n, a = p.area, si = function (um) { return um / 1000 / (p.ksi * 1e-3 * a); }, all = p.pbase + p.pdram;
    var t = all / (p.h * a * 1e-6), rest = p.limit - height(p, joint), out = [], k, below;
    if (rest > 0) t += all * si(rest);
    for (k = p.n; k > 0; k--) {
      below = p.pbase + (k - 1) * one;
      t += (below + one) * si(p.die - p.wiring); out[k] = t;                                  // 晶体管在这颗裸片的下表面
      t += below * (p.wiring / 1000 / (p.kwiring * 1e-3 * a) + p['r' + joint] / a);
    }
    out[0] = t + p.pbase * si(p.base);
    return out;
  }
  // 只算这一摞自己造成的温差：最底下减去顶面，不算顶面到冷却水那一段
  function inside(p, joint) { return temps(p, joint)[0] - (p.pbase + p.pdram) / (p.h * p.area * 1e-6); }
  window.LAB_WIDGETS = window.LAB_WIDGETS || {};
  window.LAB_WIDGETS.advpkg_stack = function (el) {
    var h = LAB.h, st = { n: 12, die: 30, joint: 'bump', watt: 30, limit: 775, gbit: 24, rate: 8 };
    function slider(label, key, min, max, step, fmt) {
      var b = h('b', {}), r = h('input', { type: 'range', min: min, max: max, step: step, 'aria-label': label, oninput: function () { st[key] = +r.value; draw(); } });
      return { el: h('label', { style: 'display:grid;grid-template-columns:9em 190px auto;gap:10px;align-items:center' }, [label, r, b]), show: function () { r.value = st[key]; b.textContent = fmt(st[key]); } };
    }
    function seg(label, key, items) {
      var box = h('div', { class: 'seg', role: 'group', 'aria-label': label });
      items.forEach(function (it) { box.appendChild(h('button', { type: 'button', 'data-v': it[0], onclick: function () { st[key] = it[0]; draw(); } }, [it[1]])); });
      return { el: h('label', { style: 'display:grid;grid-template-columns:9em auto;gap:10px;align-items:center;justify-content:start' }, [label, box]), show: function () { [].forEach.call(box.children, function (b) { var on = b.getAttribute('data-v') === String(st[key]); b.className = on ? 'on' : ''; b.setAttribute('aria-pressed', on); }); } };
    }
    var ctl = [seg('层和层之间', 'joint', [['bump', '微凸点 13 µm'], ['hybrid', '混合键合 1.3 µm']]), slider('存储裸片几层', 'n', 1, 24, 1, function (v) { return v + ' 层'; }), slider('每层多厚', 'die', 15, 60, 1, function (v) { return v + ' µm'; }),
      seg('允许多高', 'limit', [[720, '720 µm'], [775, '775 µm']]), seg('每层多少 Gbit', 'gbit', [[24, '24'], [32, '32']]), slider('每根线多快', 'rate', 2, 12, 0.5, function (v) { return v + ' Gbit/s'; }), slider('一共发多少热', 'watt', 10, 80, 5, function (v) { return v + ' W'; })];
    var svg = h('svg', { viewBox: '0 0 330 330', width: 330, height: 330, role: 'img', 'aria-label': '这一摞的侧面，高度照比例' }), side = h('div', { style: 'flex:1;min-width:340px;display:grid;gap:9px' }, ctl.map(function (c) { return c.el; }));
    var out = h('div', { class: 'readouts' }), note = h('div', { class: 'wnote', 'aria-live': 'polite' });
    el.appendChild(h('div', { class: 'wrow' }, [svg, side])); el.appendChild(out); el.appendChild(note);
    function text(x, y, s, cls, anchor) { return h('text', { x: x, y: y, class: cls, 'text-anchor': anchor || 'start', style: 'font:12px var(--font)' }, [s]); }
    function hue(t) { var u = Math.max(0, Math.min(1, t / 80)); return 'color-mix(in srgb, var(--hot) ' + (100 * u).toFixed(0) + '%, var(--s1))'; }        // 0 K 蓝，80 K 红
    function draw() {
      ctl.forEach(function (c) { c.show(); });
      var p = {}, k; for (k in BASE) p[k] = BASE[k];
      p.n = st.n; p.die = st.die; p.limit = st.limit; p.pbase = st.watt / 3; p.pdram = 2 * st.watt / 3;
      var tall = height(p, st.joint), t = temps(p, st.joint), over = tall > p.limit, full = Math.max(tall, p.limit), s = 286 / Math.max(800, full + 20), y = function (um) { return 306 - um * s; }, x0 = 24, w = 190, z = p.base, i;
      svg.textContent = '';
      svg.appendChild(h('rect', { x: x0 - 12, y: 306, width: w + 24, height: 10, class: 'f-io' }));
      svg.appendChild(h('rect', { x: x0, y: y(p.base), width: w, height: p.base * s, style: 'fill:' + hue(t[0]) }));
      for (i = 1; i <= p.n; i++) {
        svg.appendChild(h('rect', { x: x0, y: y(z + p[st.joint]), width: w, height: p[st.joint] * s, class: 'f-io', 'stroke-width': 0 }));
        if (st.joint === 'bump') for (var j = 0; j < 14; j++) svg.appendChild(h('rect', { x: x0 + 5 + j * 13.4, y: y(z + p.bump), width: 6, height: p.bump * s, class: 'b-gold' }));
        z += p[st.joint];
        var last = i === p.n && !over, top = last ? p.limit : z + p.die;                      // 最上面那颗不用磨那么薄，补满高度
        svg.appendChild(h('rect', { x: x0, y: y(top), width: w, height: (top - z) * s, style: 'fill:' + hue(t[i]) }));
        z += p.die;
      }
      svg.appendChild(h('line', { x1: 6, x2: 324, y1: y(p.limit), y2: y(p.limit), class: 's-hot', 'stroke-width': 1.6, 'stroke-dasharray': '6 4' }));
      svg.appendChild(text(x0 + w + 12, y(p.limit) - 6, '上限 ' + p.limit + ' µm', 't-hot'));
      svg.appendChild(text(x0 + w + 12, y(p.limit) + 22, '最上面 +' + t[p.n].toFixed(0) + ' K', 'f-ink2'));
      svg.appendChild(text(x0 + w + 12, y(p.base / 2) + 4, '逻辑裸片 +' + t[0].toFixed(0) + ' K', 'f-ink2'));
      svg.appendChild(text(x0 + w / 2, 328, '基板或中介层', 'f-dim', 'middle'));
      out.textContent = '';
      [['裸片和连接一共', tall.toFixed(0) + ' µm'], ['离上限', over ? '超出 ' + (tall - p.limit).toFixed(0) : '还剩 ' + (p.limit - tall).toFixed(0)], ['容量', (p.n * st.gbit / 8).toFixed(0) + ' GB'], ['带宽，2048 根线', (2048 * st.rate / 8).toFixed(0) + ' GB/s'], ['这一摞自己的温差', inside(p, st.joint).toFixed(1) + ' K']]
        .forEach(function (r) { out.appendChild(h('div', { class: 'readout' }, [h('small', {}, [r[0]]), h('b', {}, [r[1]])])); });
      note.textContent = (over ? '超高了，这一摞装不进封装。磨薄一点、少叠几层，或者换混合键合。' : '放得下。最上面那颗不必磨薄，正好补满高度。') + '层数不改带宽，带宽由底下那排线决定。温度比冷却水高出多少，按这一章的模型算，发热量是假设。';
      note.style.color = over ? 'var(--hot)' : '';
    }
    draw();
  };
  window.LAB_WIDGETS.advpkg_stack.model = { base: BASE, height: height, temps: temps, inside: inside };
})();

// 查延迟表：选一个单元，拖动输入转换时间和负载，看落在表的哪四格之间，插值怎么算。
// 数据是页面里 id="nldm-data" 的那一段 JSON，由构建脚本从工艺库里读出来。
(function () {
  function seg(xs, x) { var i = 0; while (i < xs.length - 2 && xs[i + 1] <= x) i++; return i; }
  function lerp(x0, y0, x1, y1, x) { return y0 + (y1 - y0) * (x - x0) / (x1 - x0); }

  // 双线性插值，和时序工具的做法一样；返回中间每一步，页面上原样写出来
  function look(slews, loads, t, slew, load) {
    var i = seg(slews, slew), j = seg(loads, load);
    var r0 = lerp(loads[j], t[i][j], loads[j + 1], t[i][j + 1], load);
    var r1 = lerp(loads[j], t[i + 1][j], loads[j + 1], t[i + 1][j + 1], load);
    return { i: i, j: j, r0: r0, r1: r1, value: lerp(slews[i], r0, slews[i + 1], r1, slew) };
  }

  window.LAB_WIDGETS = window.LAB_WIDGETS || {};
  window.LAB_WIDGETS.nldm = function (el) {
    var h = LAB.h, data = JSON.parse(document.getElementById('nldm-data').textContent), names = Object.keys(data);
    var st = { cell: 'nand2_1', s: 0.4595, c: 0.5157 };     // s、c 是滑块位置 0…1，按对数对应到表的范围；初值就是实验里手算的那个点
    function at(xs, p) { return xs[0] * Math.pow(xs[xs.length - 1] / xs[0], p); }
    function ps(v) { return (v * 1000).toFixed(1); }
    var seg1 = h('div', { class: 'seg', role: 'group', 'aria-label': '选单元' });
    names.forEach(function (n) { seg1.appendChild(h('button', { type: 'button', 'data-n': n, onclick: function () { st.cell = n; draw(); } }, [n])); });
    var rs = h('input', { type: 'range', min: 0, max: 10000, value: st.s * 10000, 'aria-label': '输入转换时间', oninput: function () { st.s = rs.value / 10000; draw(); } });
    var rc = h('input', { type: 'range', min: 0, max: 10000, value: st.c * 10000, 'aria-label': '输出负载', oninput: function () { st.c = rc.value / 10000; draw(); } });
    var ls = h('b', {}), lc = h('b', {}), grid = h('div', { class: 'tbl nldm' }), steps = h('div', { class: 'wnote' }), out = h('div', { class: 'readouts' });
    el.appendChild(h('div', { class: 'wrow' }, [seg1]));
    el.appendChild(h('div', { class: 'wrow' }, [h('label', {}, ['输入转换时间', rs, ls]), h('label', {}, ['输出负载', rc, lc])]));
    el.appendChild(out); el.appendChild(grid); el.appendChild(steps);

    function draw() {
      var d = data[st.cell], slew = at(d.slew, st.s), load = at(d.load, st.c);
      var a = look(d.slew, d.load, d.delay, slew, load), b = look(d.slew, d.load, d.tran, slew, load);
      [].forEach.call(seg1.children, function (x) { var on = x.getAttribute('data-n') === st.cell; x.className = on ? 'on' : ''; x.setAttribute('aria-pressed', on); });
      ls.textContent = ps(slew) + ' ps'; lc.textContent = (load * 1000).toFixed(2) + ' fF';
      out.textContent = '';
      [['延迟 ' + d.arc, ps(a.value) + ' ps'], ['输出的转换时间', ps(b.value) + ' ps'], ['面积', d.area.toFixed(2) + ' µm²']].forEach(function (x) { out.appendChild(h('div', { class: 'readout' }, [h('small', {}, [x[0]]), h('b', {}, [x[1]])])); });
      var t = h('table', {}), head = h('tr', {}, [h('th', {}, ['转换时间 ＼ 负载'])]);
      d.load.forEach(function (v, j) { head.appendChild(h('th', { style: j === a.j || j === a.j + 1 ? 'color:var(--copper-ink)' : '' }, [(v * 1000).toPrecision(3) + ' fF'])); });
      t.appendChild(h('thead', {}, [head]));
      var body = h('tbody', {});
      d.delay.forEach(function (row, i) {
        var tr = h('tr', {}, [h('th', { style: i === a.i || i === a.i + 1 ? 'color:var(--copper-ink)' : '' }, [ps(d.slew[i]) + ' ps'])]);
        row.forEach(function (v, j) {
          var on = (i === a.i || i === a.i + 1) && (j === a.j || j === a.j + 1);
          tr.appendChild(h('td', { style: on ? 'background:var(--gold-bg);font-weight:700' : '' }, [ps(v)]));
        });
        body.appendChild(tr);
      });
      t.appendChild(body); grid.textContent = ''; grid.appendChild(t);
      var fy = (load - d.load[a.j]) / (d.load[a.j + 1] - d.load[a.j]), fx = (slew - d.slew[a.i]) / (d.slew[a.i + 1] - d.slew[a.i]);
      steps.textContent = '';
      ['① 沿负载方向走了全程的 ' + fy.toFixed(3) + '：上面一行得 ' + ps(a.r0) + ' ps，下面一行得 ' + ps(a.r1) + ' ps。',
        '② 沿转换时间方向走了全程的 ' + fx.toFixed(3) + '：' + ps(a.r0) + ' + ' + fx.toFixed(3) + ' × (' + ps(a.r1) + ' − ' + ps(a.r0) + ') = ' + ps(a.value) + ' ps。'].forEach(function (s) { steps.appendChild(h('div', {}, [s])); });
    }
    draw();
  };
  window.LAB_WIDGETS.nldm.model = { look: look };
})();

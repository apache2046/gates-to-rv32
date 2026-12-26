// 给一块板子供电：开关每个负载，换 3.3 V 的稳压器，改室温、USB 的电压、开关的斜率电容 → 电流、结温、上电的头几毫秒。
// 数据是页面里 id="schematic-data" 的 JSON（pcb/sch/data/）；算法和 pcb/sch/budget.py、startup.py 一样，pcb/sch/widget_check.py 对过。
(function () {
  // 稳压器：发热、结温、最多能送多少毫安
  function heat(r, vin, ma, ta) { var w = (vin - r.volt) * ma / 1000; return [w, ta + r.theta * w]; }
  // 几个点连成的折线在 x 那里多高；两头以外，用头上那一点的
  function line(p, x) {
    for (var k = 1; k < p.length; k++) if (x >= p[k - 1][0] && x <= p[k][0]) return p[k - 1][1] + (p[k][1] - p[k - 1][1]) * (x - p[k - 1][0]) / (p[k][0] - p[k - 1][0]);
    return x < p[0][0] ? p[0][1] : p[p.length - 1][1];
  }
  function drop(r, ma) { return line(r.drop, ma); }
  function carry(r, vin, ta) {
    var head = vin - r.volt;
    if (head <= 0 || head < r.drop[0][1]) return 0;
    return Math.min(1000 * r.imax, line(r.drop.map(function (p) { return [p[1], p[0]]; }), head), 1000 * (r.tj - ta) / r.theta / head);
  }

  // 上电的头几毫秒，每 0.2 µs 算一步；和 startup.py 的 simulate 一行对一行
  function ldo(v, t) { var x = (t - 0.2e-3) / 0.3e-3; return x <= 0 ? 0 : x < 1 ? v * 0.94 * x : v * (1 - 0.06 * Math.pow(2.718, -(x - 1) * 3)); }
  function push(want, have, v, short, full, c, load) { return Math.max(0, Math.min((want - have) * c / 0.2e-6 + load, short + (full - short) * have / v)); }
  function startup(o) {
    var DT = 0.2e-6, c = o.farads, slew = (o.ct ? 1900 / o.ct : 44) * 1e3, wait = o.ct ? 2e-6 * o.ct : 52e-6, v12 = 0, vin = 0, v33 = 0, gate = 0, on = null, out = [], n = Math.floor(o.ms * 1e-3 / DT), k;
    for (k = 0; k < n; k++) {
      var t = k * DT, i12 = push(ldo(1.2, t), v12, 1.2, 0.755, 1.55, c['1.2'], 0.015), i33 = 0, load5 = 0.1 * vin / 3.3;
      v12 += (i12 - 0.015 * (v12 > 0.5 ? 1 : 0)) * DT / c['1.2'];
      if (o.sw) {
        if (on === null && v12 >= 1) on = t;
        if (on !== null && t > on + wait) gate = Math.min(gate + slew * DT, 5);
        i33 = Math.max(0, Math.min(gate, vin) - v33) / 0.09;
        var i5 = push(ldo(3.3, t), vin, 3.3, 0.355, 0.72, c['in'], load5 + i33);
        vin += (i5 - i33 - load5) * DT / c['in'];
        v33 += (i33 - 0.074 * v33 / 3.3) * DT / c['3.3'];
      } else {
        i5 = push(ldo(3.3, t), vin, 3.3, 0.355, 0.72, c['in'] + c['3.3'], load5 + 0.074 * v33 / 3.3);
        vin += (i5 - load5 - 0.074 * vin / 3.3) * DT / (c['in'] + c['3.3']);
        v33 = vin;
      }
      if (k % 50 === 0) out.push([t * 1e3, v12, vin, v33, i12 + i5]);
    }
    return out;
  }
  function when(rows, col, v) { for (var k = 0; k < rows.length; k++) if (rows[k][col] >= v) return rows[k][0]; return null; }
  function slope(rows, col, v) { var a = when(rows, col, 0.1 * v), b = when(rows, col, 0.9 * v); return b === null ? null : 0.8 * v / Math.max(b - a, 0.01); }
  function before(rows) { var b = when(rows, 3, 0.05), k; if (b === null) return 0; for (k = 0; k < rows.length; k++) if (rows[k][0] >= b) return rows[k][1]; }

  window.LAB_WIDGETS = window.LAB_WIDGETS || {};
  window.LAB_WIDGETS.schematic_power = function (el) {
    var h = LAB.h, D = JSON.parse(document.getElementById('schematic-data').textContent), regs = D.regs.filter(function (r) { return r.volt === 3.3; }), small = D.regs.filter(function (r) { return r.volt === 1.2; })[0];
    var st = { off: {}, key: 'typ', reg: 1, ta: 25, vin: 5, ct: 1000, sw: true }, art = h('div', {}), out = h('div', { class: 'readouts' }), note = h('div', { class: 'wnote' }), run = null, runKey = '';
    var short = function (l) { return l.name.split(/[ ：，]/)[0].replace(/^USB$/, 'USB 桥').replace('键盘那一侧的上拉电阻', '键盘的上拉').replace('两只指示灯', '指示灯').replace('芯片内核和锁相环', '芯片内核'); };
    var chips = h('div', { class: 'wrow', style: 'gap:6px' }, D.loads.map(function (l, k) {
      return h('button', { class: 'b', type: 'button', 'aria-pressed': 'true', onclick: function () { st.off[k] = !st.off[k]; this.setAttribute('aria-pressed', String(!st.off[k])); this.style.cssText = st.off[k] ? 'opacity:.45;text-decoration:line-through' : ''; draw(); } }, [short(l)]);
    }));
    function seg(items, get, set) {
      var bs = items.map(function (t, k) { return h('button', { type: 'button', onclick: function () { set(k); draw(); } }, [t]); }), box = h('span', { class: 'seg' }, bs);
      box.show = function () { bs.forEach(function (b, k) { b.className = get() === k ? 'on' : ''; }); };
      return box;
    }
    function range(label, min, max, step, get, set, show) {
      var b = h('b', { style: 'min-width:4.6em' }), i = h('input', { type: 'range', min: min, max: max, step: step, 'aria-label': label, oninput: function () { set(+i.value); draw(); } }), l = h('label', {}, [label, i, b]);
      l.show = function () { i.value = get(); b.textContent = show(); };
      return l;
    }
    var CTS = [0, 100, 150, 220, 330, 470, 680, 1000, 1500, 2200, 3300, 4700, 10000];
    var ctl = [seg(['平时', '全部同时最大'], function () { return st.key === 'typ' ? 0 : 1; }, function (k) { st.key = k ? 'max' : 'typ'; }), seg(regs.map(function (r) { return r.package; }), function () { return st.reg; }, function (k) { st.reg = k; }),
      range('屋子里', 0, 60, 1, function () { return st.ta; }, function (v) { st.ta = v; }, function () { return st.ta + ' °C'; }), range('USB 送来', 4.4, 5.5, 0.05, function () { return st.vin; }, function (v) { st.vin = v; }, function () { return st.vin.toFixed(2) + ' V'; }),
      range('开关的 CT', 0, CTS.length - 1, 1, function () { return CTS.indexOf(st.ct); }, function (v) { st.ct = CTS[v]; }, function () { return !st.ct ? '空着' : st.ct < 1000 ? st.ct + ' pF' : st.ct / 1000 + ' nF'; }),
      seg(['1.2 V 到了才开', '不要开关'], function () { return st.sw ? 0 : 1; }, function (k) { st.sw = !k; })];
    el.appendChild(chips);
    el.appendChild(h('div', { class: 'wrow' }, [h('label', {}, ['负载', ctl[0]]), h('label', {}, ['3.3 V 的稳压器', ctl[1]])]));
    el.appendChild(h('div', { class: 'wrow' }, [ctl[2], ctl[3]]));
    el.appendChild(h('div', { class: 'wrow' }, [h('label', {}, ['次序', ctl[5]]), ctl[4]]));
    el.appendChild(art); el.appendChild(out); el.appendChild(note);

    function draw() {
      ctl.forEach(function (c) { c.show(); });
      var sum = { '3.3 V': 0, '1.2 V': 0, '5 V': 0 };
      D.loads.forEach(function (l, k) { if (!st.off[k]) sum[l.rail] += l[st.key]; });
      var usb = sum['3.3 V'] + sum['1.2 V'] + sum['5 V'], r = regs[st.reg], a = heat(r, st.vin, sum['3.3 V'], st.ta), b = heat(small, st.vin, sum['1.2 V'], st.ta), can = carry(r, st.vin, st.ta), want = drop(r, sum['3.3 V']), low = st.vin - 3.3 < want, hot = a[1] > r.tj;
      var key = [st.ct, st.sw].join();
      if (key !== runKey) { run = startup({ ct: st.ct, sw: st.sw, farads: D.farads, ms: !st.sw ? 3 : st.ct > 3000 ? 45 : st.ct > 1000 ? 14 : 6 }); runKey = key; }
      var s33 = slope(run, 3, 3.3), first = before(run), okOrder = first >= 0.5, okSlope = s33 !== null && s33 >= 0.6 && s33 <= 10;

      var g = h('svg', { viewBox: '0 0 840 300', width: 840, height: 300, role: 'img', 'aria-label': '供电的树和上电的曲线', style: 'max-width:100%;height:auto;display:block' });
      function add(tag, at, parent) { var n = h(tag, at); (parent || g).appendChild(n); return n; }
      function text(x, y, t, anchor, css) { add('text', { x: x, y: y, 'text-anchor': anchor || 'start', style: 'fill:var(--ink2);font:12px var(--font);' + (css || ''), text: t }); }
      function wire(x0, y0, x1, y1, ma) { add('path', { d: 'M' + x0 + ',' + y0 + ' H' + (x0 + 24) + ' V' + y1 + ' H' + x1, style: 'fill:none;stroke:var(--s2);stroke-linejoin:round;stroke-width:' + (1 + ma / 55).toFixed(1) + (ma ? '' : ';stroke:var(--c-grid)') }); }
      function box(x, y, w, hh, t, sub, bad) {
        add('rect', { x: x, y: y, width: w, height: hh, rx: 8, style: 'fill:var(--paper2);stroke:' + (bad ? 'var(--hot,#c23b22);stroke-width:2.4' : 'var(--line2,var(--line));stroke-width:1.3') });
        text(x + 10, y + 18, t, 'start', 'fill:var(--ink);font:650 13px var(--font)'); text(x + 10, y + 35, sub);
      }
      function thermo(x, y, t, max) {                                    // 温度计：0 到 200 °C
        add('rect', { x: x, y: y, width: 150, height: 9, rx: 4, style: 'fill:var(--c-grid)' });
        add('rect', { x: x, y: y, width: Math.max(2, 150 * Math.min(t, 200) / 200), height: 9, rx: 4, style: 'fill:' + (t > max ? 'var(--hot,#c23b22)' : t > max - 25 ? 'var(--s4)' : 'var(--s3)') });
        add('line', { x1: x + 150 * max / 200, x2: x + 150 * max / 200, y1: y - 4, y2: y + 13, style: 'stroke:var(--ink);stroke-width:1.6' });
      }
      wire(118, 74, 178, 40, sum['3.3 V']); wire(118, 74, 178, 136, sum['1.2 V']); wire(118, 74, 178, 214, sum['5 V']);
      box(8, 50, 110, 48, 'USB ' + st.vin.toFixed(2) + ' V', usb.toFixed(0) + ' mA', usb > 500);
      box(178, 8, 222, 82, '3.3 V：' + r.package, sum['3.3 V'].toFixed(0) + ' mA，发热 ' + a[0].toFixed(2) + ' W', hot || low); thermo(188, 53, a[1], r.tj); text(188, 79, '结温 ' + a[1].toFixed(0) + ' °C');
      box(178, 104, 222, 82, '1.2 V：SOT-23-5', sum['1.2 V'].toFixed(0) + ' mA，发热 ' + b[0].toFixed(2) + ' W', b[1] > small.tj); thermo(188, 149, b[1], small.tj); text(188, 175, '结温 ' + b[1].toFixed(0) + ' °C');
      box(178, 200, 222, 44, '键盘，直接用 5 V', sum['5 V'].toFixed(0) + ' mA');
      text(8, 276, '竖线：最高结温 125 °C', 'start');
      // 右半边：上电的头几毫秒
      var L = 470, T = 28, W = 350, H = 212, end = run[run.length - 1][0], X = function (t) { return L + W * t / end; }, Y = function (v) { return T + H * (1 - v / 3.6); };
      text(L - 34, 14, '插上以后，电压怎样升起来', 'start', 'fill:var(--ink);font:650 13px var(--font)');
      [0, 1.2, 3.3].forEach(function (v) { add('line', { x1: L, x2: L + W, y1: Y(v), y2: Y(v), style: 'stroke:var(--c-grid)' }); text(L - 6, Y(v) + 4, v + ' V', 'end'); });
      for (var step = end < 4 ? 1 : end < 8 ? 2 : end < 20 ? 5 : 10, at = 0; at < end + 0.06; at += step) text(X(at), T + H + 18, String(at), 'middle');
      text(L + W / 2, T + H + 38, 'ms', 'middle');
      [[1, 'var(--s1)'], [3, 'var(--s2)']].forEach(function (p) { add('path', { d: 'M' + run.filter(function (x, k) { return k % 3 === 0; }).map(function (x) { return X(x[0]).toFixed(1) + ',' + Y(x[p[0]]).toFixed(1); }).join(' L'), style: 'fill:none;stroke-width:2.6;stroke:' + p[1] }); });
      text(L + W - 4, Y(1.2) - 7, '1.2 V', 'end', 'fill:var(--ink)'); text(L + W - 4, Y(3.3) - 7, '芯片的 3.3 V', 'end', 'fill:var(--ink)');
      art.textContent = ''; art.appendChild(g);

      out.textContent = '';
      [['这只稳压器最多送', low ? '手册不保证' : can.toFixed(0) + ' mA', !low && can >= sum['3.3 V']], ['USB 一共', usb.toFixed(0) + ' mA', usb <= 500], ['3.3 V 动身时，1.2 V 到了', first.toFixed(2) + ' V', okOrder], ['3.3 V 每毫秒升', s33 === null ? '还没有升完' : s33.toFixed(s33 < 1 ? 2 : 1) + ' V', okSlope]]
        .forEach(function (x) { out.appendChild(h('div', { class: 'readout' }, [h('small', {}, [x[0]]), h('b', { style: x[2] ? '' : 'color:var(--hot,#c23b22)' }, [x[1]])])); });
      var say = [];
      if (low) say.push('输入只比 3.3 V 高出 ' + (st.vin - 3.3).toFixed(2) + ' V。' + r.package + ' 这一只，手册要高出 ' + want.toFixed(2) + ' V 才保证' + (sum['3.3 V'] < r.drop[0][0] ? '（那是送 ' + r.drop[0][0] + ' mA 的数，更小的电流没有写）' : '') + '：3.3 V 也许会掉下来。');
      else if (hot) say.push('结温过了 125 °C。再往上，稳压器会自己断电，凉下来又接通，板子一会儿活一会儿死。');
      if (usb > 500) say.push('USB 2.0 的插座最多给 500 mA。');
      if (!okOrder) say.push('手册要 1.2 V 先到 0.5 V，3.3 V 才能动身。');
      if (!okSlope) say.push(s33 !== null && s33 > 10 ? '3.3 V 升得太快，手册的上限是每毫秒 10 V。' : '3.3 V 升得太慢，手册的下限是每毫秒 0.6 V。');
      note.textContent = say.join('') || '供得起，' + (a[1] > r.tj - 25 ? '可是结温离 ' + r.tj + ' °C 只剩 ' + (r.tj - a[1]).toFixed(0) + ' 度了；' : '不烫，') + '次序和快慢都合手册的要求。';
    }
    draw();
  };
  window.LAB_WIDGETS.schematic_power.model = { heat: heat, carry: carry, drop: drop, startup: startup, slope: slope, before: before };
})();

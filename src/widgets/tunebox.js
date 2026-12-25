// 音乐盒：仿真里录下了声音脚的每一次翻转，这里照着它发声、画图。没有另外合成任何东西。
// 数据是页面里 id="tunebox-data" 的 JSON，时间的单位是时钟周期：
//   a    声音脚隔多久翻转一次，写成 [间隔, 连着几次]，从 0 电平开始    led  灯在每一小段（step 个周期）里亮着的比例，0 – 100
(function () {
  var KEYS = [['C4', 261.63], ['D4', 293.66], ['E4', 329.63], ['F4', 349.23], ['G4', 392.0], ['A4', 440.0]];
  function flips(a) { var out = [], t = 0; a.forEach(function (p) { for (var k = 0; k < p[1]; k++) out.push(t += p[0]); }); return out; }
  // 分成一个一个的音：安静超过 8 ms 就算断开。频率 = 翻转的次数 ÷ 2 ÷ 时间；最后一次翻转不算，音被掐断时它来得早
  function notes(f, hz) {
    var out = [], cur = [];
    f.concat([Infinity]).forEach(function (t) {
      if (cur.length && t - cur[cur.length - 1] > hz / 125) {
        var a = cur[0], b = cur[cur.length - 1], n = cur.length - 2, half = (cur[n] - a) / n, fr = hz / 2 / half, key = KEYS[0];
        KEYS.forEach(function (k) { if (Math.abs(Math.log(fr / k[1])) < Math.abs(Math.log(fr / key[1]))) key = k; });
        out.push({ a: a, b: b, half: half, f: fr, key: key }); cur = [];
      }
      cur.push(t);
    });
    return out;
  }
  // 每个采样点取这一小段里的平均值，再去掉直流：和 tools/gds_tt.py wav 一样的算法
  function samples(f, end, hz, rate, out) {
    var step = hz / rate, k = 0, v = 0, dc = 0;
    for (var i = 0; i < out.length; i++) {
      var at = i * step, b = at + step, high = 0;
      while (k < f.length && f[k] < b) { high += (f[k] - at) * v; at = f[k++]; v = 1 - v; }
      high += (b - at) * v; high /= step; dc += (high - dc) * 0.002;
      out[i] = Math.max(-1, Math.min(1, high - dc)) * 0.27;
    }
    return out;
  }

  window.LAB_WIDGETS = window.LAB_WIDGETS || {};
  window.LAB_WIDGETS.tunebox = function (el) {
    var h = LAB.h, NS = 'http://www.w3.org/2000/svg', D = JSON.parse(document.getElementById('tunebox-data').textContent);
    var f = flips(D.a), ns = notes(f, D.hz), sec = D.end / D.hz, now = 0, ctx = null, src = null, t0 = 0, buf = null, WIN = 0.02;
    function node(tag, at, text) { var e = document.createElementNS(NS, tag); for (var k in at) e.setAttribute(k, at[k]); if (text != null) e.textContent = text; return e; }
    var svg = node('svg', { viewBox: '0 0 800 236', width: '100%', role: 'img', 'aria-label': '上面是十几个音，高低和长短；下面是引脚此刻的波形；右边是灯' });
    var X = function (t) { return 40 + t / sec * 650; }, Y = function (k) { return 118 - KEYS.indexOf(k) * 20; };
    KEYS.forEach(function (k) {
      svg.appendChild(node('line', { x1: 40, x2: 690, y1: Y(k) + 8, y2: Y(k) + 8, class: 's-line', 'stroke-width': 1 }));
      svg.appendChild(node('text', { x: 32, y: Y(k) + 12, class: 'f-ink2', 'text-anchor': 'end', 'font-size': 12 }, k[0]));
    });
    var bars = ns.map(function (n) {
      var r = node('rect', { x: X(n.a / D.hz), y: Y(n.key), width: Math.max(2, X(n.b / D.hz) - X(n.a / D.hz)), height: 16, rx: 3, class: 'b-data', opacity: .55 });
      svg.appendChild(r);
      if (n.b - n.a > D.hz * .15) svg.appendChild(node('text', { x: (X(n.a / D.hz) + X(n.b / D.hz)) / 2, y: Y(n.key) - 4, class: 'f-ink2', 'text-anchor': 'middle', 'font-size': 11 }, n.f.toFixed(0)));
      return r;
    });
    var cur = node('line', { y1: 4, y2: 140, class: 's-hot', 'stroke-width': 1.6 }), wave = node('path', { fill: 'none', class: 's-data', 'stroke-width': 1.8 });
    var lamp = node('circle', { cx: 745, cy: 56, r: 24, class: 'b-gold' }), lampv = node('text', { x: 745, y: 104, class: 'f-ink', 'text-anchor': 'middle', 'font-size': 13 });
    svg.appendChild(cur);
    svg.appendChild(node('circle', { cx: 745, cy: 56, r: 24, fill: 'none', class: 's-gold', 'stroke-width': 1.5 })); svg.appendChild(lamp); svg.appendChild(lampv);
    svg.appendChild(node('text', { x: 40, y: 166, class: 'f-ink2', 'font-size': 12 }, '引脚 uio_out[7]，这 20 毫秒'));
    svg.appendChild(wave);
    svg.appendChild(node('line', { x1: 365, x2: 365, y1: 174, y2: 230, class: 's-hot', 'stroke-width': 1.2, 'stroke-dasharray': '3 3' }));

    var btn = h('button', { type: 'button', onclick: function () { if (src) stop(); else play(); } }, ['播放']);
    var bar = h('input', { type: 'range', min: 0, max: sec, step: 0.001, value: 0, 'aria-label': '时刻', style: 'width:360px', oninput: function () { var on = !!src; stop(); now = +bar.value; if (on) play(); draw(); } });
    var note = h('div', { class: 'wnote', 'aria-live': 'polite', style: 'min-height:3.2em' });
    el.appendChild(h('div', { class: 'wrow' }, [h('div', { class: 'seg' }, [btn]), h('label', { style: 'display:inline-flex;gap:8px;align-items:center;font:600 13.5px var(--font);color:var(--ink2)' }, ['时刻', bar])]));
    el.appendChild(svg); el.appendChild(note);

    function play() {
      var AC = window.AudioContext || window.webkitAudioContext;
      if (!AC) { note.textContent = '这个浏览器放不了声音，图还是能看。'; return; }
      ctx = ctx || new AC(); if (ctx.resume) ctx.resume();
      if (!buf) { buf = ctx.createBuffer(1, Math.floor(sec * ctx.sampleRate), ctx.sampleRate); samples(f, D.end, D.hz, ctx.sampleRate, buf.getChannelData(0)); }
      if (now >= sec - 0.02) now = 0;
      src = ctx.createBufferSource(); src.buffer = buf; src.connect(ctx.destination); src.start(0, now); t0 = ctx.currentTime - now;
      var mine = src; src.onended = function () { if (src === mine) { stop(); now = 0; draw(); } };
      btn.textContent = '停'; tick();
    }
    function stop() { if (src) { var s = src; src = null; try { s.stop(); } catch (e) { /* 已经放完了 */ } } btn.textContent = '播放'; }
    function tick() { if (!src) return; now = Math.min(sec, Math.max(0, ctx.currentTime - t0)); draw(); requestAnimationFrame(tick); }
    function draw() {
      bar.value = now; cur.setAttribute('x1', X(now)); cur.setAttribute('x2', X(now));
      var c = now * D.hz, on = -1;
      ns.forEach(function (n, k) { var x = c >= n.a && c <= n.b; if (x) on = k; bars[k].setAttribute('opacity', x ? 1 : .55); });
      var a = c - WIN / 2 * D.hz, b = c + WIN / 2 * D.hz, k = 0, x2 = function (t) { return 40 + (t - a) / (b - a) * 650; };
      while (k < f.length && f[k] <= a) k++;
      var v = k % 2, y = function (q) { return q ? 180 : 222; }, p = 'M40,' + y(v);
      for (; k < f.length && f[k] < b; k++) { v = 1 - v; p += 'H' + x2(f[k]).toFixed(1) + 'V' + y(v); }
      wave.setAttribute('d', p + 'H690');
      var lit = D.led[Math.min(D.led.length - 1, Math.floor(c / D.step))];
      lamp.setAttribute('opacity', (Math.pow(lit / 100, .6)).toFixed(3)); lampv.textContent = '灯 ' + Math.round(lit) + '%';
      var n = ns[on];
      note.textContent = now.toFixed(3) + ' 秒。' + (n ? '第 ' + (on + 1) + ' 个音：半个周期 ' + (Math.round(n.half * 100) / 100) + ' 个时钟，' + n.f.toFixed(1) + ' Hz；琴上的 ' + n.key[0] + ' 是 ' + n.key[1] + ' Hz，差 '
        + ((n.f / n.key[1] - 1) * 100 >= 0 ? '+' : '−') + Math.abs((n.f / n.key[1] - 1) * 100).toFixed(2) + '%。' : '两个音之间，不出声。');
    }
    if (!window.CSS || matchMedia('(min-width:1px)').matches) { now = 0.1; draw(); }
  };
  window.LAB_WIDGETS.tunebox.model = { flips: flips, notes: notes, samples: samples };
})();

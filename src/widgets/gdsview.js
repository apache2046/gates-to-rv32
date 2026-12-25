// 小小的版图查看器：一层一层开关，放大缩小，指着一根线看它叫什么。
// 数据是页面里 id="gdsview-data" 的那一段 JSON，由 tools/gds_view.py 从最后的 GDS 和 DEF 里取出来：长度的单位是 5 nm。
// 书里的页面和 make view 做出来的单页用的是同一份代码。
(function () {
  // 单元里的一点放到芯片上：o = 0 原样，1 转半圈，2 左右翻，3 上下翻
  function place(o, w, h, x, y) { return [o === 1 || o === 2 ? w - x : x, o === 1 || o === 3 ? h - y : y]; }
  // 比例尺取 1、2、5 开头的整数：不超过 want 的最大一个（微米）
  function nice(want) { var p = Math.pow(10, Math.floor(Math.log(want) / Math.LN10)), m = want / p; return (m >= 5 ? 5 : m >= 2 ? 2 : 1) * p; }

  // 界面上把接触孔、通孔并到它上面那一层里去，免得有十六个开关
  var GROUPS = [['阱', ['nwell']], ['扩散区', ['diff', 'tap']], ['多晶硅', ['poly']], ['局部互连', ['licon', 'li1']], ['金属 1', ['mcon', 'met1']], ['金属 2', ['via', 'met2']],
    ['金属 3', ['via2', 'met3']], ['金属 4', ['via3', 'met4']], ['金属 5', ['via4', 'met5']]];
  var ROLE = { ff: '#338ced', logic: '#a9b5c4', clk: '#e76624', hold: '#00a888', buf: '#d28e05', tie: '#dfe6f0', diode: '#e24d8b', tap: '#7a6bb8', end: '#5d6b80', fill: '#2b3542' };
  var ROLE_ZH = { ff: '触发器', logic: '组合逻辑', clk: '时钟缓冲器', hold: '修 hold 的延迟单元', buf: '流程加的缓冲器', tie: '常数', diode: '天线二极管', tap: '阱接触', end: '行首行尾', fill: '填充' };

  window.LAB_WIDGETS = window.LAB_WIDGETS || {};
  window.LAB_WIDGETS.gdsview = function (el, args) {
    args = args || {};
    var h = LAB.h, D = JSON.parse(document.getElementById(args.data || 'gdsview-data').textContent);
    var H = +args.height || 470, U = D.unit, W = 800, dpr = Math.max(1, window.devicePixelRatio || 1);
    var idx = {}; D.layers.forEach(function (l, k) { idx[l[0]] = k; });
    var on = D.layers.map(function () { return true; });
    var die = D.die, dw = die[2] - die[0], dh = die[3] - die[1];

    // 金属和通孔按层分好：每一段 5 个数（网络、左、下、右、上）
    var wires = D.layers.map(function () { return []; });
    for (var i = 0; i < D.wires.length; i += 6) wires[D.wires[i]].push(D.wires[i + 1], D.wires[i + 2], D.wires[i + 3], D.wires[i + 4], D.wires[i + 5]);

    var cx = 0, cy = 0, s = 1, fit = 1, picked = -1, hover = -1, drag = null, queued = false;       // 画面中心（数据单位）、每单位多少像素
    var cv = h('canvas', { tabindex: 0, role: 'img', 'aria-label': D.name + ' 的版图。方向键移动，加减号缩放，0 看全貌',
      style: 'display:block;width:100%;height:' + H + 'px;border-radius:10px;background:#10151c;cursor:grab;touch-action:none' });
    var g = cv.getContext('2d'), info = h('div', { class: 'wnote', 'aria-live': 'polite', style: 'min-height:3.2em' });

    function X(x) { return W / 2 + (x - cx) * s; }
    function Y(y) { return H / 2 - (y - cy) * s; }
    function reset() { fit = Math.min((W - 24) / dw, (H - 24) / dh); s = fit; cx = die[0] + dw / 2; cy = die[1] + dh / 2; ask(); }
    function zoom(k, px, py) {
      px = px == null ? W / 2 : px; py = py == null ? H / 2 : py;
      var ux = cx + (px - W / 2) / s, uy = cy - (py - H / 2) / s, n = Math.min(Math.max(s * k, fit * 0.8), 2.5);
      cx = ux - (px - W / 2) / n; cy = uy + (py - H / 2) / n; s = n; ask();
    }
    function ask() { if (!queued) { queued = true; requestAnimationFrame(function () { queued = false; draw(); }); } }

    function draw() {
      g.setTransform(dpr, 0, 0, dpr, 0, 0);
      g.fillStyle = '#10151c'; g.fillRect(0, 0, W, H);
      var L = cx - W / 2 / s, R = cx + W / 2 / s, B = cy - H / 2 / s, T = cy + H / 2 / s;
      g.strokeStyle = '#4a5869'; g.lineWidth = 1; g.strokeRect(X(die[0]), Y(die[3]), dw * s, dh * s);
      var seen = [], inside = 544 * s > 46;                 // 一行高 2.72 µm = 544 个单位；够大了才画单元里面
      D.insts.forEach(function (t, k) { var c = D.cells[t[0]]; if (t[1] < R && t[1] + c.w > L && t[2] < T && t[2] + c.h > B) seen.push(k); });
      var low = ['nwell', 'diff', 'poly', 'li1'].some(function (n) { return on[idx[n]]; });
      if (low) seen.forEach(function (k) {                  // 单元的轮廓，按用途上色
        var t = D.insts[k], c = D.cells[t[0]];
        g.globalAlpha = inside ? 0.16 : t[5] === 'fill' ? 0.5 : 0.75; g.fillStyle = ROLE[t[5]] || '#a9b5c4';
        g.fillRect(X(t[1]), Y(t[2] + c.h), Math.max(c.w * s - (inside ? 0 : 0.5), 0.6), Math.max(c.h * s - (inside ? 0 : 0.5), 0.6));
      });
      D.layers.forEach(function (l, k) {
        if (!on[k]) return;
        g.fillStyle = l[2]; g.globalAlpha = k <= idx.nwell ? 0.35 : k < idx.met1 ? 0.8 : 0.62;
        g.beginPath();
        if (inside) seen.forEach(function (n) {
          var t = D.insts[n], c = D.cells[t[0]], ps = c.p[k];
          if (ps) ps.forEach(function (p) {
            for (var j = 0; j < p.length; j += 2) { var q = place(t[3], c.w, c.h, p[j], p[j + 1]), x = X(t[1] + q[0]), y = Y(t[2] + q[1]); if (j) g.lineTo(x, y); else g.moveTo(x, y); }
            g.closePath();
          });
        });
        var a = wires[k];
        for (var j = 0; j < a.length; j += 5) if (a[j + 1] < R && a[j + 3] > L && a[j + 2] < T && a[j + 4] > B)
          g.rect(X(a[j + 1]), Y(a[j + 4]), Math.max((a[j + 3] - a[j + 1]) * s, 0.7), Math.max((a[j + 4] - a[j + 2]) * s, 0.7));
        g.fill('nonzero');
      });
      g.globalAlpha = 1;
      var net = picked >= 0 ? picked : hover;
      if (net >= 0) {                                       // 选中的网络：所有层上的每一段都描出来
        g.fillStyle = '#fff3c4'; g.beginPath();
        wires.forEach(function (a) { for (var j = 0; j < a.length; j += 5) if (a[j] === net) g.rect(X(a[j + 1]) - 0.5, Y(a[j + 4]) - 0.5, (a[j + 3] - a[j + 1]) * s + 1, (a[j + 4] - a[j + 2]) * s + 1); });
        g.globalAlpha = 0.85; g.fill(); g.globalAlpha = 1;
      }
      if (low) {                                            // 名字写得下才写
        g.font = '12px "PingFang SC","Noto Sans SC",Arial,sans-serif'; g.textAlign = 'center'; g.textBaseline = 'middle';
        seen.forEach(function (k) {
          var t = D.insts[k], c = D.cells[t[0]];
          if (t[5] === 'fill' || c.h * s < 16 || g.measureText(c.n).width > c.w * s - 6) return;
          var x = X(t[1] + c.w / 2), y = Y(t[2] + c.h / 2);
          g.lineWidth = 3; g.strokeStyle = 'rgba(16,21,28,.85)'; g.strokeText(c.n, x, y); g.fillStyle = '#e6ebf2'; g.fillText(c.n, x, y);
        });
      }
      var um = nice(130 / s * U), px = um / U * s;          // 比例尺
      g.fillStyle = 'rgba(16,21,28,.8)'; g.fillRect(10, H - 42, px + 20, 34);
      g.strokeStyle = '#dfe6f0'; g.lineWidth = 2; g.beginPath(); g.moveTo(20, H - 21); g.lineTo(20, H - 16); g.lineTo(20 + px, H - 16); g.lineTo(20 + px, H - 21); g.stroke();
      g.fillStyle = '#dfe6f0'; g.font = '12px Arial,sans-serif'; g.textAlign = 'center'; g.textBaseline = 'alphabetic';
      g.fillText(um >= 1 ? um + ' µm' : Math.round(um * 1000) + ' nm', 20 + px / 2, H - 25);
    }

    // 指着哪里：先从最上面的一层金属往下找，再看是哪个单元
    function at(x, y) {
      for (var k = D.layers.length - 1; k >= idx.met1; k--) {
        if (!on[k]) continue;
        var a = wires[k];
        for (var j = 0; j < a.length; j += 5) if (x >= a[j + 1] && x <= a[j + 3] && y >= a[j + 2] && y <= a[j + 4]) return { net: a[j], layer: k, cell: under(x, y) };
      }
      return { net: -1, layer: -1, cell: under(x, y) };
    }
    function under(x, y) {
      for (var k = 0; k < D.insts.length; k++) { var t = D.insts[k], c = D.cells[t[0]]; if (x >= t[1] && x <= t[1] + c.w && y >= t[2] && y <= t[2] + c.h) return k; }
      return -1;
    }
    function tell(x, y, r) {
      var w = ['x = ' + ((x - die[0]) * U).toFixed(2) + ' µm，y = ' + ((y - die[1]) * U).toFixed(2) + ' µm'];
      if (r.net >= 0) w.push(D.layers[r.layer][1] + '，' + (r.net < D.power ? '电源网络 ' : '网络 ') + D.nets[r.net]);
      if (r.cell >= 0) { var t = D.insts[r.cell]; w.push('下面的单元 ' + D.cells[t[0]].n + '（' + (ROLE_ZH[t[5]] || t[5]) + '），名字 ' + t[4]); }
      info.textContent = w.join('；') + '。' + (picked >= 0 ? '点亮的是 ' + D.nets[picked] + '，点空白处取消。' : r.net >= 0 ? '点一下，把整条网络点亮。' : '');
    }
    function pos(e) { var b = cv.getBoundingClientRect(); return [(e.clientX - b.left) * W / b.width, (e.clientY - b.top) * H / b.height]; }
    cv.addEventListener('pointerdown', function (e) { var p = pos(e); drag = [p[0], p[1], cx, cy, false]; cv.setPointerCapture(e.pointerId); cv.style.cursor = 'grabbing'; });
    cv.addEventListener('pointermove', function (e) {
      var p = pos(e);
      if (drag) { if (Math.abs(p[0] - drag[0]) + Math.abs(p[1] - drag[1]) > 4) drag[4] = true; if (drag[4]) { cx = drag[2] - (p[0] - drag[0]) / s; cy = drag[3] + (p[1] - drag[1]) / s; ask(); } return; }
      var x = cx + (p[0] - W / 2) / s, y = cy - (p[1] - H / 2) / s, r = at(x, y);
      if (r.net !== hover) { hover = r.net; if (picked < 0) ask(); }
      tell(x, y, r);
    });
    cv.addEventListener('pointerup', function (e) {
      var p = pos(e), moved = drag && drag[4]; drag = null; cv.style.cursor = 'grab';
      if (moved) return;
      var x = cx + (p[0] - W / 2) / s, y = cy - (p[1] - H / 2) / s, r = at(x, y);
      picked = r.net; tell(x, y, r); ask();
    });
    cv.addEventListener('pointerleave', function () { if (hover >= 0) { hover = -1; if (picked < 0) ask(); } });
    // 滚轮：点过这张图（它有了焦点）才用来缩放，平时照常滚动页面
    cv.addEventListener('wheel', function (e) { if (args.wheel === 'always' || document.activeElement === cv || e.ctrlKey || e.metaKey) { e.preventDefault(); var p = pos(e); zoom(Math.pow(1.0018, -e.deltaY), p[0], p[1]); } }, { passive: false });
    cv.addEventListener('keydown', function (e) {
      var k = e.key, step = 80 / s;
      if (k === 'ArrowLeft') cx -= step; else if (k === 'ArrowRight') cx += step; else if (k === 'ArrowUp') cy += step; else if (k === 'ArrowDown') cy -= step;
      else if (k === '+' || k === '=') zoom(1.5); else if (k === '-') zoom(1 / 1.5); else if (k === '0') reset(); else return;
      e.preventDefault(); ask();
    });

    // 按钮
    var chips = GROUPS.map(function (gr) {
      var ks = gr[1].map(function (n) { return idx[n]; }), color = D.layers[ks[ks.length - 1]][2];
      var b = h('button', { type: 'button', 'aria-pressed': 'true', onclick: function () { var v = !on[ks[ks.length - 1]]; ks.forEach(function (k) { on[k] = v; }); sync(); } },
        [h('span', { style: 'display:inline-block;width:10px;height:10px;border-radius:2px;margin-right:5px;background:' + color }), gr[0]]);
      b.ks = ks; return b;
    });
    function sync() { chips.forEach(function (b) { var v = on[b.ks[b.ks.length - 1]]; b.className = v ? 'on' : ''; b.setAttribute('aria-pressed', v); b.style.opacity = v ? 1 : 0.55; }); ask(); }
    function show(names) { on = D.layers.map(function (l) { return !names || names.indexOf(l[0]) >= 0; }); sync(); }
    function btn(t, f) { return h('button', { type: 'button', onclick: f }, [t]); }
    function find(rx) { for (var k = 0; k < D.insts.length; k++) if (rx.test(D.cells[D.insts[k][0]].n)) return k; return -1; }
    function go(k, px) { if (k < 0) return; var t = D.insts[k], c = D.cells[t[0]]; cx = t[1] + c.w / 2; cy = t[2] + c.h / 2; s = Math.min(px / c.w, (H - 60) / c.h, 2.5); ask(); }
    var DEVICE = ['nwell', 'diff', 'tap', 'poly', 'licon', 'li1'];
    el.appendChild(h('div', { class: 'wrow' }, [
      h('div', { class: 'seg', role: 'group', 'aria-label': '缩放' }, [btn('放大', function () { zoom(1.6); }), btn('缩小', function () { zoom(1 / 1.6); }), btn('全貌', reset)]),
      h('div', { class: 'seg', role: 'group', 'aria-label': '只看一部分' }, [btn('全部的层', function () { show(null); }), btn('只看晶体管', function () { show(DEVICE); }),
        btn('只看金属', function () { show(D.layers.map(function (l) { return l[0]; }).filter(function (n) { return DEVICE.indexOf(n) < 0; })); })]),
      h('div', { class: 'seg', role: 'group', 'aria-label': '带我去看' }, [btn('一个与非门', function () { go(find(/^nand2_/), 260); }), btn('一个触发器', function () { go(find(/^e?df/), 620); })])]));
    el.appendChild(h('div', { class: 'wrow' }, [h('div', { class: 'seg', role: 'group', 'aria-label': '每一层的开关', style: 'flex-wrap:wrap' }, chips)]));
    el.appendChild(cv); el.appendChild(info);
    info.textContent = '拖动可以移动，点过这张图以后可以用滚轮缩放。指着一根线，看它在哪一层、属于哪个网络。';
    function size() { var w = cv.clientWidth || el.clientWidth || 800; if (Math.abs(w - W) > 1 || !cv.width) { W = w; cv.width = Math.round(W * dpr); cv.height = Math.round(H * dpr); reset(); } }
    if (window.ResizeObserver) new ResizeObserver(size).observe(cv); else window.addEventListener('resize', size);
    sync(); size(); if (!cv.width || cv.width === 300) { cv.width = Math.round(W * dpr); cv.height = Math.round(H * dpr); reset(); }
  };
  window.LAB_WIDGETS.gdsview.model = { place: place, nice: nice };
})();

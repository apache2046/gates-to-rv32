// 测试台：桌上一块有一处毛病的板子，一台限流的电源，一只万用表。点板子上的焊盘就是把表笔放上去，读数是当场解电路算出来的。
// 算法在 bringup_lib.js；板子、毛病、芯片的数来自页面里压缩过的数据（pcb/bringup/webdata.py）。
(function () {
  'use strict';
  var KEYS = { count4: [['SW1', '按一下 SW1（计数）', 0], ['SW2', '按住 SW2（清零）', 1]], g1: [['SW6', '按住 SW6（复位）', 1]] };
  function ohms(r) { return r === null ? 'OL' : r >= 999500 ? (r / 1e6).toFixed(r < 1e7 ? 2 : r < 1e8 ? 1 : 0) + ' MΩ' : r >= 999.5 ? (r / 1e3).toFixed(r < 1e4 ? 2 : r < 1e5 ? 1 : 0) + ' kΩ' : r.toFixed(1) + ' Ω'; }
  function volts(v) { return (Math.abs(v) > 5e-4 ? v : 0).toFixed(3) + ' V'; }
  window.LAB_WIDGETS = window.LAB_WIDGETS || {};
  window.LAB_WIDGETS.bringup_bench = function (el, args) {
    var h = LAB.h, L = window.BRINGUP, d = null, board = null, t = null, good = null, st = { name: (args && args.board) || 'count4', n: 1, mode: 'V', feed: 'off', hand: 'red', red: '', black: 'GND', ref: true, z: 1, x: 0, y: 0, held: {}, tries: 0 }, log = [], busy = false;
    var stage = h('div', { style: 'position:relative;border-radius:8px;overflow:hidden;line-height:0' }), out = h('div', { class: 'readouts' }), note = h('div', { class: 'wnote', 'aria-live': 'polite', style: 'min-height:2.9em' }), list = h('div', { class: 'wnote', style: 'font-family:var(--mono);font-size:12.5px;white-space:pre-wrap;line-height:1.6' });
    function seg(label, items, get, set) {
      var box = h('span', { class: 'seg', role: 'group', 'aria-label': label });
      box.show = function () { var its = typeof items === 'function' ? items() : items; box.textContent = ''; its.forEach(function (x) { var on = get() === x[0]; box.appendChild(h('button', { type: 'button', 'class': on ? 'on' : '', 'aria-pressed': on, onclick: function () { set(x[0]); } }, [x[1]])); }); };
      return box;
    }
    var boards = seg('哪一块板', [['count4', '小板，20 个零件'], ['g1', 'G1，150 个零件']], function () { return st.name; }, function (v) { st.name = v; begin(); }),
      modes = seg('表的挡位', [['V', '直流电压'], ['R', '电阻'], ['D', '二极管']], function () { return st.mode; }, function (v) { st.mode = v; controls(); measure(); }),
      feeds = seg('怎样供电', function () { return st.name === 'g1' ? [['off', '断电'], ['on', '电源夹'], ['usb', '插电脑']] : [['off', '断电'], ['on', '通电']]; }, function () { return st.feed; }, function (v) { st.feed = v; st.held = {}; supply(); }),
      hands = seg('移哪一支表笔', [['red', '红表笔'], ['black', '黑表笔']], function () { return st.hand; }, function (v) { st.hand = v; controls(); });
    var number = h('select', { 'aria-label': '几号板', onchange: function () { st.n = +number.value; fresh(); } }), again = h('button', { type: 'button', class: 'b', onclick: function () { st.n = 11 + (st.n * 7 + 5) % 30; fresh(); } }, ['换一块']);
    var name = h('input', { type: 'text', size: 9, 'aria-label': '点的名字，比如 U2.16', placeholder: 'U2.16', onkeydown: function (e) { if (e.key === 'Enter') go(); } }), put = h('button', { type: 'button', class: 'b', onclick: go }, ['放上去']), flip = h('button', { type: 'button', class: 'b', onclick: other }, ['脚 ↔ 焊盘']);
    var keys = h('span', { class: 'wrow', style: 'gap:6px;margin:0' }), ref = h('input', { type: 'checkbox', onchange: function () { st.ref = ref.checked; tell(); } });
    var part = h('select', { 'aria-label': '哪个零件', onchange: function () { var q = d && centre(part.value); if (q && st.name === 'g1') { zoom(5, q[0], q[1]); } } }), lens = h('button', { type: 'button', class: 'b', onclick: look }, ['用放大镜看它']), claim = h('button', { type: 'button', class: 'b primary', onclick: guess }, ['就是它']), give = h('button', { type: 'button', class: 'b', onclick: function () { if (d) say(st.n ? '答案：' + sick().say + '。' : '0 号板没有毛病。'); } }, ['看答案']);
    ref.checked = true;
    el.appendChild(h('div', { class: 'wrow' }, [boards, h('label', {}, ['几号板', number]), again]));
    el.appendChild(h('div', { class: 'wrow' }, [h('label', {}, ['电源', feeds]), h('label', {}, ['万用表', modes]), keys]));
    el.appendChild(stage); el.appendChild(out);
    el.appendChild(h('div', { class: 'wrow' }, [h('label', {}, ['点一下板子，移', hands]), h('label', {}, ['或者写名字', name]), put, flip, h('label', {}, [ref, '印上好板子的读数'])]));
    el.appendChild(h('div', { class: 'wrow' }, [h('label', {}, ['毛病在', part]), lens, claim, give]));
    el.appendChild(note); el.appendChild(list);

    function sick() { return d.faults[d.numbered[st.n - 1]]; }
    function fault() { if (!st.n) return {}; var f = sick(), o = {}, k; for (k in f) if (k !== 'part' && k !== 'eye' && k !== 'say') o[k] = f[k]; return o; }
    function say(s) { note.textContent = s; }
    function begin() {
      d = null; say('正在解开数据……'); boards.show();
      Promise.all([L.load('models'), L.load(st.name)]).then(function (x) {
        if (x[1].name !== st.name) return;
        L.use(x[0]); d = x[1]; board = new L.Board(d); st.z = 1; st.x = d.size[0] / 2; st.y = d.size[1] / 2;
        number.textContent = ''; for (var n = 0; n <= d.numbered.length; n++) number.appendChild(h('option', { value: n }, [n ? n + ' 号' : '0 号，好的']));
        part.textContent = ''; board.order.filter(function (r) { return !/^(TP|H)\d/.test(r); }).sort(function (a, b) { return a.localeCompare(b, 'en', { numeric: true }); }).forEach(function (r) { part.appendChild(h('option', { value: r }, [r + (board.parts[r].value ? '（' + board.parts[r].value + '）' : '')])); });
        if (st.n > d.numbered.length) st.n = 1;
        draw(); fresh();
      }, function () { say(L.OLD); });
    }
    function fresh() {                                                // 换了一块板：从断电开始
      if (!d) return;
      number.value = st.n; st.feed = 'off'; st.held = {}; st.tries = 0; st.red = ''; st.black = 'GND'; log = []; list.textContent = '';
      make(); controls(); marks(); tell();
      say(st.n ? st.n + ' 号板有一处毛病，还没有通电。先量电源对地的电阻（写 +3V3，放上去），再通电。' : '0 号是好的板子，拿它熟悉一下每一处该是多少。');
    }
    function make() { var o = { usb: st.feed === 'usb' }; t = new L.Bench(board, fault(), o); good = new L.Bench(board, null, o); }
    function both(f) { try { f(t); f(good); } catch (e) { say('这一步没有算出来，换一个做法。'); } }
    function supply() { if (!d) return; make(); if (st.feed !== 'off') both(function (b) { b.on(); }); controls(); marks(); measure(); if (st.feed !== 'off' && t.current > 0.995 * t.limit) say('电源到限流了：板上有短路，或者有东西装反了。'); }
    function controls() {
      [boards, modes, feeds, hands].forEach(function (s) { s.show(); });
      keys.textContent = '';
      KEYS[st.name].forEach(function (k) {
        var on = !!st.held[k[0]];
        keys.appendChild(h('button', { type: 'button', class: 'b', 'aria-pressed': k[2] ? on : null, style: on ? 'outline:2px solid var(--s2)' : '', onclick: function () {
          if (!d) return;
          if (k[2]) { if (on) delete st.held[k[0]]; else st.held[k[0]] = 1; both(function (b) { b.press(k[0], !on); }); } else both(function (b) { b.press(k[0]).press(k[0], false); });
          controls(); marks(); tell();
        } }, [k[1]]));
      });
      if (st.name === 'g1' && st.feed === 'usb') keys.appendChild(h('button', { type: 'button', class: 'b', onclick: burn }, ['烧写 flash']));
    }
    function burn() {
      function run(b) { if (!b.flash_id()) return b.seen() ? 'flash 没有回答' : '电脑没有看见 USB 设备'; b.flash = true; b.done = b.boots(); b.settle(); return 'flash 答 ef 40 18，烧好了，松开复位以后 DONE 灯' + ['不亮', '很暗', '亮'][b.lit('D3')]; }
      var a = run(t), c = run(good); st.tries++; note_down('烧写', a, c); marks(); tell(); say(a + '。');
    }
    // ───────── 量 ─────────
    function read(b) {
      if (st.mode === 'V') return volts(b.volt(st.red, st.black));
      if (b.powered) return '先断电';
      if (st.mode === 'R') return ohms(b.ohm(st.red, st.black));
      var v = b.diode(st.red, st.black); return v === null ? 'OL' : volts(v);
    }
    function place(p) { var pad = /\.\w*p$/.test(p), q = pad ? p.slice(0, -1) : p; return q.indexOf('.') < 0 ? '网络 ' + q + ' 上' : ' ' + q + (pad ? ' 脚底下的焊盘上' : ' 的脚上') + (board.net(q) ? '，网络 ' + board.net(q) : ''); }
    function known(p) { return p && t.node(p) !== undefined; }
    function measure() {
      if (!d || !known(st.red) || !known(st.black)) { tell(); return; }
      var a, c; try { a = read(t); c = read(good); } catch (e) { say('这一步没有算出来，换一个点。'); return; }
      st.now = [a, c];
      if (a === '先断电') { say('通着电不能量电阻：读数是乱的，还可能弄坏表。先断电。'); tell(); return; }
      st.tries++; note_down({ V: '电压 ', R: '电阻 ', D: '二极管 ' }[st.mode] + st.red + (st.black === 'GND' ? '' : ' 对 ' + st.black), a, c);
      say('红表笔点在' + place(st.red) + (st.black === 'GND' ? '' : '，黑表笔点在' + place(st.black)) + (st.mode === 'V' && !t.powered ? '。还没有通电，哪里都是 0。' : '。')); tell();
    }
    function note_down(what, a, c) { log.unshift(st.tries + '. ' + what + '：' + a + (st.ref && st.n ? '　好板子 ' + c + (a === c ? '' : '　← 不一样') : '')); log.length = Math.min(log.length, 7); list.textContent = log.join('\n'); }
    function tell() {
      if (!d) return;
      out.textContent = '';
      var mA = function (b) { return (1000 * b.amps()).toFixed(1) + ' mA'; }, limited = t.powered && t.current > 0.995 * t.limit;
      [['万用表', known(st.red) && st.now ? st.now[0] : '– – –', known(st.red) && st.now && st.ref && st.n ? '好板子 ' + st.now[1] : ''], ['红表笔', st.red || '还没有放', ''], ['黑表笔', st.black, ''],
        ['电源送出', t.powered ? mA(t) : '断电', limited ? '到限流了' : t.powered && st.ref && st.n ? '好板子 ' + mA(good) : ''], ['量了', st.tries + ' 次', '']].forEach(function (x) {
        out.appendChild(h('div', { class: 'readout' }, [h('small', {}, [x[0]]), h('b', { style: x[2] && x[0] !== '量了' && x[2].indexOf(x[1]) < 0 ? 'color:var(--hot,#c23b22)' : '' }, [x[1]]), x[2] ? h('small', {}, [x[2]]) : null]));
      });
    }
    function go() {
      if (!d) return;
      var q = name.value.trim(), m; q = Object.keys(board.nets).filter(function (n) { return n.toLowerCase() === q.toLowerCase(); })[0] || q.replace(/^[a-z]+/, function (s) { return s.toUpperCase(); });
      if (!known(q)) { say('没有“' + name.value + '”这个点。写 U2.16、R4.1 这样的脚，或者 +3V3、GND、CLK 这样的网络。'); return; }
      st[st.hand] = q; m = where(q); if (m && st.name === 'g1') zoom(5, m[0], m[1]); marks(); measure();
    }
    function other() {                                               // 表笔从脚挪到它底下的焊盘，再挪回来
      var q = st[st.hand]; if (!d) return;
      if (q.indexOf('.') < 0) { say('先把表笔放到一只脚上。'); return; }
      st[st.hand] = /p$/.test(q) ? q.slice(0, -1) : q + 'p'; marks(); measure();
    }
    function mine(r) { var f = sick(), p = f['short'] || []; return f.part === r || p.some(function (e) { return e.some(function (q) { return q.split('.')[0] === r; }); }); }
    function look() { if (!d) return; st.tries++; var r = part.value; say(st.n && sick().eye && mine(r) ? '放大镜底下看见了：' + sick().say + '。' : r + ' 看上去没有毛病。脚底下虚焊，芯片里面坏了，放大镜是看不见的。'); tell(); }
    function guess() { if (!d) return; var r = part.value; say(!st.n ? '0 号板没有毛病。' : mine(r) ? '对了：' + sick().say + '。一共量了 ' + st.tries + ' 次。' : '不是 ' + r + '。'); }

    // ───────── 板子的图：单位是百分之一毫米 ─────────
    var pic = null, over = null;
    function draw() {
      var W = d.size[0] * 100, H = d.size[1] * 100, inner = d.svg.replace(/^<svg[^>]*>/, '').replace(/<\/svg>\s*$/, '');
      stage.textContent = '';
      pic = h('svg', { viewBox: '0 0 ' + W + ' ' + H, width: W, height: H, role: 'img', 'aria-label': '电路板正面，点一只焊盘就是把表笔放上去', style: 'display:block;width:100%;height:auto;cursor:crosshair;touch-action:manipulation' });
      var g = h('g', {}); g.innerHTML = inner; pic.appendChild(g);
      over = h('g', {}); pic.appendChild(over); pic.addEventListener('click', click); stage.appendChild(pic);
      stage.appendChild(h('div', { style: 'position:absolute;right:8px;top:8px;display:flex;gap:6px;line-height:normal' }, [['＋', '放大', 2], ['－', '缩小', 0.5], ['整块', '看整块板', 0]].map(function (b) { return h('button', { type: 'button', class: 'b', 'aria-label': b[1], style: 'background:var(--paper)', onclick: function () { zoom(b[2] ? st.z * b[2] : 1, st.x, st.y); } }, [b[0]]); })));
      zoom(1, st.x, st.y);
    }
    function zoom(z, x, y) {
      if (!d) return;
      var W = d.size[0], H = d.size[1]; st.z = Math.min(Math.max(z, 1), 12);
      var w = W / st.z, hh = H / st.z; st.x = Math.min(Math.max(x, w / 2), W - w / 2); st.y = Math.min(Math.max(y, hh / 2), H - hh / 2);
      pic.setAttribute('viewBox', [(st.x - w / 2) * 100, (st.y - hh / 2) * 100, w * 100, hh * 100].map(function (v) { return v.toFixed(0); }).join(' ')); marks();
    }
    function where(p) {                                               // 一个点画在哪里：脚就是它的焊盘；网络取它的第一个焊盘
      var q = p.replace(/p$/, '').split('.'), hit = d.pads.filter(function (e) { return e[0] === q[0] && e[1] === q[1]; })[0];
      if (!hit && board.nets[p]) { q = board.nets[p].map(function (x) { return x.split('.'); }); q = q.filter(function (x) { return /^(TP|J)/.test(x[0]); })[0] || q[0]; hit = d.pads.filter(function (e) { return e[0] === q[0] && e[1] === q[1]; })[0]; }
      return hit ? [hit[2], hit[3]] : null;
    }
    function centre(r) { var p = d.pads.filter(function (e) { return e[0] === r; }), n = p.length; return n ? [p.reduce(function (s, e) { return s + e[2]; }, 0) / n, p.reduce(function (s, e) { return s + e[3]; }, 0) / n] : null; }
    function click(e) {
      if (!d || busy) return;
      var b = pic.getBoundingClientRect(), px = d.size[0] / st.z / (b.width || 1), x = st.x - d.size[0] / st.z / 2 + (e.clientX - b.left) * px, y = st.y - d.size[1] / st.z / 2 + (e.clientY - b.top) * px, best = null, far = 9e9;
      d.pads.forEach(function (p) { var dx = Math.max(Math.abs(x - p[2]) - p[4] / 2, 0), dy = Math.max(Math.abs(y - p[3]) - p[5] / 2, 0), r = Math.hypot(dx, dy) + 1e-3 * Math.hypot(x - p[2], y - p[3]); if (r < far) { far = r; best = p; } });
      if (!best || far > 9 * px) { if (st.z > 1) zoom(st.z, x, y); return; }
      if (Math.min(best[4], best[5]) / px < 7 && st.z < 6) { zoom(st.z < 2 ? 4 : 8, x, y); say('放大了。焊盘够大以后，再点一下你要的那只脚。'); return; }
      var pin = best[0] + '.' + best[1]; if (!known(pin)) { say(pin + ' 是空着的脚，哪里也不接。'); return; }
      st[st.hand] = pin; marks(); measure();
    }
    function marks() {
      if (!over || !t || !d) return;
      over.textContent = '';
      var k = 1 / st.z, W = d.size[0];
      d.leds.forEach(function (r) { var c = centre(r), on = t.lit(r); if (c && on) over.appendChild(h('circle', { cx: c[0] * 100, cy: c[1] * 100, r: 120, fill: '#8dff5a', 'fill-opacity': on === 2 ? 0.75 : 0.3 })); });
      [['black', '#101418', '#ffffff'], ['red', '#e0322b', '#ffffff']].forEach(function (p) {
        var q = st[p[0]] && where(st[p[0]]); if (!q) return;
        var u = W * k, x = q[0] * 100, y = q[1] * 100, r = u * 0.9;
        over.appendChild(h('path', { d: 'M' + x + ' ' + y + 'l' + 3.2 * r + ' ' + -5 * r + 'l' + 1.6 * r + ' ' + 1.0 * r + 'z', fill: p[1], stroke: p[2], 'stroke-width': u * 0.16 }));
        over.appendChild(h('circle', { cx: x, cy: y, r: r * 0.8, fill: 'none', stroke: p[1], 'stroke-width': u * 0.34 }));
      });
    }
    begin();
  };
})();

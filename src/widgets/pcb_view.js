// 真的板子，一层一层看：数据是 pcb/basics 从送去工厂的 Gerber 和钻孔文件里读出来的。
// 点一下铜，和它连着的铜、过孔、焊盘都亮起来；连着哪些引脚，是当场从图上找出来的，不是查表。
(function () {
  'use strict';
  var P = window.PCB, NAME = { 'Copper,L1,Top': '正面铜', 'Copper,L2,Inr': '第 2 层：地', 'Copper,L3,Inr': '第 3 层：电源', 'Copper,L2,Bot': '背面铜', 'Copper,L4,Bot': '背面铜', 'SolderMask,Top': '阻焊', 'Legend,Top': '丝印' };
  var INK = [[201, 113, 63], [122, 168, 82], [164, 124, 206], [74, 127, 208]], TWO = [[201, 113, 63], [74, 127, 208]];
  function spot(d, p) { return p[5] ? P.around(d.S, p[2], p[3], p[5]) : [[0, 0], [1, 0], [-1, 0], [0, 1], [0, -1]].map(function (q) { return P.pixel(d.S, p[2] + q[0] * p[6] / 4, p[3] + q[1] * p[7] / 4); }); }
  // 从探针点 p 出发，走得到的全部引脚
  function rootOf(d, cu, p) { var L = cu.lab[p[4] === 'B' ? d.copper.length - 1 : 0], hit = spot(d, p).filter(function (i) { return L[i] >= 0; }); return hit.length ? cu.root(L[hit[0]]) : -1; }
  function reach(d, cu, p) { var r = rootOf(d, cu, p); return d.points.filter(function (q) { return r >= 0 && rootOf(d, cu, q) === r; }).map(function (q) { return q[1]; }); }
  window.LAB_WIDGETS = window.LAB_WIDGETS || {};
  window.LAB_WIDGETS.pcb_view = function (el) {
    var h = LAB.h, d = null, cu = null, holes = null, copper = [], show = {}, back = false, lit = -1, board = 'count4', cache = {};
    var seg = h('div', { class: 'seg', role: 'group', 'aria-label': '看哪一块板' }), ticks = h('div', { class: 'wrow', style: 'gap:6px 16px' }), pick = h('select', { 'aria-label': '点亮一个网络' }), cv = h('canvas', { style: 'width:100%;height:auto;display:block;cursor:crosshair;border-radius:8px', role: 'img', 'aria-label': '电路板，点一下铜，连着的都亮起来' }), note = h('div', { class: 'wnote', 'aria-live': 'polite', style: 'min-height:3.6em' });
    [['count4', '两层：count4'], ['core', '四层：core']].forEach(function (b) { seg.appendChild(h('button', { type: 'button', 'data-b': b[0], onclick: function () { board = b[0]; begin(); } }, [b[1]])); });
    el.appendChild(h('div', { class: 'wrow' }, [seg, h('label', {}, ['点亮网络', pick])])); el.appendChild(ticks); el.appendChild(cv); el.appendChild(note);
    function begin() {
      [].forEach.call(seg.children, function (b) { var on = b.getAttribute('data-b') === board; b.className = on ? 'on' : ''; b.setAttribute('aria-pressed', on); });
      note.textContent = '正在解开数据……';
      P.load(board).then(function (x) {
        if (x.name !== board) return;
        d = x; lit = -1; back = false; show = { holes: true };
        if (!cache[board]) { var c = d.copper.map(function (f) { return P.drilled(d.S, d.layers[f], d.holes); }); cache[board] = { copper: c, cu: P.join(d.S, c, d.holes), holes: P.minus(P.blank(d.S, 1), P.drilled(d.S, P.blank(d.S, 1), d.holes)) }; }
        copper = cache[board].copper; cu = cache[board].cu; holes = cache[board].holes;
        ticks.textContent = '';
        ['Legend,Top', 'SolderMask,Top'].concat(d.copper).concat(['holes', 'back']).forEach(function (f) {
          show[f] = f !== 'back';
          var box = h('input', { type: 'checkbox', onchange: function () { if (f === 'back') back = box.checked; else show[f] = box.checked; paint(); } }), k = d.copper.indexOf(f), ink = k >= 0 ? (d.copper.length > 2 ? INK : TWO)[k] : null;
          box.checked = show[f];
          ticks.appendChild(h('label', {}, [box, ink ? h('span', { style: 'width:13px;height:13px;border-radius:3px;background:rgb(' + ink.join(',') + ')' }) : null, NAME[f] || (f === 'holes' ? '孔' : '从背面看')]));
        });
        pick.textContent = ''; pick.appendChild(h('option', { value: '' }, ['（不点亮）']));
        var seen = {}; d.points.forEach(function (p) { if (!seen[p[0]] && !/^unconnected/i.test(p[0])) seen[p[0]] = 1; });
        Object.keys(seen).sort().forEach(function (n) { pick.appendChild(h('option', { value: n }, [n])); });
        tell(); paint();
      }, function () { note.textContent = P.OLD; });
    }
    pick.onchange = function () { var p = d && d.points.filter(function (q) { return q[0] === pick.value; })[0]; lit = p ? rootOf(d, cu, p) : -1; tell(); paint(); };
    cv.onclick = function (e) {
      if (!d) return;
      var b = cv.getBoundingClientRect(), S = d.S, x = Math.floor((e.clientX - b.left) / (b.width || 1) * S.W), y = Math.floor((e.clientY - b.top) / (b.height || 1) * S.H), i, k, order = d.copper.map(function (f, j) { return j; });
      if (!(x >= 0 && x < S.W && y >= 0 && y < S.H)) return;
      if (back) { x = S.W - 1 - x; order.reverse(); }
      i = y * S.W + x; lit = -1;
      for (k = 0; k < order.length; k++) if (show[d.copper[order[k]]] && copper[order[k]][i]) { lit = cu.root(cu.lab[order[k]][i]); break; }
      tell(); paint();
    };
    function tell() {
      if (lit < 0) { pick.value = ''; note.textContent = '点一下铜，和它连着的都亮起来，穿过过孔到别的层也算。勾掉上面几层，看下面有什么。'; return; }
      var hit = d.points.filter(function (p) { return rootOf(d, cu, p) === lit; }), nets = {}, pins = [], vias = 0, on = d.copper.filter(function (f, k) { return cu.lab[k].some(function (v) { return v >= 0 && cu.root(v) === lit; }); });
      hit.forEach(function (p) { nets[p[0]] = 1; if (p[1] === 'VIA') vias++; else if (pins.indexOf(p[1]) < 0) pins.push(p[1]); });
      var names = Object.keys(nets); pick.value = names.length === 1 ? names[0] : '';
      note.textContent = (names.length ? '网络 ' + names.join('、') + '：' : '一块谁也不连的铜。') + (pins.length ? '碰到 ' + pins.length + ' 只引脚（' + pins.slice(0, 8).join('、') + (pins.length > 8 ? ' 等' : '') + '），' : '') + (vias ? '经过 ' + vias + ' 个过孔，' : '') + '占了' + on.map(function (f) { return NAME[f].split('：')[0]; }).join('、') + '。';
    }
    function paint() {
      var S = d.S, c = cv.getContext('2d'), n = S.W * S.H, im, o, i, j, k, q, inks = d.copper.length > 2 ? INK : TWO, body = d.layers.Profile, mask = d.layers[back ? 'SolderMask,Bot' : 'SolderMask,Top'], silk = d.layers['Legend,Top'], order = d.copper.map(function (f, x) { return x; });
      if (!back) order.reverse();                                    // 从最远的一层画起
      order = order.filter(function (x) { return show[d.copper[x]]; });
      cv.width = S.W; cv.height = S.H; im = c.createImageData(S.W, S.H); o = im.data;
      for (i = 0; i < n; i++) {
        j = back ? i - (i % S.W) + S.W - 1 - (i % S.W) : i;
        if (!body[j]) continue;
        q = [217, 197, 138]; var glow = false;
        for (k = 0; k < order.length; k++) if (copper[order[k]][j]) { q = inks[order[k]]; glow = lit >= 0 && cu.root(cu.lab[order[k]][j]) === lit; }
        if (show.holes && holes[j]) { q = [43, 47, 54]; glow = false; }
        if (glow) q = [255, 226, 64];
        if (show['SolderMask,Top'] && !mask[j]) { var t = glow ? 0.3 : 0.72; q = [q[0] * (1 - t) + 22 * t, q[1] * (1 - t) + 138 * t, q[2] * (1 - t) + 88 * t]; }
        if (!back && show['Legend,Top'] && silk[j]) q = [244, 246, 248];
        o[4 * i] = q[0]; o[4 * i + 1] = q[1]; o[4 * i + 2] = q[2]; o[4 * i + 3] = 255;
      }
      c.putImageData(im, 0, 0);
    }
    begin();
  };
  window.LAB_WIDGETS.pcb_view.model = { reach: reach };
})();

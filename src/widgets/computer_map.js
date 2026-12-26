// 机器的地图：点板子上的一样东西，或者敲一个地址，看它在哪里、有哪些寄存器、走哪几根线、两种芯片一样不一样。
// 数据在页面里 id="computer-map" 的 JSON 里：引脚来自 computer/pins.csv，寄存器来自 C 的头文件，地址和 g1_soc.sv 对过。
(function () {
  function hex(v, n) { var s = v.toString(16); while (s.length < (n || 8)) s = '0' + s; return s; }
  function nice(v) { var s = hex(v); return '0x' + s.slice(0, 4) + '_' + s.slice(4); }
  function size(n) { return n >= 1 << 20 ? n / (1 << 20) + ' MB' : n >= 1024 ? n / 1024 + ' KB' : n + ' 字节'; }
  // 这个地址归谁：返回第几项，没有人管就是 −1
  function find(D, chip, a) { for (var k = 0; k < D.length; k++) { var r = D[k]; if (r.on.indexOf(chip) >= 0 && a >= r.base && a < r.base + r.size[chip]) return k; } return -1; }
  // 地址里的偏移说明什么
  function inside(r, off) {
    if (r.id === 'term') { var c = off >> 2; return c < 2000 ? '第 ' + (Math.floor(c / 80) + 1) + ' 行第 ' + (c % 80 + 1) + ' 列那一格（没有滚动过的时候）' : '超出了 2000 格，读写都没有用'; }
    if (r.id === 'flash') { var n = off >> 20; return n === 0 ? 'FPGA 的位流' : n + ' 号位置，里面第 ' + (off & 0xfffff) + ' 个字节'; }
    var hit = r.regs.filter(function (g) { return off >= g[0] && off < g[0] + g[2]; });
    if (hit.length) return hit.map(function (g) { return g[1]; }).join(' 或 ') + (hit[0][3] ? '：' + hit[0][3] : '');
    return r.regs.length ? '这里没有寄存器' : '里面第 ' + off + ' 个字节';
  }
  window.LAB_WIDGETS = window.LAB_WIDGETS || {};
  window.LAB_WIDGETS.computer_map = function (el) {
    var h = LAB.h, D = JSON.parse(document.getElementById('computer-map').textContent), st = { chip: 'F', at: 0x10010004 };
    var list = h('div', { style: 'flex:1 1 250px;min-width:230px' }), info = h('div', { style: 'flex:2 1 380px;min-width:0' }), parts = h('div', { class: 'wrow', style: 'gap:6px' });
    var inp = h('input', { type: 'text', 'aria-label': '一个地址，十六进制', style: 'width:9.5em;font:15px var(--mono);padding:4px 8px', oninput: function () { var v = parseInt(inp.value.replace(/^0x/i, '').replace(/_/g, ''), 16); if (v >= 0 && v <= 0xffffffff) { st.at = v; draw(true); } } });
    var bF = h('button', { type: 'button', onclick: function () { st.chip = 'F'; draw(); } }, ['F：FPGA']), bC = h('button', { type: 'button', onclick: function () { st.chip = 'C'; draw(); } }, ['C：自己的芯片']);
    el.appendChild(h('div', { class: 'wrow' }, [h('span', { class: 'seg' }, [bF, bC]), h('label', {}, ['地址 0x', inp])]));
    el.appendChild(parts);
    el.appendChild(h('div', { style: 'display:flex;flex-wrap:wrap;gap:18px;align-items:flex-start' }, [list, info]));
    function go(k) { st.at = D[k].base + (D[k].show || 0); draw(); }
    function draw(typed) {
      bF.className = st.chip === 'F' ? 'on' : ''; bC.className = st.chip === 'C' ? 'on' : '';
      if (!typed) inp.value = hex(st.at);
      var k = find(D, st.chip, st.at), r = D[k];
      parts.textContent = '';
      D.forEach(function (x, i) { if (x.part && x.on.indexOf(st.chip) >= 0) parts.appendChild(h('button', { class: 'b', type: 'button', 'aria-pressed': String(i === k), onclick: function () { go(i); } }, [x.part])); });
      list.textContent = '';
      D.forEach(function (x, i) {
        if (x.on.indexOf(st.chip) < 0) return;
        list.appendChild(h('button', { type: 'button', onclick: function () { go(i); }, 'aria-pressed': String(i === k), style: 'display:flex;justify-content:space-between;gap:10px;width:100%;text-align:left;border:0;border-left:4px solid ' + (i === k ? 'var(--s2)' : 'var(--line2,var(--line))') + ';background:' + (i === k ? 'var(--paper2)' : 'transparent') + ';color:var(--ink);padding:4px 8px;font:14px var(--font);cursor:pointer' },
          [h('span', {}, [x.name]), h('span', { style: 'font:13px var(--mono);color:var(--ink2)' }, [hex(x.base)])]));
      });
      info.textContent = '';
      if (k < 0) {
        info.appendChild(h('p', { style: 'margin:4px 0' }, [h('b', {}, [nice(st.at)]), ' 没有人管。' + (st.chip === 'C' ? '处理器会收到一个异常，监控程序没有处理它的地方，于是回到启动 ROM。' : '变体 F 的处理器没有异常，读出来是 0，什么也不说。')]));
        return;
      }
      info.appendChild(h('p', { style: 'margin:4px 0 2px;font-size:16px' }, [h('b', {}, [r.name]), '，从 ', h('code', {}, [nice(r.base)]), ' 起 ' + size(r.size[st.chip])]));
      info.appendChild(h('p', { style: 'margin:2px 0 8px;color:var(--ink2)' }, [r.what]));
      info.appendChild(h('p', { style: 'margin:2px 0 8px' }, [h('code', {}, [nice(st.at)]), '：' + inside(r, st.at - r.base)]));
      if (r.regs.length) info.appendChild(h('div', { class: 'wscroll' }, [h('table', { style: 'font-size:14px;border-collapse:collapse;margin:4px 0 8px' }, r.regs.map(function (g) {
        var on = st.at - r.base >= g[0] && st.at - r.base < g[0] + g[2];
        return h('tr', { style: on ? 'background:var(--paper2);font-weight:650' : '' }, [h('td', { style: 'padding:2px 10px 2px 4px;font-family:var(--mono)' }, ['+' + hex(g[0], 2)]), h('td', { style: 'padding:2px 12px 2px 0;font-family:var(--mono)' }, [g[1]]), h('td', { style: 'padding:2px 0;color:var(--ink2)' }, [g[3] || ''])]);
      }))]));
      if (r.pins.length) info.appendChild(h('p', { style: 'margin:4px 0;font-size:14px;line-height:1.9' }, ['引脚：'].concat(r.pins.map(function (p) { return h('span', { title: p[2], style: 'display:inline-block;border:1px solid var(--line2,var(--line));border-radius:5px;padding:0 6px;margin:0 5px 3px 0;font:13px var(--mono)' }, [p[0] + ' ' + p[1]]); }))));
    }
    draw();
  };
  window.LAB_WIDGETS.computer_map.model = { find: find, inside: inside };
})();

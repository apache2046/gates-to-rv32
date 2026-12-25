/* 四条指令的处理器，单步执行：数据通路图上亮出这个周期用得上的线和线上的数，PC、寄存器实时显示，程序可以改。
   图是从页面上的 #fig-tinycpu_dp5 复制来的（src/figs/tinycpu.py）；示例程序和编码表来自 labs/tinycpu（@gen tinycpu_data）。
   模型 M 和 labs/tinycpu/tinycpu.sv 逐周期对照过：同样的程序，每个周期的每一根线都一样；null 就是仿真里的 x。 */
(function () {
  'use strict';
  var M = {
    /* 复位之后的状态。寄存器没有复位，里面是什么不知道 */
    start: function () { return { n: 0, pc: 0, r: [null, null, null, null], valid: 0, data: null }; },

    /* 组合逻辑：由现在的状态和 ROM 算出每一根线。名字和 tinycpu.sv 里的一样 */
    wires: function (s, rom) {
      var i = s.pc === null ? null : rom[s.pc], w = { insn: i };
      if (i === null) {
        ['op', 'rd', 'ra', 'rb', 'imm', 'target', 'a', 'b', 'sum', 'we', 'wdata', 'ne', 'taken', 'pc1', 'next'].forEach(function (k) { w[k] = null; });
        return w;
      }
      w.op = i >> 6; w.rd = i >> 4 & 3; w.ra = i >> 2 & 3; w.rb = i & 3; w.imm = i & 15; w.target = i >> 2 & 15;
      w.a = s.r[w.ra]; w.b = s.r[w.rb]; w.r0 = s.r[0];
      w.sum = w.a === null || w.b === null ? null : (w.a + w.b) & 255;
      w.we = w.op < 2 ? 1 : 0;
      w.wdata = w.op === 0 ? w.imm : w.sum;
      w.ne = w.b === null || w.r0 === null ? null : w.b !== w.r0 ? 1 : 0;
      w.taken = w.op === 3 ? w.ne : 0;
      w.pc1 = (s.pc + 1) & 15;
      /* 选择端是 x 时，两边一样的位还是确定的：两个地址恰好相等，下一个 PC 就不是 x */
      w.next = w.taken === null ? (w.target === w.pc1 ? w.pc1 : null) : w.taken ? w.target : w.pc1;
      return w;
    },

    /* 时钟沿：全部寄存器一起换成等在门口的值 */
    edge: function (s, w) {
      var r = s.r.slice(), out = w.op === null ? null : w.op === 2 ? 1 : 0;
      if (w.we === 1) r[w.rd] = w.wdata;
      return { n: s.n + 1, pc: w.next, r: r, valid: out, data: out === 1 ? w.b : s.data };
    },

    /* 这个周期用得上哪些线、哪些零件 */
    lit: function (w) {
      if (w.op === null) return { w: ['pc', 'insn'], b: ['pc', 'rom', 'regs'], read: [] };
      var L = [
        { w: ['rd', 'imm', 'is_set', 'wdata', 'we'], b: ['wbmux'], read: [] },
        { w: ['rd', 'ra', 'rb', 'a', 'b', 'b_add', 'sum', 'wdata', 'we'], b: ['add', 'wbmux'], read: [w.ra, w.rb] },
        { w: ['rb', 'b', 'b_out', 'is_out', 'out_pin'], b: ['out'], read: [w.rb] },
        { w: ['rb', 'b', 'b_cmp', 'r0', 'ne', 'is_jne', 'taken'], b: ['cmp', 'and'], read: [w.rb, 0] }][w.op];
      var way = w.taken === 1 ? ['target'] : w.taken === 0 ? ['pc_inc', 'pc1'] : ['target', 'pc_inc', 'pc1'];
      return { w: ['pc', 'insn', 'op', 'next'].concat(L.w, way), b: ['pc', 'rom', 'dec', 'regs', 'pcmux'].concat(L.b, w.taken === 1 ? [] : ['inc']), read: L.read };
    },

    /* 汇编：和 tinyasm.py 同样的规矩、同样的报错。isa 是 [[名字, [操作数…], 模板], …] */
    assemble: function (text, isa) {
      var table = Object.create(null), lines = [], labels = Object.create(null), out = [];
      isa.forEach(function (row) { table[row[0]] = row; });
      text.split('\n').forEach(function (raw, k) {
        var code = raw.split('#')[0].trim(), at = code.indexOf(':');
        if (at >= 0) { labels[code.slice(0, at).trim()] = lines.length; code = code.slice(at + 1).trim(); }
        if (code) lines.push([k + 1, code]);
      });
      function value(arg, t) {
        if (arg[0] === 'r') {
          if (!/^r[0-3]$/.test(t)) throw arg + ' 的位置要写 r0 到 r3，不是 ' + t;
          return +t[1];
        }
        if (t in labels) return labels[t];
        if (/^-?(\d+|0x[0-9a-f]+|0b[01]+)$/i.test(t) && !/^-?0\d*[1-9]\d*$/.test(t)) return t[0] === '-' ? -Number(t.slice(1)) : Number(t);
        throw '不认识 ' + t + '：它不是数，也没有哪一行叫这个名字';
      }
      lines.forEach(function (ln) {
        var t = ln[1].replace(/,/g, ' ').split(/\s+/).filter(Boolean), row = table[t[0]], bits;
        try {
          if (!row) throw '没有 ' + t[0] + ' 这条指令，只有 ' + isa.map(function (x) { return x[0]; }).join('、');
          if (t.length - 1 !== row[1].length) throw t[0] + ' 后面要写 ' + row[1].length + ' 个操作数（' + row[1].join(', ') + '），这里有 ' + (t.length - 1) + ' 个';
          bits = row[2];
          var vals = row[1].map(function (arg, k) { return value(arg, t[k + 1]); });
          row[1].forEach(function (arg, k) {
            var letter = arg[0] === 'r' ? arg[1] : arg[0], run = bits.match(new RegExp(letter + '+'))[0], n = run.length, v = vals[k];
            if (v < 0 || v >= 1 << n) throw arg + ' = ' + v + ' 放不下：指令里只给它留了 ' + n + ' 位，最大是 ' + ((1 << n) - 1);
            bits = bits.replace(run, ('000' + v.toString(2)).slice(-n));
          });
        } catch (e) {
          if (typeof e !== 'string') throw e;
          throw '第 ' + ln[0] + ' 行：' + e;
        }
        out.push([bits, ln[1], ln[0]]);
      });
      if (out.length > 16) throw '程序有 ' + out.length + ' 条，ROM 只放得下 16 条';
      return out;
    },
    rom: function (prog) {
      var rom = prog.map(function (p) { return parseInt(p[0].replace(/ /g, ''), 2); });
      while (rom.length < 16) rom.push(0);
      return rom;
    },
    dis: function (i) {
      return i === null ? '？' : ['set r' + (i >> 4 & 3) + ', ' + (i & 15), 'add r' + (i >> 4 & 3) + ', r' + (i >> 2 & 3) + ', r' + (i & 3),
        'out r' + (i & 3), 'jne r' + (i & 3) + ', ' + (i >> 2 & 15)][i >> 6];
    }
  };
  function show(v) { return v === null || v === undefined ? 'x' : String(v); }

  /* 沿之前：现在线上是什么，等着写到哪里 */
  function before(s, w) {
    if (w.insn === null) return 'PC 是 x，取不出指令，机器停在这里出不来了。上一条 jne 比较的寄存器里有一个从来没有赋过值。';
    var head = 'PC = ' + s.pc + '，取出 ' + M.dis(w.insn) + '。', go = '下一个 PC 是 ' + show(w.next) + '。';
    if (w.op === 0) return head + '常数 ' + w.imm + ' 等在 r' + w.rd + ' 门口，' + go;
    if (w.op === 1) return head + '读出 r' + w.ra + ' = ' + show(w.a) + '、r' + w.rb + ' = ' + show(w.b) + (w.sum === null ? '。有一个还没有赋过值，加出来也是 x' : '，加起来是 ' + (w.a + w.b) + (w.a + w.b > 255 ? '，8 位放不下，剩下 ' + w.sum : '')) + '，等在 r' + w.rd + ' 门口。' + go;
    if (w.op === 2) return head + '读出 r' + w.rb + ' = ' + show(w.b) + '，等在输出口门口。' + go;
    if (w.ne === null) return head + '要比较 r' + w.rb + ' = ' + show(w.b) + ' 和 r0 = ' + show(w.r0) + '，有一个从来没有赋过值，比不出来。' + go;
    return head + '比较 r' + w.rb + ' = ' + w.b + ' 和 r0 = ' + w.r0 + '：' + (w.ne ? '不相等，要跳，' : '相等，不跳，') + go + (w.next === s.pc ? '跳到自己，以后每个周期都一样：程序停了。' : '');
  }
  /* 沿之后：刚才那条改了什么，写法和 make run-… 打印的一样 */
  function after(a, w, b) {
    var t = [];
    if (w.we === 1) t.push('r' + w.rd + (a.r[w.rd] === b.r[w.rd] ? ' 还是 ' : ' = ') + show(b.r[w.rd]));
    if (b.valid === 1) t.push('送出 ' + show(b.data));
    if (b.pc === null) t.push('下一个 PC 是 x');
    else if (b.pc === a.pc) t.push('跳到自己：停机');
    else if (w.op === 3) t.push(b.pc === w.pc1 ? '不跳' : '跳到 ' + b.pc);
    return t.join('，');
  }

  function tinycpu(el, args) {
    var h = window.LAB.h, D = JSON.parse(document.getElementById('tinycpu-data').textContent), src = document.querySelector('#fig-tinycpu_dp5 svg');
    var prog = [], rom = null, hist, timer = null, KEEP = 9, ROW = 'grid-template-columns:22px 26px 30px 1fr';
    el.appendChild(h('style', { text:
      '.tcw .pic{border:1px solid var(--line);border-radius:10px;padding:8px 6px 4px;background:var(--fig-bg);text-align:center;overflow-x:auto}.tcw .pic svg{max-width:100%;height:auto}' +
      '.tcw .dp-s,.tcw .dp-new{display:none}.tcw .dp-t{opacity:.6}.tcw .dp-op{opacity:.3}.tcw .dp-op.on{opacity:1}.tcw .dp-op.on rect{fill:var(--ctl)}.tcw .dp-op.on text{fill:var(--fig-bg)}' +
      '.tcw .dp-v{font-weight:700;fill:var(--fig-ink);paint-order:stroke;stroke:var(--fig-bg);stroke-width:4px;stroke-linejoin:round}.tcw .dp-r text,.tcw .dp-v[data-v^=r]{transition:none}' +
      '.tcw .dp-v.in{stroke:none}.tcw .dp-r .rdr{fill:none;stroke:none}.tcw .dp-r.rd .rdr{stroke:var(--data);stroke-width:2.4}.tcw .dp-r.wr .f-mem{stroke:var(--seq);stroke-width:3.2;stroke-dasharray:6 3}.tcw .dp-r.ch .f-mem{fill:var(--gold-bg)}' +
      '.tcw .say{min-height:3.5em;margin:10px 0;padding:8px 14px;border-radius:9px;background:var(--accent-bg);font-size:14.8px}' +
      '.tcw .g{display:grid;grid-template-columns:minmax(0,296px) 202px minmax(0,1fr);gap:16px;margin-top:12px;align-items:start}.tcw .t{font-size:13px;font-weight:650;color:var(--ink2);margin-bottom:5px}' +
      '.widget .tcw textarea{width:100%;height:252px;font:12.6px/1.6 var(--mono);padding:8px 10px;resize:vertical;white-space:pre;tab-size:8}' +
      '.tcw .ls{font:12.6px/1.62 var(--mono);border:1px solid var(--line);border-radius:9px;padding:6px 0;background:var(--code-bg);overflow-x:auto}.tcw .ls div{display:grid;' + ROW + ';padding:0 8px;white-space:pre}' +
      '.tcw .ls i{font-style:normal;color:var(--hot)}.tcw .ls small{font-size:inherit;color:var(--ink3)}.tcw .ls b{font-weight:600;color:var(--p)}.tcw .ls .now{background:var(--gold-bg)}.tcw .ls .bits{color:var(--ink3);grid-column:4}' +
      '.tcw .hs{width:100%;border-collapse:collapse;font-size:13px}.tcw .hs td,.tcw .hs th{padding:3px 8px 3px 0;border-top:1px solid var(--line2);text-align:left;white-space:nowrap}.tcw .hs th{color:var(--ink3);font-weight:600;font-size:12.4px;border:0}' +
      '.tcw .hs td:nth-child(-n+3){font-family:var(--mono);font-size:12.4px}.tcw .hs tr:last-child td{font-weight:650}.tcw .err{color:var(--hot);font-size:13.4px;min-height:1.6em;margin-top:5px}.tcw .outs{font:650 14px var(--mono)}' +
      '@media (max-width:860px){.tcw .g{grid-template-columns:minmax(0,1fr)}}' }));
    var root = h('div', { class: 'tcw', tabindex: '0', 'aria-label': '处理器单步执行，右方向键走一个周期，左方向键退回一个周期' });
    el.appendChild(root);

    function btn(text, fn, cls) { return h('button', { type: 'button', class: 'b' + (cls || ''), text: text, onclick: fn }); }
    var pick = h('select', { 'aria-label': '选一个程序', onchange: function () { if (pick.value) { ed.value = D.progs[+pick.value].text; load(); } } });
    D.progs.forEach(function (p, k) { pick.appendChild(h('option', { value: String(k), text: p.title })); });
    pick.appendChild(h('option', { value: '', text: '（自己改的）' }));
    var back = btn('◀ 退回', function () { stop(); if (hist.length > 1) { hist.pop(); paint(); } }), fwd = btn('来一个时钟沿 ↑', function () { stop(); step(); paint(); }, ' primary');
    var auto = btn('连续走', function () { if (timer) { stop(); return; } timer = setInterval(function () { if (!step()) stop(); paint(); }, 650); paint(); });
    var run = btn('一直跑到停机', function () { stop(); var k = 0; while (k++ < 1000 && step()) { /* 停机或者 PC 变成 x 就出来 */ } paint(k > 1000 ? '跑了 1000 个周期还没有停机。' : ''); });
    var reset = btn('复位', function () { stop(); begin(); paint(); });
    var pic = h('div', { class: 'pic' }), svg = src ? src.cloneNode(true) : null;
    if (svg) {
      svg.classList.add('dp-live'); svg.setAttribute('aria-label', '数据通路，亮着的是这个周期用得上的部分');
      /* 每个寄存器里面多套一圈：正在读就亮。外圈留给“等着写”，又读又写时两圈都看得见 */
      LAB.$$('.dp-r', svg).forEach(function (g) {
        var box = g.querySelector('rect'), ring = box.cloneNode(false);
        [['x', 4], ['y', 4], ['width', -8], ['height', -8]].forEach(function (p) { ring.setAttribute(p[0], +box.getAttribute(p[0]) + p[1]); });
        ring.setAttribute('class', 'rdr'); ring.setAttribute('rx', 4);
        box.after(ring);
      });
      pic.appendChild(svg);
    }
    var say = h('div', { class: 'say', 'aria-live': 'polite' }), ed = h('textarea', { spellcheck: 'false', wrap: 'off', 'aria-label': '程序，可以改' });
    var err = h('div', { class: 'err', role: 'status' }), ls = h('div', { class: 'ls' }), hs = h('table', { class: 'hs' }), outs = h('div', { class: 'outs' });
    ed.addEventListener('input', function () { pick.value = ''; load(); });
    root.appendChild(h('div', { class: 'wrow' }, [h('label', {}, ['程序', pick]), reset, back, fwd, auto, run]));
    root.appendChild(say);
    root.appendChild(pic);
    root.appendChild(h('div', { class: 'g' }, [
      h('div', {}, [h('div', { class: 't', text: '程序（可以改，改完自动从头开始）' }), ed, err]),
      h('div', {}, [h('div', { class: 't', text: 'ROM：地址、机器码、指令' }), ls]),
      h('div', {}, [h('div', { class: 't', text: '走过的周期' }), hs, h('div', { class: 't', style: 'margin-top:12px', text: '送出的数' }), outs])]));
    root.addEventListener('keydown', function (e) {
      if (/^(TEXTAREA|SELECT)$/.test(e.target.tagName) || e.altKey || e.metaKey || e.ctrlKey) return;
      if (e.key === 'ArrowRight') { e.preventDefault(); if (!fwd.disabled) fwd.click(); } else if (e.key === 'ArrowLeft') { e.preventDefault(); back.click(); }
    });

    function stop() { if (timer) { clearInterval(timer); timer = null; } }
    function begin() { hist = [{ s: M.start(), said: '' }]; }
    function load() {
      stop();
      try { prog = M.assemble(ed.value, D.isa); err.textContent = ''; rom = M.rom(prog); }
      catch (e) { if (typeof e !== 'string') throw e; err.textContent = e; prog = []; rom = null; }
      begin();
      paint();
    }
    function cur() { return hist[hist.length - 1]; }
    /* 走一个周期；已经停机、PC 是 x 或者程序有错就不走，返回 false */
    function step() {
      if (!rom) return false;
      var a = cur().s, w = M.wires(a, rom), b;
      if (w.next === a.pc && hist.length > 1 && cur().halt || w.insn === null) return false;
      b = M.edge(a, w);
      hist.push({ s: b, pc: a.pc, insn: w.insn, said: after(a, w, b), wr: w.we === 1 ? w.rd : null, out: b.valid === 1 ? show(b.data) : null, halt: b.pc === a.pc });
      return !cur().halt && b.pc !== null;
    }

    function paint(extra) {
      var c = cur(), s = c.s, w = rom ? M.wires(s, rom) : null, dead = !rom || c.halt || s.pc === null;
      say.textContent = !rom ? '程序还没有写对，机器停着。看左下角的提示。' : (extra || '') + (c.halt ? '停机了：第 ' + s.n + ' 个周期的 ' + M.dis(w.insn) + ' 跳到了自己。从这里起 PC 一直是 ' + s.pc + '，每个周期都在执行这一条。' : '第 ' + (s.n + 1) + ' 个周期。' + before(s, w));
      back.disabled = hist.length < 2; fwd.disabled = auto.disabled = run.disabled = dead;
      auto.textContent = timer ? '暂停' : '连续走';
      drawPic(s, w, c);
      ls.textContent = '';
      prog.forEach(function (p, k) {
        var now = k === s.pc, i = rom[k];
        ls.appendChild(h('div', { class: now ? 'now' : '' }, [h('i', { text: now ? '▶' : '' }), h('small', { text: String(k) }), h('b', { text: (i < 16 ? '0' : '') + i.toString(16) }), h('span', { text: M.dis(i) })]));
        if (now) ls.appendChild(h('div', { class: 'now' }, [h('i'), h('i'), h('i'), h('span', { class: 'bits', text: p[0] })]));
      });
      if (!prog.length) ls.appendChild(h('div', {}, [h('i'), h('i'), h('i'), h('small', { text: '还没有内容' })]));
      if (prog.length && prog.length < 16) ls.appendChild(h('div', { class: s.pc >= prog.length ? 'now' : '' }, [h('i', { text: s.pc >= prog.length ? '▶' : '' }), h('small', { text: s.pc >= prog.length ? String(s.pc) : '…' }), h('small', { text: '00' }), h('small', { text: '没有用到' })]));
      hs.textContent = '';
      hs.appendChild(h('tr', {}, ['周期', 'PC', '指令', '时钟沿之后'].map(function (t) { return h('th', { text: t }); })));
      hist.slice(1).slice(-KEEP).forEach(function (e) {
        hs.appendChild(h('tr', {}, [String(e.s.n), show(e.pc), M.dis(e.insn), e.said].map(function (t) { return h('td', { text: t }); })));
      });
      if (hist.length < 2) hs.appendChild(h('tr', {}, [h('td', { colspan: '4', style: 'font-family:var(--font);color:var(--ink3);font-weight:400', text: '还没有走' })]));
      var all = hist.filter(function (e) { return e.out; }).map(function (e) { return e.out; });
      outs.textContent = all.length ? (all.length > 24 ? '… ' : '') + all.slice(-24).join(' ') : '还没有';
    }

    function drawPic(s, w, c) {
      if (!svg) return;
      var L = w ? M.lit(w) : { w: [], b: [], read: [] }, v = { pc: show(s.pc), out: show(s.data) };
      function on(list, name) { return list.indexOf(name) >= 0; }
      LAB.$$('.dp-w', svg).forEach(function (g) { g.classList.toggle('on', on(L.w, g.getAttribute('data-w'))); });
      LAB.$$('.dp-b', svg).forEach(function (g) { g.classList.toggle('on', on(L.b, g.getAttribute('data-b'))); });
      LAB.$$('.dp-op', svg).forEach(function (g, k) { g.classList.toggle('on', !!w && w.op === k); });
      LAB.$$('.dp-r', svg).forEach(function (g, k) {
        g.classList.toggle('rd', L.read.indexOf(k) >= 0); g.classList.toggle('wr', !!w && w.we === 1 && w.rd === k); g.classList.toggle('ch', c.wr === k);
        v['r' + k] = show(s.r[k]);
      });
      if (w && w.insn !== null) {
        v.insn = ('0000000' + w.insn.toString(2)).slice(-8);
        v.op = ('0' + w.op.toString(2)).slice(-2);
        v.next = show(w.next);
        [['rd', 'r' + w.rd], ['ra', 'r' + w.ra], ['rb', 'r' + w.rb], ['imm', w.imm], ['a', w.a], ['b', w.b], ['sum', w.sum], ['wdata', w.wdata], ['target', w.target], ['pc1', w.pc1], ['taken', w.taken]].forEach(function (p) {
          if (on(L.w, p[0])) v[p[0]] = show(p[1]);
        });
        if (w.op === 3) v.ne = show(w.ne);
      }
      LAB.$$('.dp-v', svg).forEach(function (t) {
        var k = t.getAttribute('data-v');
        t.textContent = v[k] === undefined ? '' : v[k];
        t.classList.toggle('in', /^(pc|insn|out|r\d)$/.test(k));
      });
    }

    var first = 0;
    D.progs.forEach(function (p, k) { if (p.id === args.prog) first = k; });
    pick.value = String(first);
    ed.value = D.progs[first].text;
    load();
  }
  tinycpu.model = M;
  tinycpu.said = { before: before, after: after };
  window.LAB_WIDGETS.tinycpu = tinycpu;
})();

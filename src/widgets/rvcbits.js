/* 一条 16 位的指令怎样展开成 32 位：每一位去了哪里，省下来的位又是从哪里省的。
   表和 tools/rv_rvc.py 里的是同一张，65536 种编码的结果都和它对照过。 */
(function () {
  'use strict';
  // 助记符 ; 编码（从位 15 写到位 0） ; 汇编里的操作数 ; 等价的 32 位指令：名字 rd rs1 rs2（数字是写死的寄存器号）
  var TABLE = [
    "c.addi4spn ; 000 uimm[5:4|9:6|2|3] rd' 00 ; rd, sp, imm ; addi rd 2 0", "c.lw ; 010 uimm[5:3] rs1' uimm[2|6] rd' 00 ; rd, imm(rs1) ; lw rd rs1 0",
    "c.sw ; 110 uimm[5:3] rs1' uimm[2|6] rs2' 00 ; rs2, imm(rs1) ; sw 0 rs1 rs2", "c.nop ; 000 imm[5] 00000 imm[4:0] 01 ; imm ; addi 0 0 0",
    "c.addi ; 000 imm[5] rd/rs1 imm[4:0] 01 ; rd, imm ; addi rd rd 0", "c.jal ; 001 imm[11|4|9:8|10|6|7|3:1|5] 01 ; target ; jal 1 0 0",
    "c.li ; 010 imm[5] rd imm[4:0] 01 ; rd, imm ; addi rd 0 0", "c.addi16sp ; 011 imm[9] 00010 imm[4|6|8:7|5] 01 ; sp, imm ; addi 2 2 0",
    "c.lui ; 011 imm[17] rd imm[16:12] 01 ; rd, hi20 ; lui rd 0 0", "c.srli ; 100 0 00 rd'/rs1' uimm[4:0] 01 ; rd, imm ; srli rd rd 0",
    "c.srai ; 100 0 01 rd'/rs1' uimm[4:0] 01 ; rd, imm ; srai rd rd 0", "c.andi ; 100 imm[5] 10 rd'/rs1' imm[4:0] 01 ; rd, imm ; andi rd rd 0",
    "c.sub ; 100 0 11 rd'/rs1' 00 rs2' 01 ; rd, rs2 ; sub rd rd rs2", "c.xor ; 100 0 11 rd'/rs1' 01 rs2' 01 ; rd, rs2 ; xor rd rd rs2",
    "c.or ; 100 0 11 rd'/rs1' 10 rs2' 01 ; rd, rs2 ; or rd rd rs2", "c.and ; 100 0 11 rd'/rs1' 11 rs2' 01 ; rd, rs2 ; and rd rd rs2",
    "c.j ; 101 imm[11|4|9:8|10|6|7|3:1|5] 01 ; target ; jal 0 0 0", "c.beqz ; 110 imm[8|4:3] rs1' imm[7:6|2:1|5] 01 ; rs1, target ; beq 0 rs1 0",
    "c.bnez ; 111 imm[8|4:3] rs1' imm[7:6|2:1|5] 01 ; rs1, target ; bne 0 rs1 0", "c.slli ; 000 0 rd/rs1 uimm[4:0] 10 ; rd, imm ; slli rd rd 0",
    "c.lwsp ; 010 uimm[5] rd uimm[4:2|7:6] 10 ; rd, imm(sp) ; lw rd 2 0", "c.jr ; 100 0 rs1 00000 10 ; rs1 ; jalr 0 rs1 0",
    "c.mv ; 100 0 rd rs2 10 ; rd, rs2 ; add rd 0 rs2", "c.ebreak ; 100 1 00000 00000 10 ; ; ebreak 0 0 0", "c.jalr ; 100 1 rs1 00000 10 ; rs1 ; jalr 1 rs1 0",
    "c.add ; 100 1 rd/rs1 rs2 10 ; rd, rs2 ; add rd rd rs2", "c.swsp ; 110 uimm[5:2|7:6] rs2 10 ; rs2, imm(sp) ; sw 0 2 rs2"];
  var SAMPLE = [0x0808, 0x4588, 0xc588, 0x0001, 0x1101, 0x2019, 0x4501, 0x6145, 0x6785, 0x8111, 0x8509, 0x890d, 0x8d0d, 0x8d2d, 0x8d4d, 0x8d6d, 0xa011, 0xc119, 0xfd75, 0x050a, 0x40b2, 0x8082, 0x852e, 0x9002, 0x9782, 0x952e, 0xc606];
  var ABI = 'zero ra sp gp tp t0 t1 t2 s0 s1 a0 a1 a2 a3 a4 a5 a6 a7 s2 s3 s4 s5 s6 s7 s8 s9 s10 s11 t3 t4 t5 t6'.split(' ');
  // 32 位指令：格式、固定的那些位
  var LIKE = { addi: ['I', 0x13], lw: ['I', 0x2003], jalr: ['I', 0x67], andi: ['I', 0x7013], slli: ['H', 0x1013], srli: ['H', 0x5013], srai: ['H', 0x40005013], sw: ['S', 0x2023], lui: ['U', 0x37],
    jal: ['J', 0x6f], beq: ['B', 0x63], bne: ['B', 0x1063], add: ['R', 0x33], sub: ['R', 0x40000033], xor: ['R', 0x4033], or: ['R', 0x6033], and: ['R', 0x7033], ebreak: ['Y', 0x100073] };
  // 立即数的第几位放在 32 位指令的哪一位：[指令位, 立即数位]
  var IMM = { R: [], Y: [], I: [], H: [], S: [], U: [], J: [], B: [] }, i;
  for (i = 0; i < 12; i++) IMM.I.push([20 + i, i]);
  for (i = 0; i < 5; i++) { IMM.H.push([20 + i, i]); IMM.S.push([7 + i, i]); }
  for (i = 5; i < 12; i++) IMM.S.push([20 + i, i]);
  for (i = 12; i < 32; i++) IMM.U.push([i, i]);
  for (i = 1; i < 11; i++) IMM.J.push([20 + i, i]);
  IMM.J.push([20, 11], [31, 20]); for (i = 12; i < 20; i++) IMM.J.push([i, i]);
  for (i = 1; i < 5; i++) IMM.B.push([7 + i, i]);
  for (i = 5; i < 11; i++) IMM.B.push([20 + i, i]);
  IMM.B.push([7, 11], [31, 12]);

  var ROWS = TABLE.map(function (line) {
    var col = line.split(';').map(function (s) { return s.trim(); }), like = col[3].split(' ');
    var r = { name: col[0], ops: col[2], like: like[0], regs: like.slice(1), mask: 0, match: 0, field: {}, imm: [], pieces: [], signed: / imm\[/.test(col[1]) }, at = 16;
    col[1].split(' ').forEach(function (p) {
      var w = 0;
      if (/^[01]+$/.test(p)) { w = p.length; at -= w; r.mask |= ((1 << w) - 1) << at; r.match |= parseInt(p, 2) << at; r.pieces.push({ at: at, w: w, kind: 'fix', text: p }); }
      else if (p.indexOf('[') >= 0) {
        p.slice(p.indexOf('[') + 1, -1).split('|').forEach(function (q) {
          var hl = q.split(':'), b;
          for (b = +hl[0]; b >= +(hl[1] || hl[0]); b--) { at--; w++; r.imm.push([at, b]); }
        });
        r.pieces.push({ at: at, w: w, kind: 'imm', text: p });
      } else { w = p.indexOf("'") >= 0 ? 3 : 5; at -= w; r.field[p.replace(/'/g, '').split('/')[0]] = [at, w]; r.pieces.push({ at: at, w: w, kind: 'reg', text: p }); }
    });
    r.sign = Math.max.apply(null, r.imm.map(function (x) { return x[1]; }).concat([0]));
    r.fixed = r.mask.toString(2).replace(/0/g, '').length;
    return r;
  });
  var ORDER = ROWS.map(function (r, k) { return [r, k]; }).sort(function (a, b) { return b[0].fixed - a[0].fixed || a[1] - b[1]; }).map(function (x) { return x[0]; });
  var NOIMM0 = { 'c.addi4spn': 1, 'c.addi16sp': 1, 'c.lui': 1 }, NOREG0 = { 'c.lwsp': 'rd', 'c.jr': 'rs1' };

  var M = {
    ROWS: ROWS, SAMPLE: SAMPLE,
    /* 返回 null（最低两位是 11，或者没有这条指令），或者 {row, bad, rd, rs1, rs2, imm, word, from}。
       from[k]：32 位指令的第 k 位来自 16 位指令的哪一位；-1 是固定的，和这条指令是谁有关 */
    expand: function (c) {
      var r = ORDER.filter(function (x) { return (c & x.mask) === x.match; })[0], reg = {}, src = {}, imm = 0, k;
      if ((c & 3) === 3 || !r) return null;
      for (k in r.field) { reg[k] = (c >> r.field[k][0] & (1 << r.field[k][1]) - 1) + (r.field[k][1] === 3 ? 8 : 0); src[k] = r.field[k]; }
      r.imm.forEach(function (x) { imm |= (c >> x[0] & 1) << x[1]; });
      if (r.signed && (imm >> r.sign & 1)) imm -= 2 << r.sign;
      var get = r.regs.map(function (x) { return /^\d+$/.test(x) ? +x : reg[x]; }), like = LIKE[r.like], word = like[1] >>> 0, from = [];
      for (k = 0; k < 32; k++) from.push(-1);
      function put(slot, at) {                                               // 一个寄存器字段：第 slot 个操作数，放在 at
        word = (word | get[slot] << at) >>> 0;
        var s = src[r.regs[slot]], j;
        if (s) for (j = 0; j < s[1]; j++) from[at + j] = s[0] + j;
      }
      if ('RIHUJ'.indexOf(like[0]) >= 0) put(0, 7);
      if ('RIHSB'.indexOf(like[0]) >= 0) put(1, 15);
      if ('RSB'.indexOf(like[0]) >= 0) put(2, 20);
      IMM[like[0]].forEach(function (x) {
        if (imm >> x[1] & 1) word = (word | 1 << x[0]) >>> 0;
        var b = r.signed && x[1] > r.sign ? r.sign : x[1], hit = r.imm.filter(function (y) { return y[1] === b; })[0];
        if (hit) from[x[0]] = hit[0];
      });
      return { row: r, bad: !!(NOIMM0[r.name] && imm === 0) || (NOREG0[r.name] && reg[NOREG0[r.name]] === 0) || false, rd: get[0], rs1: get[1], rs2: get[2], imm: imm, word: word, from: from };
    },
    text16: function (e) {
      if (e.row.name === 'c.nop' && !e.imm) return 'c.nop';
      return (e.row.name + ' ' + e.row.ops.replace(/[a-z]+[0-9]*/g, function (w) {
        return w === 'rd' ? ABI[e.rd] : w === 'rs1' ? ABI[e.rs1] : w === 'rs2' ? ABI[e.rs2] : w === 'imm' ? String(e.imm) : w === 'target' ? '.' + (e.imm < 0 ? '' : '+') + e.imm : w === 'hi20' ? '0x' + ((e.imm >>> 12) & 0xfffff).toString(16) : w;
      })).trim();
    },
    text32: function (e) {
      var n = e.row.like, a = ABI[e.rd], b = ABI[e.rs1], c = ABI[e.rs2], f = LIKE[n][0], t = '.' + (e.imm < 0 ? '' : '+') + e.imm;
      if (n === 'ebreak') return n;
      if (n === 'lw' || n === 'jalr') return n + ' ' + a + ', ' + e.imm + '(' + b + ')';
      return n + ' ' + (f === 'R' ? [a, b, c].join(', ') : f === 'S' ? c + ', ' + e.imm + '(' + b + ')' : f === 'U' ? a + ', 0x' + ((e.imm >>> 12) & 0xfffff).toString(16) : f === 'J' ? a + ', ' + t : f === 'B' ? [b, c, t].join(', ') : [a, b, e.imm].join(', '));
    }
  };

  function rvcbits(el, args) {
    var h = window.LAB.h, code = parseInt(args.code || '1101', 16), hot = -1, KIND = { fix: 'ctl', reg: 'seq', imm: 'data' };
    var W = 840, C16 = 46, X16 = (W - 16 * C16) / 2, C32 = 26, X32 = (W - 32 * C32) / 2;
    var pic = h('div'), say = h('div', { 'aria-live': 'polite', style: 'margin-top:6px' });
    function txt(x, y, s, o) { o = o || {}; return h('text', { x: x, y: y, dy: '.35em', 'font-size': o.size || 12.5, 'text-anchor': o.anchor || 'middle', fill: 'var(--' + (o.c || 'ink') + ')', 'font-weight': o.w || 600, 'font-family': o.mono ? 'var(--mono)' : 'var(--font)', text: s }); }
    function kindOf(r, bit) { var p = r && r.pieces.filter(function (q) { return bit >= q.at && bit < q.at + q.w; })[0]; return p ? KIND[p.kind] : 'io'; }

    function draw(e) {
      var kids = [], r = e && e.row, k, x, role, on, lit;
      for (k = 15; k >= 0; k--) {
        x = X16 + (15 - k) * C16; role = kindOf(r, k); on = code >> k & 1; lit = hot === k;
        kids.push(txt(x + C16 / 2, 10, String(k), { size: 10.5, c: 'ink3', mono: true }));
        (function (bit) {
          kids.push(h('g', { role: 'button', tabindex: 0, 'data-bit': bit, 'aria-label': '第 ' + bit + ' 位是 ' + (code >> bit & 1) + '，点一下翻转', style: 'cursor:pointer',
            onclick: function () { code ^= 1 << bit; paint(bit); }, onmouseenter: function () { light(bit); }, onmouseleave: function () { light(-1); }, onfocus: function () { light(bit); },
            onkeydown: function (ev) { if (ev.key === 'Enter' || ev.key === ' ') { ev.preventDefault(); code ^= 1 << bit; paint(bit); } } }, [
            h('rect', { x: x + 1.5, y: 20, width: C16 - 3, height: 36, rx: 6, fill: 'var(--' + role + '-bg)', stroke: 'var(--' + (lit ? 'hot' : role) + ')', 'stroke-width': lit ? 2.6 : 1.4 }),
            txt(x + C16 / 2, 38, String(on), { size: 16, mono: true, w: 750, c: role })]));
        })(k);
      }
      if (r) r.pieces.forEach(function (p) {
        var a = X16 + (15 - (p.at + p.w - 1)) * C16, b = a + p.w * C16;
        kids.push(h('path', { d: 'M' + (a + 4) + ',61 v5 H' + (b - 4) + ' v-5', fill: 'none', stroke: 'var(--' + KIND[p.kind] + ')', 'stroke-width': 1.4 }));
        kids.push(txt((a + b) / 2, 78, p.text, { size: p.w === 1 && p.text.length > 5 ? 9.5 : 11.5, mono: true, c: KIND[p.kind] }));
      });
      if (e && !e.bad) for (k = 31; k >= 0; k--) {
        x = X32 + (31 - k) * C32; role = e.from[k] < 0 ? 'io' : kindOf(r, e.from[k]); lit = hot >= 0 && e.from[k] === hot;
        kids.push(txt(x + C32 / 2, 158, String(k), { size: 9.5, c: 'ink3', mono: true }));
        kids.push(h('rect', { x: x + 1, y: 114, width: C32 - 2, height: 32, rx: 4, fill: 'var(--' + (lit ? 'hot' : role) + '-bg)', stroke: 'var(--' + (lit ? 'hot' : role) + ')', 'stroke-width': lit ? 2.2 : 1.1, opacity: e.from[k] < 0 ? 0.6 : 1 }));
        kids.push(txt(x + C32 / 2, 130, String(e.word >>> k & 1), { size: 13.5, mono: true, w: 700, c: lit ? 'hot' : role }));
      }
      pic.innerHTML = '';
      pic.appendChild(h('svg', { viewBox: '0 0 ' + W + ' 168', width: '100%' }, kids));
    }
    function light(bit) { if (hot === bit) return; hot = bit; var e = M.expand(code), act = document.activeElement, keep = act && act.getAttribute && act.getAttribute('data-bit'); draw(e); if (keep !== null && keep !== undefined && bit >= 0) focus(keep); }
    function focus(bit) { var g = pic.querySelector('[data-bit="' + bit + '"]'); if (g) { var old = hot; g.focus({ preventScroll: true }); hot = old; } }
    function reasons(e) {
      var r = e.row, out = [], fixed = r.regs.filter(function (x) { return /^[12]$/.test(x); }), k, three = false;
      for (k in r.field) if (r.field[k][1] === 3) three = true;
      if (r.regs[0] !== '0' && r.regs[0] === r.regs[1] && !/^\d/.test(r.regs[0])) out.push('结果写回第一个源寄存器，寄存器号只写一次');
      if (three) out.push('寄存器号只有 3 位，够得着的是 x8 – x15');
      if (fixed.length) out.push(ABI[+fixed[0]] + ' 写死在这条指令里，不占位');
      if (/^(c\.li|c\.mv|c\.beqz|c\.bnez|c\.j|c\.jr)$/.test(r.name)) out.push('x0 写死在这条指令里');
      if (r.imm.length) { var low = Math.min.apply(null, r.imm.map(function (x) { return x[1]; })); out.push('立即数只有 ' + r.imm.length + ' 位' + (low === 0 || r.name === 'c.lui' ? '' : '，最低的 ' + low + ' 位一定是 0，不写')); }
      return out;
    }
    function paint(bit) {
      var e = M.expand(code), hex = ('000' + code.toString(16)).slice(-4);
      draw(e); if (bit !== undefined) focus(bit);
      box.value = hex; box.style.borderColor = '';
      sel.value = e ? e.row.name : '';
      say.innerHTML = '';
      if (!e) say.appendChild(h('div', { style: 'color:var(--hot);font-weight:650', text: (code & 3) === 3 ? '最低两位是 11：这是一条 32 位指令的前一半，不归展开器管。' : '没有这条指令：保留的编码，或者是浮点的 load / store。' }));
      else if (e.bad) say.appendChild(h('div', { style: 'color:var(--hot);font-weight:650', text: '长得像 ' + e.row.name + '，可是' + (NOREG0[e.row.name] ? '寄存器号是 0' : '立即数是 0') + '，手册规定这样的编码不合法。' }));
      else {
        say.appendChild(h('div', { style: 'font:650 16px var(--mono)' }, [hex + '  ' + M.text16(e), h('span', { style: 'color:var(--ink3);padding:0 12px', text: '=' }), ('0000000' + e.word.toString(16)).slice(-8) + '  ' + M.text32(e)]));
        say.appendChild(h('div', { class: 'hint', style: 'margin-top:6px;color:var(--ink2)', text: '省在哪里：' + (reasons(e).join('；') || '没有操作数，编码本身就够短') + '。' }));
      }
    }
    var box = h('input', { type: 'text', 'aria-label': '16 位的编码，十六进制', size: 6, maxlength: 6, oninput: function () { var s = box.value.trim().replace(/^0x/i, ''); if (/^[0-9a-f]{1,4}$/i.test(s)) { code = parseInt(s, 16); var at = box.selectionStart; hot = -1; paint(); box.value = s; box.setSelectionRange(at, at); } else box.style.borderColor = 'var(--hot)'; } });
    var sel = h('select', { 'aria-label': '挑一条指令', onchange: function () { ROWS.forEach(function (r, k) { if (r.name === sel.value) code = SAMPLE[k]; }); hot = -1; paint(); } }, [h('option', { value: '', text: '（不合法）', disabled: 'disabled' })].concat(ROWS.map(function (r) { return h('option', { value: r.name, text: r.name }); })));
    var dice = h('button', { type: 'button', class: 'b', text: '随便来一个', onclick: function () { do { code = Math.floor(Math.random() * 65536); } while (!M.expand(code) || M.expand(code).bad); hot = -1; paint(); } });
    el.appendChild(h('div', { class: 'wrow' }, [h('label', {}, ['挑一条', sel]), h('label', {}, ['或者写编码', box]), dice]));
    el.appendChild(h('div', { class: 'hint', text: '点上面的某一位可以翻转它；指着它，下面会亮出它去了哪几位。灰色的位是这条指令自带的，不用写。' }));
    el.appendChild(pic); el.appendChild(say);
    paint();
  }
  rvcbits.model = M;
  window.LAB_WIDGETS.rvcbits = rvcbits;
})();

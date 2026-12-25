/* 指令解剖台：汇编和机器码互相翻译，把 32 位按格式切成字段，标出立即数的每一位来自机器码的哪一位；还能出题。
   示例来自随课汇编器 rvasm（@gen isa_examples 在构建时写进页面）。 */
window.LAB_WIDGETS.rvdecode = function (el) {
  var h = LAB.h, M = window.LAB_WIDGETS.rvdecode.model;
  var examples = JSON.parse(document.getElementById('isa-examples').textContent);          // [[汇编, 机器码], …]
  var word = examples[0][1] >>> 0, quiz = false, solved = true, focusBit = 31;

  el.appendChild(h('style', { text:
    '.rvd .io{display:flex;flex-wrap:wrap;gap:10px 18px;align-items:center;margin:12px 0 4px}.rvd .io label{font:600 13.5px var(--font);color:var(--ink2);display:inline-flex;gap:8px;align-items:center}' +
    '.rvd input[type=text]{font:700 15px var(--mono);padding:6px 12px}.rvd .bad{border-color:var(--hot)!important}.rvd .err{color:var(--hot);font-size:13.8px;min-height:1.7em}.rvd .err.good{color:var(--mem);font-weight:650}' +
    '.rvd .ib.lit{background:var(--accent);color:var(--paper)}.rvd .im{display:flex;flex-wrap:wrap;gap:1px;margin:2px 0 4px}' +
    '.rvd .im span{width:25px;height:32px;display:grid;place-items:center;align-content:center;font:600 12px/1.15 var(--mono);border-radius:4px;background:var(--gold-bg);color:var(--ink);cursor:default}' +
    '.rvd .im span small{font-size:9.5px;color:var(--ink3);font-weight:500}.rvd .im span.sx{opacity:.62}.rvd .im span.z{background:var(--io-bg);color:var(--ink3)}.rvd .im span.lit{background:var(--accent);color:var(--paper);opacity:1}.rvd .im span.lit small{color:var(--paper)}' +
    '.rvd .cap{font-size:13px;color:var(--ink3);margin:10px 0 2px}' }));
  var root = h('div', { class: 'rvd' });
  el.appendChild(root);
  var chips = h('div', { class: 'wrow', style: 'gap:7px' });
  examples.forEach(function (ex) { chips.appendChild(h('button', { type: 'button', class: 'b', style: 'font-family:var(--mono)', text: ex[0], onclick: function () { stopQuiz(); word = ex[1] >>> 0; paint(); } })); });
  var asm = h('input', { type: 'text', size: '24', spellcheck: 'false', autocomplete: 'off', 'aria-label': '汇编' });
  var hex = h('input', { type: 'text', size: '10', maxlength: '11', spellcheck: 'false', autocomplete: 'off', 'aria-label': '机器码，8 位十六进制' });
  var fmt = h('span', { class: 'hint' }), err = h('div', { class: 'err', 'aria-live': 'polite' });
  var ask = h('button', { type: 'button', class: 'b primary', onclick: newQuiz }), give = h('button', { type: 'button', class: 'b', text: '看答案', onclick: function () { solved = true; say('答案是 ' + M.decode(word).asm, true); paint(); } });
  var bitsEl = h('div', { class: 'insn-bits', role: 'group', 'aria-label': '32 位机器码，左右方向键移动，回车翻转' });
  var immCap = h('div', { class: 'cap' }), immEl = h('div', { class: 'im' }), table = h('table', { class: 'wtable' }), note = h('div', { class: 'wnote' });
  root.appendChild(h('div', { class: 'hint', text: '点一条现成的，或者自己写：两个框里改哪一个都行。下面的每一位点一下就翻转。' }));
  root.appendChild(chips);
  root.appendChild(h('div', { class: 'io' }, [h('label', null, ['汇编', asm]), h('label', null, ['机器码 0x', hex]), ask, give, fmt]));
  root.appendChild(err); root.appendChild(bitsEl); root.appendChild(immCap); root.appendChild(immEl); root.appendChild(table); root.appendChild(note);

  function say(t, good) { err.textContent = t; err.className = 'err' + (good ? ' good' : ''); }
  function stopQuiz() { quiz = false; solved = true; say(''); }
  function newQuiz() { quiz = true; solved = false; word = M.random(Math.random); asm.value = ''; say(''); paint(); asm.focus(); }
  asm.addEventListener('input', function () {
    if (quiz && !solved) return;
    var r = M.encode(asm.value);
    asm.classList.toggle('bad', !!r.error && asm.value.trim() !== '');
    say(r.error && asm.value.trim() ? r.error : '');
    if (!r.error) { word = r.word; paint(asm); }
  });
  asm.addEventListener('keydown', function (e) {
    if (e.key !== 'Enter' || !quiz || solved || !asm.value.trim()) return;
    var r = M.encode(asm.value);
    if (r.error) { say(r.error); return; }
    if (r.word === word) { solved = true; say('对。再来一题，点“再出一题”。', true); paint(); return; }
    var wrong = M.decode(word).groups.filter(function (g) { return M.bits(r.word, g[0], g[1]) !== M.bits(word, g[0], g[1]); }).map(function (g) { return g[2]; });
    say('还不对。你写的编码出来是 0x' + M.hex(r.word, 8) + '，和题目差在：' + wrong.join('、'));
  });
  hex.addEventListener('input', function () {
    var t = hex.value.trim().replace(/^0x/i, '').replace(/_/g, ''), ok = /^[0-9a-fA-F]{8}$/.test(t);
    hex.classList.toggle('bad', !ok);
    if (ok) { stopQuiz(); word = parseInt(t, 16) >>> 0; paint(hex); }
  });
  bitsEl.addEventListener('keydown', function (e) {
    var d = e.key === 'ArrowLeft' ? 1 : e.key === 'ArrowRight' ? -1 : 0;
    if (!d) return;
    e.preventDefault(); focusBit = (focusBit + d + 32) % 32; stops(); LAB.$('[data-b="' + focusBit + '"]', bitsEl).focus();
  });
  function stops() { LAB.$$('.ib', bitsEl).forEach(function (b) { b.setAttribute('tabindex', +b.getAttribute('data-b') === focusBit ? '0' : '-1'); }); }
  function light(from) { LAB.$$('[data-b]', root).forEach(function (n) { n.classList.toggle('lit', from !== null && n.getAttribute('data-b') === String(from)); }); }

  function paint(keep) {
    var d = M.decode(word), hidden = quiz && !solved;
    if (keep !== hex) { hex.value = M.hex(word, 8); hex.classList.remove('bad'); }
    if (keep !== asm && !hidden) { asm.value = d.asm; asm.classList.remove('bad'); }
    asm.placeholder = hidden ? '这是哪条指令？写完按回车' : '例如 lw a0, 8(sp)';
    ask.textContent = quiz ? '再出一题' : '考考我'; give.style.display = hidden ? '' : 'none';
    fmt.textContent = d.ok ? d.fmtName : '不是合法的 RV32I 指令';
    bitsEl.textContent = '';
    d.groups.forEach(function (g) {
      var cells = h('div', { class: 'ig-cells' });
      for (var b = g[0]; b >= g[1]; b--) (function (bit) {
        var on = word >>> bit & 1;
        cells.appendChild(h('button', { type: 'button', class: 'ib' + (on ? ' on' : ''), text: String(on), 'data-b': bit, 'aria-label': '第 ' + bit + ' 位，现在是 ' + on,
          onclick: function () { if (hidden) return; stopQuiz(); focusBit = bit; word = (word ^ (1 << bit)) >>> 0; paint(); LAB.$('[data-b="' + bit + '"]', bitsEl).focus(); },
          onmouseenter: function () { light(bit); }, onfocus: function () { light(bit); }, onmouseleave: function () { light(null); }, onblur: function () { light(null); } }));
      })(b);
      bitsEl.appendChild(h('div', { class: 'ig r-' + g[3] }, [h('small', { text: g[0] === g[1] ? String(g[0]) : g[0] + ' … ' + g[1] }), cells, h('small', { class: 'nm', text: g[2] })]));
    });
    stops();
    immEl.textContent = ''; immCap.textContent = '';
    if (d.src) {
      immCap.textContent = '立即数的 32 位，各来自机器码的第几位（鼠标放上去，两边一起亮；浅色的是符号扩展，灰色的恒为 0）：';
      for (var k = 31; k >= 0; k--) (function (s, k) {
        immEl.appendChild(h('span', { class: s === null ? 'z' : k > d.top ? 'sx' : '', 'data-b': s, title: '立即数第 ' + k + ' 位' + (s === null ? '，恒为 0' : '，来自机器码第 ' + s + ' 位'),
          onmouseenter: function () { light(s); }, onmouseleave: function () { light(null); } }, [h('small', { text: String(k) }), s === null ? '0' : String(s)]));
      })(d.src[k], k);
    }
    table.textContent = '';
    if (!hidden) d.rows.forEach(function (r) { table.appendChild(h('tr', {}, [h('td', {}, [h('b', { text: r[0] })]), h('td', {}, [h('code', { text: r[1] })]), h('td', { text: r[2] })])); });
    note.textContent = hidden ? '先看最低 7 位的 opcode 是哪一类，再看 funct3，最后读寄存器号和立即数。寄存器写 x5 或 t0 都行，分支和 jal 的目标写成 .+12 的样子。' : d.note;
  }
  paint();
};

/* 纯函数部分。decode(word).asm 和 tools/rvsim.py 的 disasm(word) 一致，encode(text) 和 tools/rvasm.py 的 encode_one 一致（用 node 对照测试过）。 */
window.LAB_WIDGETS.rvdecode.model = (function () {
  var ABI = 'zero ra sp gp tp t0 t1 t2 s0 s1 a0 a1 a2 a3 a4 a5 a6 a7 s2 s3 s4 s5 s6 s7 s8 s9 s10 s11 t3 t4 t5 t6'.split(' ');
  var REG = { fp: 8 };
  ABI.forEach(function (n, i) { REG[n] = i; REG['x' + i] = i; });
  var CSR = { mstatus: 0x300, misa: 0x301, mie: 0x304, mtvec: 0x305, mcounteren: 0x306, menvcfg: 0x30A, mstatush: 0x310, mscratch: 0x340, mepc: 0x341, mcause: 0x342,
              mtval: 0x343, mip: 0x344, mcycle: 0xB00, minstret: 0xB02, mcycleh: 0xB80, minstreth: 0xB82, cycle: 0xC00, time: 0xC01, instret: 0xC02, cycleh: 0xC80, timeh: 0xC81,
              instreth: 0xC82, mvendorid: 0xF11, marchid: 0xF12, mimpid: 0xF13, mhartid: 0xF14, mconfigptr: 0xF15, sstatus: 0x100, sie: 0x104, stvec: 0x105, sscratch: 0x140,
              sepc: 0x141, scause: 0x142, satp: 0x180, medeleg: 0x302, mideleg: 0x303, mcountinhibit: 0x320, pmpcfg0: 0x3A0, pmpaddr0: 0x3B0, mnstatus: 0x744, tselect: 0x7A0, dcsr: 0x7B0 };
  var CSRNAME = {};
  Object.keys(CSR).forEach(function (n) { CSRNAME[CSR[n]] = n; });
  /* 名字：[格式, opcode, funct3, funct7]。L 是取数和 jalr（写法不同，编码也是 I 型），SH 是移位，SYS 的最后一项是整个机器码 */
  var T = { lui: ['U', 0x37], auipc: ['U', 0x17], jal: ['J', 0x6F], jalr: ['L', 0x67, 0], ecall: ['SYS', 0x73, 0, 0x00000073], ebreak: ['SYS', 0x73, 0, 0x00100073],
            mret: ['SYS', 0x73, 0, 0x30200073], wfi: ['SYS', 0x73, 0, 0x10500073] };
  function family(kind, op, names, f3, f7) { names.split(' ').forEach(function (n, i) { T[n] = [kind, op, +f3[i], f7 || 0]; }); }
  family('B', 0x63, 'beq bne blt bge bltu bgeu', '014567'); family('L', 0x03, 'lb lh lw lbu lhu', '01245'); family('S', 0x23, 'sb sh sw', '012');
  family('I', 0x13, 'addi slti sltiu xori ori andi', '023467'); family('SH', 0x13, 'slli srli', '15'); family('SH', 0x13, 'srai', '5', 32);
  family('R', 0x33, 'add sll slt sltu xor srl or and', '01234567'); family('R', 0x33, 'sub sra', '05', 32);
  family('R', 0x33, 'mul mulh mulhsu mulhu div divu rem remu', '01234567', 1);
  family('CSR', 0x73, 'csrrw csrrs csrrc', '123'); family('CSRI', 0x73, 'csrrwi csrrsi csrrci', '567');

  function sx(v, n) { var m = Math.pow(2, n); v = ((v % m) + m) % m; return v >= m / 2 ? v - m : v; }
  function bits(w, hi, lo) { return (w >>> lo) & (Math.pow(2, hi - lo + 1) - 1); }
  function signed(n) { return (n >= 0 ? '+' : '') + n; }
  function hex(v, n) { var s = (v >>> 0).toString(16); while (s.length < n) s = '0' + s; return s; }
  function bin(v, n) { var s = (v >>> 0).toString(2); while (s.length < n) s = '0' + s; return s; }

  /* 立即数的第 k 位来自机器码的第几位；null 表示恒为 0。top 是符号位在立即数里的位置，再往上都是它的复制 */
  var SRC = {
    I: [11, function (k) { return k < 11 ? 20 + k : 31; }], S: [11, function (k) { return k < 5 ? 7 + k : k < 11 ? 20 + k : 31; }],
    B: [12, function (k) { return k === 0 ? null : k < 5 ? 7 + k : k < 11 ? 20 + k : k === 11 ? 7 : 31; }],
    U: [31, function (k) { return k < 12 ? null : k; }], J: [20, function (k) { return k === 0 ? null : k < 11 ? 20 + k : k === 11 ? 20 : k < 20 ? k : 31; }]
  };
  function map(kind) { var out = []; for (var k = 0; k < 32; k++) out.push(SRC[kind][1](k)); return out; }
  function immOf(kind, w) { var v = 0; map(kind).forEach(function (s, k) { if (s !== null && w >>> s & 1) v += Math.pow(2, k); }); return kind === 'U' ? v : sx(v, 32); }
  function place(kind, v) {                                    // 反过来：把立即数的各位放回机器码
    var w = 0, m = map(kind), top = SRC[kind][0];
    for (var k = 0; k <= top; k++) if (m[k] !== null && Math.floor(v / Math.pow(2, k)) & 1) w |= 1 << m[k];
    return w >>> 0;
  }

  function nameOf(w) {
    var op = w & 0x7F, f3 = bits(w, 14, 12), f7 = w >>> 25, hit = null;
    if (w === 0x0100000F) return 'pause';
    if (w === 0x8330000F) return 'fence.tso';
    if (op === 0x0F) return f3 === 0 ? 'fence' : f3 === 1 ? 'fence.i' : null;
    Object.keys(T).forEach(function (n) {
      var t = T[n];
      if (t[1] !== op) return;
      if (t[0] === 'SYS' ? w === t[3] : t[0] === 'U' || t[0] === 'J' ? true : t[0] === 'R' || t[0] === 'SH' ? f3 === t[2] && f7 === t[3] : f3 === t[2]) hit = n;
    });
    return hit;
  }

  function decode(w) {
    w = w >>> 0;
    var name = nameOf(w), op = w & 0x7F, rd = bits(w, 11, 7), f3 = bits(w, 14, 12), rs1 = bits(w, 19, 15), rs2 = bits(w, 24, 20), f7 = w >>> 25;
    var OPC = [6, 0, 'opcode', 'io'], RD = [11, 7, 'rd', 'seq'], F3 = [14, 12, 'funct3', 'ctl'], RS1 = [19, 15, 'rs1', 'comb'], RS2 = [24, 20, 'rs2', 'data'];
    if (name === null) {
      return { ok: false, name: null, fmt: null, fmtName: '', imm: null, asm: '.word 0x' + hex(w, 8), groups: [[31, 7, '？', 'io'], OPC], rows: [], src: null, top: 0,
               note: (w & 3) !== 3 ? '最低两位不是 11，所以它不是 32 位的指令：那样的编码留给了 16 位的压缩指令（C 扩展）。'
                 : op === 0x2F ? '这个 opcode 属于 A 扩展（原子操作），不在 RV32I 里。' : '这个 opcode、funct3、funct7 的组合在 RV32I 里没有定义。处理器遇到它会报“非法指令”。' };
    }
    var kind = /^(pause|fence)/.test(name) ? 'FENCE' : T[name][0], enc = { L: 'I', I: 'I', S: 'S', B: 'B', U: 'U', J: 'J' }[kind] || null;
    var R = ABI[rd], A = ABI[rs1], B = ABI[rs2], imm = enc ? immOf(enc, w) : kind === 'SH' ? rs2 : null, asm, groups, note = '';
    var rows = [['opcode', bin(op, 7), { R: '寄存器运算', I: '带常数的运算', SH: '带常数的运算', L: name === 'jalr' ? '跳到寄存器里的地址' : '取数', S: '存数', B: '条件分支', U: '20 位的高位常数', J: '跳转' }[kind] || '系统类']];
    function reg(nm, n, what) { rows.push([nm, bin(n, 5) + ' = x' + n + ' = ' + ABI[n], what]); }
    function f3row(what) { rows.push(['funct3', bin(f3, 3), what + name]); }
    function immRow(how) { rows.push(['立即数', imm + ' = 0x' + hex(imm, 8), how]); }
    if (kind === 'U') {
      asm = name + ' ' + R + ', 0x' + (imm / 4096).toString(16); groups = [[31, 12, 'imm[31:12]', 'gold'], RD, OPC];
      reg('rd', rd, '结果写到这里'); rows.push(['立即数', '0x' + hex(imm, 8), '机器码的高 20 位原样当作高 20 位，低 12 位补 0']);
      note = name === 'lui' ? 'lui：把立即数直接装进 rd。' : 'auipc：rd = 这条指令自己的地址 + 立即数。';
    } else if (kind === 'J') {
      asm = 'jal ' + R + ', .' + signed(imm); groups = [[31, 31, '[20]', 'gold'], [30, 21, 'imm[10:1]', 'gold'], [20, 20, '[11]', 'gold'], [19, 12, 'imm[19:12]', 'gold'], RD, OPC];
      reg('rd', rd, '返回地址写到这里'); immRow('四段拼起来，最低位补 0，再符号扩展');
      note = '跳到这条指令的地址 ' + (imm >= 0 ? '+ ' + imm : '− ' + -imm) + '。rd 是 zero 时，返回地址被丢掉，就是伪指令 j。';
    } else if (kind === 'B') {
      asm = name + ' ' + A + ', ' + B + ', .' + signed(imm);
      groups = [[31, 31, '[12]', 'gold'], [30, 25, 'imm[10:5]', 'gold'], RS2, RS1, F3, [11, 8, 'imm[4:1]', 'gold'], [7, 7, '[11]', 'gold'], OPC];
      reg('rs1', rs1, '比较的左边'); reg('rs2', rs2, '比较的右边'); f3row('哪一种比较：'); immRow('四段拼起来，最低位补 0，再符号扩展');
      note = '条件成立就跳到这条指令的地址 ' + (imm >= 0 ? '+ ' + imm : '− ' + -imm) + '，否则接着往下走。';
    } else if (kind === 'S') {
      asm = name + ' ' + B + ', ' + imm + '(' + A + ')'; groups = [[31, 25, 'imm[11:5]', 'gold'], RS2, RS1, F3, [11, 7, 'imm[4:0]', 'gold'], OPC];
      reg('rs1', rs1, '地址的基址'); reg('rs2', rs2, '要写进存储器的数据'); f3row('写几个字节：'); immRow('高 7 位和低 5 位分在两处，拼起来再符号扩展');
      note = '存数指令没有 rd：原本放 rd 的位置被立即数的低 5 位占了。';
    } else if (kind === 'R') {
      asm = name + ' ' + R + ', ' + A + ', ' + B; groups = [[31, 25, 'funct7', 'ctl'], RS2, RS1, F3, RD, OPC];
      reg('rd', rd, '结果写到这里'); reg('rs1', rs1, '第一个操作数'); reg('rs2', rs2, '第二个操作数');
      rows.push(['funct7 / funct3', bin(f7, 7) + ' / ' + bin(f3, 3), '两段合起来决定做什么运算：' + name]);
      note = f7 === 1 ? '这是 M 扩展的乘除法指令，不在 RV32I 里。' : '试着翻转第 30 位：add 和 sub、srl 和 sra 只差这一位。';
    } else if (kind === 'SH') {
      asm = name + ' ' + R + ', ' + A + ', ' + rs2; groups = [[31, 25, 'funct7', 'ctl'], [24, 20, 'shamt', 'gold'], RS1, F3, RD, OPC];
      reg('rd', rd, '结果写到这里'); reg('rs1', rs1, '被移位的数'); rows.push(['shamt', bin(rs2, 5) + ' = ' + rs2, '移几位（0 – 31）']);
      note = '移位量只需要 5 位，立即数剩下的高 7 位拿来区分逻辑右移和算术右移。';
    } else if (kind === 'SYS') {
      asm = name; groups = [[31, 20, 'funct12', 'ctl'], [19, 7, '全 0', 'io'], OPC];
      note = name === 'ebreak' ? 'ebreak：断点。这本书的小程序用它停机。' : name === 'ecall' ? 'ecall：向操作系统提出请求，讲异常的那一章会用到。' : '特权指令，讲异常的那一章会用到。';
    } else if (kind === 'FENCE') {
      var set = function (v) { return ['i', 'o', 'r', 'w'].filter(function (c, k) { return v >> (3 - k) & 1; }).join('') || '0'; };
      asm = name === 'fence' ? 'fence ' + set(bits(w, 27, 24)) + ', ' + set(bits(w, 23, 20)) : name; groups = [[31, 20, '次序', 'gold'], RS1, F3, RD, OPC];
      note = name === 'fence.i' ? 'fence.i：改写了指令之后，让取指看到新的内容（Zifencei 扩展）。' : 'fence：规定前后访存的次序。只有一个核、没有 cache 的处理器可以把它当成空操作。';
    } else if (kind === 'CSR' || kind === 'CSRI') {
      var num = w >>> 20, cname = CSRNAME[num] || '0x' + num.toString(16);
      asm = name + ' ' + R + ', ' + cname + ', ' + (kind === 'CSRI' ? rs1 : A); groups = [[31, 20, 'csr', 'gold'], [19, 15, kind === 'CSRI' ? 'uimm' : 'rs1', 'comb'], F3, RD, OPC];
      reg('rd', rd, 'CSR 原来的值写到这里'); rows.push(['csr', '0x' + hex(num, 3), '哪一个控制状态寄存器']); note = '读写控制状态寄存器（Zicsr 扩展），讲异常的那一章会用到。';
    } else {                                                   // I、L
      groups = [[31, 20, 'imm[11:0]', 'gold'], RS1, F3, RD, OPC];
      if (kind === 'L') {
        asm = name + ' ' + R + ', ' + imm + '(' + A + ')'; reg('rd', rd, name === 'jalr' ? '返回地址写到这里' : '读出的数据写到这里'); reg('rs1', rs1, '地址的基址');
        if (name !== 'jalr') f3row('读几个字节、怎么扩展：');
        immRow('机器码的高 12 位，符号扩展');
        note = name === 'jalr' ? '跳到 rs1 + 立即数。jalr zero, 0(ra) 就是函数返回 ret。' : '地址 = rs1 + 立即数。';
      } else {
        asm = name + ' ' + R + ', ' + A + ', ' + imm; reg('rd', rd, '结果写到这里'); reg('rs1', rs1, '第一个操作数'); f3row('做什么运算：'); immRow('机器码的高 12 位，符号扩展');
        note = w === 0x13 ? '这就是 nop：把 0 + 0 写进恒为 0 的寄存器，什么也不改。' : rs1 === 0 && name === 'addi' ? 'rs1 是 zero，所以它就是“把常数装进 rd”：伪指令 li。' : imm === 0 && name === 'addi' ? '加 0 就是复制：伪指令 mv。' : '';
      }
    }
    return { ok: true, name: name, fmt: enc || kind, imm: imm, asm: asm, groups: groups, rows: rows, note: note, src: enc ? map(enc) : null, top: enc ? SRC[enc][0] : 0,
             fmtName: { R: 'R 型：寄存器 ○ 寄存器', I: 'I 型：寄存器 ○ 12 位常数', L: name === 'jalr' ? 'I 型：jalr' : 'I 型：取数', SH: 'I 型：移位', S: 'S 型：存数', B: 'B 型：条件分支',
                        U: 'U 型：20 位的高位常数', J: 'J 型：跳转', SYS: '系统指令', CSR: 'CSR 指令', CSRI: 'CSR 指令', FENCE: 'fence 类' }[kind] };
  }

  /* ── 汇编 → 机器码：RV32I、M、Zicsr，以及只变成一条指令的伪指令 ── */
  var PSEUDO = { 'nop/0': 'addi x0, x0, 0', 'ret/0': 'jalr x0, 0(ra)', 'mv/2': 'addi $0, $1, 0', 'not/2': 'xori $0, $1, -1', 'neg/2': 'sub $0, x0, $1', 'seqz/2': 'sltiu $0, $1, 1',
                 'snez/2': 'sltu $0, x0, $1', 'sltz/2': 'slt $0, $1, x0', 'sgtz/2': 'slt $0, x0, $1', 'zext.b/2': 'andi $0, $1, 255', 'beqz/2': 'beq $0, x0, $1', 'bnez/2': 'bne $0, x0, $1',
                 'blez/2': 'bge x0, $0, $1', 'bgez/2': 'bge $0, x0, $1', 'bltz/2': 'blt $0, x0, $1', 'bgtz/2': 'blt x0, $0, $1', 'bgt/3': 'blt $1, $0, $2', 'ble/3': 'bge $1, $0, $2',
                 'bgtu/3': 'bltu $1, $0, $2', 'bleu/3': 'bgeu $1, $0, $2', 'j/1': 'jal x0, $0', 'jal/1': 'jal ra, $0', 'jr/1': 'jalr x0, 0($0)', 'jalr/1': 'jalr ra, 0($0)' };
  var USE = { R: 'rd, rs1, rs2', I: 'rd, rs1, 常数', SH: 'rd, rs1, 移位量', L: 'rd, 常数(rs1)', S: 'rs2, 常数(rs1)', B: 'rs1, rs2, .+偏移', U: 'rd, 常数', J: 'rd, .+偏移', CSR: 'rd, csr, rs1', CSRI: 'rd, csr, 常数' };
  function fail(m) { throw new Error(m); }
  function reg(s) { if (!(s in REG)) fail('没有叫 ' + s + ' 的寄存器' + (s.toLowerCase() in REG ? '，名字要小写' : '。写 x0 – x31，或者 zero ra sp t0 – t6 a0 – a7 s0 – s11')); return REG[s]; }
  function num(s) {
    var m = /^([-+]?)(0x[0-9a-f]+|0b[01]+|\d+)$/i.exec(s);
    if (!m) fail('“' + s + '”不是一个数');
    if (/^0\d*[89]/.test(m[2])) fail(m[2] + ' 以 0 开头，会被当成八进制，八进制里没有 8 和 9');
    var v = /^0x/i.test(m[2]) ? parseInt(m[2].slice(2), 16) : /^0b/i.test(m[2]) ? parseInt(m[2].slice(2), 2) : /^0\d/.test(m[2]) ? parseInt(m[2], 8) : parseInt(m[2], 10);
    return m[1] === '-' ? -v : v;
  }
  function range(v, lo, hi, what) { if (v < lo || v > hi) fail(what + ' ' + v + ' 放不下，范围是 ' + lo + ' 到 ' + hi); return v; }
  function offset(s, reach) {
    var m = /^\.\s*([-+]\s*\S+)$/.exec(s);
    if (!m && s !== '.') fail('跳转目标写成相对这条指令的偏移，例如 .+12 或 .-8（这里没有标号，也没有地址）');
    var v = m ? num(m[1].replace(/\s/g, '')) : 0;
    if (v % 4) fail('跳转偏移 ' + v + ' 不是 4 的倍数');
    return range(v, -reach, reach - 2, '跳转偏移');
  }
  function mem(s) { var m = /^(.*)\(\s*([^()\s]+)\s*\)$/.exec(s); if (!m) fail('地址写成 常数(寄存器) 的样子，例如 8(sp)，而不是 ' + s); return [m[1].trim() || '0', m[2]]; }
  function parse(text) {
    var t = text.replace(/#.*|\/\/.*/, '').trim();
    if (!t) fail('还没有写');
    var m = /^(\S+)\s*(.*)$/.exec(t), op = m[1].toLowerCase(), a = m[2] ? m[2].split(',').map(function (s) { return s.trim(); }) : [];
    if (op === 'li' && a.length === 2) {
      var v = range(num(a[1]), -2147483648, 4294967295, '常数'), lo = sx(v, 12), hi = (((v - lo) / 4096) % 1048576 + 1048576) % 1048576;
      if (hi !== 0 && (lo !== 0 || reg(a[0]) === 0)) fail('这个常数一条指令装不下，要写成两条：lui ' + a[0] + ', 0x' + hi.toString(16) + ' 和 addi ' + a[0] + ', ' + a[0] + ', ' + lo);
      return parse(hi === 0 ? 'addi ' + a[0] + ', x0, ' + lo : 'lui ' + a[0] + ', ' + hi);
    }
    var p = PSEUDO[op + '/' + a.length];
    if (p) return parse(p.replace(/\$(\d)/g, function (_, k) { return a[+k]; }));
    if (op === 'la' || op === 'call' || op === 'tail') fail(op + ' 会变成两条指令，而且要有标号，这里写不了');
    if (op === 'fence') {
      if (a.length === 0) a = ['iorw', 'iorw'];
      if (a.length !== 2 || !a.every(function (s) { return s === '0' || /^i?o?r?w?$/.test(s) && s; })) fail('fence 后面写两组字母，按 iorw 的次序，例如 fence rw, rw');
      var set = function (s) { return ['i', 'o', 'r', 'w'].reduce(function (v, c, k) { return s.indexOf(c) >= 0 ? v | 8 >> k : v; }, 0); };
      return (0x0F | set(a[0]) << 24 | set(a[1]) << 20) >>> 0;
    }
    if (op === 'fence.i' && a.length === 0) return 0x100F;
    if (op === 'fence.tso' && a.length === 0) return 0x8330000F;
    if (op === 'pause' && a.length === 0) return 0x0100000F;
    if (op === 'subi') fail('没有 subi：减一个常数就是加它的相反数，写 addi');
    if (!(op in T)) fail('不认识的指令 ' + op);
    var d = T[op], k = d[0], need = k === 'SYS' ? 0 : USE[k].split(',').length;
    if (a.length !== need) fail(op + ' 要写 ' + need + ' 个操作数' + (need ? '：' + op + ' ' + USE[k] : ''));
    var base = (d[1] | (d[2] || 0) << 12) >>> 0, q;
    if (k === 'SYS') return d[3];
    if (k === 'R') return (base | d[3] << 25 | reg(a[2]) << 20 | reg(a[1]) << 15 | reg(a[0]) << 7) >>> 0;
    if (k === 'I') return (base | place('I', range(num(a[2]), -2048, 2047, '立即数')) | reg(a[1]) << 15 | reg(a[0]) << 7) >>> 0;
    if (k === 'SH') return (base | d[3] << 25 | range(num(a[2]), 0, 31, '移位量') << 20 | reg(a[1]) << 15 | reg(a[0]) << 7) >>> 0;
    if (k === 'L') { q = mem(a[1]); return (base | place('I', range(num(q[0]), -2048, 2047, '偏移')) | reg(q[1]) << 15 | reg(a[0]) << 7) >>> 0; }
    if (k === 'S') { q = mem(a[1]); return (base | place('S', range(num(q[0]), -2048, 2047, '偏移')) | reg(a[0]) << 20 | reg(q[1]) << 15) >>> 0; }
    if (k === 'B') return (base | place('B', offset(a[2], 4096)) | reg(a[1]) << 20 | reg(a[0]) << 15) >>> 0;
    if (k === 'U') return (base | range(num(a[1]), 0, 0xFFFFF, '立即数') << 12 | reg(a[0]) << 7) >>> 0;
    if (k === 'J') return (base | place('J', offset(a[1], 1048576)) | reg(a[0]) << 7) >>> 0;
    var c = a[1] in CSR ? CSR[a[1]] : range(num(a[1]), 0, 4095, 'CSR 编号');
    return (base | c << 20 | (k === 'CSRI' ? range(num(a[2]), 0, 31, '立即数') : reg(a[2])) << 15 | reg(a[0]) << 7) >>> 0;
  }
  function encode(text) { try { return { word: parse(text) >>> 0 }; } catch (e) { return { error: e.message }; } }

  /* 出题：从 RV32I 的 37 条里随机挑，寄存器挑常用的，常数不太大 */
  var QUIZ = 'add sub and or xor sll srl sra slt sltu addi andi ori xori slli srli srai slti sltiu lw lh lhu lb lbu sw sh sb beq bne blt bge bltu bgeu jal jalr lui auipc'.split(' ');
  function random(rnd) {
    function pick(l) { return l[Math.floor(rnd() * l.length)]; }
    function n(lo, hi, step) { return lo + step * Math.floor(rnd() * ((hi - lo) / step + 1)); }
    var R = 'zero ra sp t0 t1 t2 s0 s1 a0 a1 a2 a3 a4 a5 s2 t3 t6'.split(' '), op = pick(QUIZ), k = T[op][0], off = n(-128, 128, 4);
    var tail = { R: pick(R) + ', ' + pick(R) + ', ' + pick(R), I: pick(R) + ', ' + pick(R) + ', ' + n(-64, 64, 1), SH: pick(R) + ', ' + pick(R) + ', ' + n(1, 31, 1), L: pick(R) + ', ' + n(-32, 64, 4) + '(' + pick(R) + ')',
                 S: pick(R) + ', ' + n(-32, 64, 4) + '(' + pick(R) + ')', B: pick(R) + ', ' + pick(R) + ', .' + signed(off), U: pick(R) + ', 0x' + n(1, 0xFFF, 1).toString(16), J: pick(['ra', 'zero']) + ', .' + signed(off) }[k];
    return parse(op + ' ' + tail);
  }
  return { decode: decode, encode: encode, random: random, bits: bits, hex: hex, map: map, quizNames: QUIZ };
})();

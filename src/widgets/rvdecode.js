/* 指令解剖台：给一个 32 位机器码，按格式把它切成字段、拼出立即数、写回汇编。
   点任意一位可以翻转它。示例来自随课汇编器 rvasm（构建时生成）。 */
window.SVLAB_WIDGETS.rvdecode = function (el) {
  var h = window.SVLAB_H;
  var M = window.SVLAB_WIDGETS.rvdecode.model;
  var examples = JSON.parse(document.getElementById('data-rvdecode').textContent);     // [[汇编, 机器码], …]
  var word = examples[0][1] >>> 0;

  var chips = h('div', { class: 'wrow' });
  examples.forEach(function (ex) {
    chips.appendChild(h('button', { type: 'button', class: 'b', text: ex[0], onclick: function () { word = ex[1] >>> 0; paint(); } }));
  });
  var input = h('input', { type: 'text', size: '10', maxlength: '10', spellcheck: 'false', 'aria-label': '32 位机器码（十六进制）' });
  input.addEventListener('input', function () {
    var t = input.value.replace(/^0x/i, '').replace(/_/g, '');
    if (/^[0-9a-fA-F]{8}$/.test(t)) { word = parseInt(t, 16) >>> 0; paint(true); }
  });
  var bitsEl = h('div', { class: 'insn-bits' });
  var asmEl = h('b', { class: 'insn-asm' });
  var fmtEl = h('span', { class: 'hint' });
  var table = h('table', { class: 'wtable' });
  var note = h('div', { class: 'wnote' });

  el.appendChild(h('div', { class: 'hint', text: '选一条指令，或者直接改机器码、点下面任意一位：' }));
  el.appendChild(chips);
  el.appendChild(h('div', { class: 'wrow' }, [h('label', {}, [document.createTextNode('机器码 0x'), input]), asmEl, fmtEl]));
  el.appendChild(bitsEl);
  el.appendChild(table);
  el.appendChild(note);

  function hex8(v) { return ('0000000' + (v >>> 0).toString(16)).slice(-8); }

  function paint(keepInput) {
    var d = M.decode(word);
    if (!keepInput) input.value = hex8(word);
    asmEl.textContent = d.asm;
    fmtEl.textContent = d.ok ? d.fmtName : '不是合法的 RV32I 指令';
    bitsEl.textContent = '';
    d.groups.forEach(function (g) {
      var cells = h('div', { class: 'ig-cells' });
      for (var b = g[0]; b >= g[1]; b--) {
        (function (bit) {
          var on = (word >>> bit) & 1;
          cells.appendChild(h('button', { type: 'button', class: 'ib' + (on ? ' on' : ''), text: String(on), title: 'bit ' + bit,
            onclick: function () { word = (word ^ (1 << bit)) >>> 0; paint(); } }));
        })(b);
      }
      bitsEl.appendChild(h('div', { class: 'ig r-' + g[3] }, [
        h('small', { text: g[0] === g[1] ? String(g[0]) : g[0] + ' … ' + g[1] }), cells, h('small', { class: 'nm', text: g[2] })
      ]));
    });
    table.textContent = '';
    d.rows.forEach(function (r) {
      table.appendChild(h('tr', {}, [h('td', {}, [h('b', { text: r[0] })]), h('td', {}, [h('code', { text: r[1] })]), h('td', { text: r[2] })]));
    });
    note.textContent = d.note;
  }
  paint();
};

/* 纯函数部分：decode(word) 的 asm 字段与 tools/rvsim.py 的 disasm(word) 完全一致（用 node 对照测试）。 */
window.SVLAB_WIDGETS.rvdecode.model = (function () {
  var ABI = 'zero ra sp gp tp t0 t1 t2 s0 s1 a0 a1 a2 a3 a4 a5 a6 a7 s2 s3 s4 s5 s6 s7 s8 s9 s10 s11 t3 t4 t5 t6'.split(' ');
  var CSR = { 0x300: 'mstatus', 0x301: 'misa', 0x304: 'mie', 0x305: 'mtvec', 0x340: 'mscratch', 0x341: 'mepc', 0x342: 'mcause',
              0x343: 'mtval', 0x344: 'mip', 0xB00: 'mcycle', 0xB02: 'minstret', 0xB80: 'mcycleh', 0xB82: 'minstreth',
              0xF11: 'mvendorid', 0xF12: 'marchid', 0xF13: 'mimpid', 0xF14: 'mhartid' };
  var BRANCH = { 0: 'beq', 1: 'bne', 4: 'blt', 5: 'bge', 6: 'bltu', 7: 'bgeu' };
  var LOAD = { 0: 'lb', 1: 'lh', 2: 'lw', 4: 'lbu', 5: 'lhu' };
  var STORE = { 0: 'sb', 1: 'sh', 2: 'sw' };
  var IMM = { 0: 'addi', 2: 'slti', 3: 'sltiu', 4: 'xori', 6: 'ori', 7: 'andi' };
  var REG = { '0,0': 'add', '32,0': 'sub', '0,1': 'sll', '0,2': 'slt', '0,3': 'sltu', '0,4': 'xor', '0,5': 'srl', '32,5': 'sra', '0,6': 'or', '0,7': 'and' };
  var MULDIV = ['mul', 'mulh', 'mulhsu', 'mulhu', 'div', 'divu', 'rem', 'remu'];
  var CSROP = { 1: 'csrrw', 2: 'csrrs', 3: 'csrrc', 5: 'csrrwi', 6: 'csrrsi', 7: 'csrrci' };

  function sx(v, bits) { var m = Math.pow(2, bits); v = ((v % m) + m) % m; return v >= m / 2 ? v - m : v; }
  function bits(w, hi, lo) { return (w >>> lo) & (Math.pow(2, hi - lo + 1) - 1); }
  function signed(n) { return (n >= 0 ? '+' : '') + n; }
  function hex(v, n) { var s = (v >>> 0).toString(16); while (s.length < n) s = '0' + s; return s; }

  function decode(w) {
    w = w >>> 0;
    var op = w & 0x7F, rd = bits(w, 11, 7), f3 = bits(w, 14, 12), rs1 = bits(w, 19, 15), rs2 = bits(w, 24, 20), f7 = w >>> 25;
    var immI = sx(w >>> 20, 12);
    var immS = sx((f7 << 5) | rd, 12);
    var immB = sx((bits(w, 31, 31) << 12) | (bits(w, 7, 7) << 11) | (bits(w, 30, 25) << 5) | (bits(w, 11, 8) << 1), 13);
    var immU = (w & 0xFFFFF000) >>> 0;
    var immJ = sx((bits(w, 31, 31) << 20) | (bits(w, 19, 12) << 12) | (bits(w, 20, 20) << 11) | (bits(w, 30, 21) << 1), 21);
    var name = null, fmt = null, asm, imm = null, note = '';
    var OPC = [6, 0, 'opcode', 'io'], RD = [11, 7, 'rd', 'seq'], F3 = [14, 12, 'funct3', 'ctl'], RS1 = [19, 15, 'rs1', 'comb'], RS2 = [24, 20, 'rs2', 'data'];
    var groups;

    if ((w & 3) === 3) {
      if (op === 0x37) { name = 'lui'; fmt = 'U'; }
      else if (op === 0x17) { name = 'auipc'; fmt = 'U'; }
      else if (op === 0x6F) { name = 'jal'; fmt = 'J'; }
      else if (op === 0x67) { if (f3 === 0) { name = 'jalr'; fmt = 'I'; } }
      else if (op === 0x63) { name = BRANCH[f3] || null; fmt = 'B'; }
      else if (op === 0x03) { name = LOAD[f3] || null; fmt = 'I'; }
      else if (op === 0x23) { name = STORE[f3] || null; fmt = 'S'; }
      else if (op === 0x13) {
        if (f3 === 1) { name = f7 === 0 ? 'slli' : null; fmt = 'SH'; }
        else if (f3 === 5) { name = f7 === 0 ? 'srli' : f7 === 32 ? 'srai' : null; fmt = 'SH'; }
        else { name = IMM[f3]; fmt = 'I'; }
      }
      else if (op === 0x33) { name = f7 === 1 ? MULDIV[f3] : (REG[f7 + ',' + f3] || null); fmt = 'R'; }
      else if (op === 0x0F) { name = f3 === 0 ? 'fence' : null; fmt = 'I'; }
      else if (op === 0x73) {
        if (f3 === 0) { name = { 0x00000073: 'ecall', 0x00100073: 'ebreak', 0x30200073: 'mret', 0x10500073: 'wfi' }[w] || null; fmt = 'SYS'; }
        else { name = CSROP[f3] || null; fmt = 'CSR'; }
      }
    }
    if (name === null) {
      return { ok: false, name: null, fmt: null, fmtName: '', imm: null, asm: '.word 0x' + hex(w, 8),
               groups: [[31, 7, '？', 'io'], OPC], rows: [], note: (w & 3) !== 3 ? '最低两位不是 11：32 位的 RISC-V 指令最低两位一定是 11。'
                 : '这个 opcode / funct3 / funct7 的组合在 RV32I 里没有定义。处理器遇到它会报“非法指令”。' };
    }
    var R = ABI[rd], A = ABI[rs1], B = ABI[rs2];
    var rows = [['opcode', hex(op, 2) + ' = ' + ('000000' + op.toString(2)).slice(-7), '指令的大类']];
    function regRow(nm, n, what) { rows.push([nm, 'x' + n + ' = ' + ABI[n], what]); }
    function immRow(v, how) { rows.push(['立即数', v + ' = 0x' + hex(v, 8), how]); }

    if (fmt === 'U') {
      asm = name + ' ' + R + ', 0x' + (immU >>> 12).toString(16); imm = immU;
      groups = [[31, 12, 'imm[31:12]', 'gold'], RD, OPC];
      regRow('rd', rd, '结果写到这里');
      rows.push(['立即数', '0x' + hex(immU, 8), '指令的高 20 位原样当作高 20 位，低 12 位补 0']);
      note = name === 'lui' ? 'lui：把立即数直接装进 rd。' : 'auipc：rd = PC + 立即数。';
    } else if (fmt === 'J') {
      asm = 'jal ' + R + ', .' + signed(immJ); imm = immJ;
      groups = [[31, 31, 'imm[20]', 'gold'], [30, 21, 'imm[10:1]', 'gold'], [20, 20, 'imm[11]', 'gold'], [19, 12, 'imm[19:12]', 'gold'], RD, OPC];
      regRow('rd', rd, '返回地址 PC + 4 写到这里');
      immRow(immJ, '四段拼起来，最低位补 0，再符号扩展');
      note = '跳到 PC ' + (immJ >= 0 ? '+ ' + immJ : '− ' + (-immJ)) + '。立即数是相对当前指令的字节偏移。';
    } else if (fmt === 'B') {
      asm = name + ' ' + A + ', ' + B + ', .' + signed(immB); imm = immB;
      groups = [[31, 31, 'imm[12]', 'gold'], [30, 25, 'imm[10:5]', 'gold'], RS2, RS1, F3, [11, 8, 'imm[4:1]', 'gold'], [7, 7, 'imm[11]', 'gold'], OPC];
      regRow('rs1', rs1, '比较的左边'); regRow('rs2', rs2, '比较的右边');
      rows.push(['funct3', String(f3), '哪一种比较：' + name]);
      immRow(immB, '四段拼起来，最低位补 0，再符号扩展');
      note = '条件成立就跳到 PC ' + (immB >= 0 ? '+ ' + immB : '− ' + (-immB)) + '，否则顺序执行。';
    } else if (fmt === 'S') {
      asm = name + ' ' + B + ', ' + immS + '(' + A + ')'; imm = immS;
      groups = [[31, 25, 'imm[11:5]', 'gold'], RS2, RS1, F3, [11, 7, 'imm[4:0]', 'gold'], OPC];
      regRow('rs1', rs1, '地址的基址'); regRow('rs2', rs2, '要写进存储器的数据');
      rows.push(['funct3', String(f3), '写几个字节：' + name]);
      immRow(immS, '高 7 位和低 5 位分在两处，拼起来再符号扩展');
      note = '存数指令没有 rd：原本放 rd 的位置被立即数的低 5 位占了。';
    } else if (fmt === 'R') {
      asm = name + ' ' + R + ', ' + A + ', ' + B;
      groups = [[31, 25, 'funct7', 'ctl'], RS2, RS1, F3, RD, OPC];
      regRow('rd', rd, '结果写到这里'); regRow('rs1', rs1, '第一个操作数'); regRow('rs2', rs2, '第二个操作数');
      rows.push(['funct7 / funct3', f7 + ' / ' + f3, '两个字段合起来决定做什么运算：' + name]);
      note = '试着翻转第 30 位：add 和 sub、srl 和 sra 只差这一位。';
    } else if (fmt === 'SH') {
      asm = name + ' ' + R + ', ' + A + ', ' + rs2; imm = rs2;
      groups = [[31, 25, 'funct7', 'ctl'], [24, 20, 'shamt', 'gold'], RS1, F3, RD, OPC];
      regRow('rd', rd, '结果写到这里'); regRow('rs1', rs1, '被移位的数');
      rows.push(['shamt', String(rs2), '移几位（0 到 31）']);
      note = '移位的立即数只需要 5 位，高 7 位被拿来区分逻辑右移和算术右移。';
    } else if (fmt === 'SYS') {
      asm = name;
      groups = [[31, 20, 'funct12', 'ctl'], [19, 7, '全 0', 'io'], OPC];
      note = name === 'ebreak' ? 'ebreak：本教程约定执行到它就停机。' : name === 'ecall' ? 'ecall：向操作系统发起请求（第 14 章）。' : '特权指令（第 14 章）。';
    } else if (fmt === 'CSR') {
      var num = w >>> 20, cname = CSR[num] || ('0x' + hex(num, 3));
      asm = name + ' ' + R + ', ' + cname + ', ' + (f3 >= 5 ? rs1 : A);
      groups = [[31, 20, 'csr', 'gold'], [19, 15, f3 >= 5 ? 'uimm' : 'rs1', 'comb'], F3, RD, OPC];
      regRow('rd', rd, 'CSR 原来的值写到这里');
      rows.push(['csr', '0x' + hex(num, 3), '哪一个控制状态寄存器']);
      note = '读写控制状态寄存器的指令（第 14 章）。';
    } else {                                              // I：jalr、取数、带立即数的运算、fence
      imm = immI;
      groups = [[31, 20, 'imm[11:0]', 'gold'], RS1, F3, RD, OPC];
      if (name === 'fence') { asm = 'fence'; note = 'fence：单核、没有缓存的处理器可以把它当成空操作。'; }
      else if (name === 'jalr' || op === 0x03) {
        asm = name + ' ' + R + ', ' + immI + '(' + A + ')';
        regRow('rd', rd, name === 'jalr' ? '返回地址 PC + 4 写到这里' : '读出的数据写到这里'); regRow('rs1', rs1, '地址的基址');
        if (name !== 'jalr') rows.push(['funct3', String(f3), '读几个字节、怎么扩展：' + name]);
        immRow(immI, '指令的高 12 位，符号扩展');
        note = name === 'jalr' ? '跳到 rs1 + 立即数。jalr zero, 0(ra) 就是函数返回 ret。' : '地址 = rs1 + 立即数。';
      } else {
        asm = name + ' ' + R + ', ' + A + ', ' + immI;
        regRow('rd', rd, '结果写到这里'); regRow('rs1', rs1, '第一个操作数');
        rows.push(['funct3', String(f3), '做什么运算：' + name]);
        immRow(immI, '指令的高 12 位，符号扩展');
        note = w === 0x00000013 ? '这就是 nop：addi zero, zero, 0，什么也不改。' : rs1 === 0 && name === 'addi' ? 'rs1 是 zero，所以这条 addi 就是“把立即数装进 rd”：伪指令 li。' : '';
      }
    }
    var fmtName = { R: 'R 型：寄存器 ○ 寄存器', I: 'I 型：寄存器 ○ 12 位立即数', SH: 'I 型（移位）', S: 'S 型：存数', B: 'B 型：条件分支', U: 'U 型：20 位高位立即数',
                    J: 'J 型：跳转', SYS: '系统指令', CSR: 'CSR 指令' }[fmt];
    return { ok: true, name: name, fmt: fmt, fmtName: fmtName, imm: imm, asm: asm, groups: groups, rows: rows, note: note };
  }
  return { decode: decode };
})();

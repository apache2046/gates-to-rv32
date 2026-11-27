/* 数据通路追踪：选一条指令，在上面那张完整的数据通路图上点亮它用到的连线和部件。
   每条指令的控制信号来自真实的译码器（构建时运行 make decode-kinds 得到）。 */
window.SVLAB_WIDGETS.dptrace = function (el) {
  var h = window.SVLAB_H;
  var M = window.SVLAB_WIDGETS.dptrace.model;
  var rows = JSON.parse(document.getElementById('data-dptrace').textContent);
  var svg = document.querySelector('#fig-c10_datapath svg');
  var cur = -1;
  var chips = h('div', { class: 'wrow' });
  var btns = rows.map(function (r, i) {
    var b = h('button', { type: 'button', class: 'b', text: r.asm, onclick: function () { cur = i; paint(); } });
    chips.appendChild(b);
    return b;
  });
  chips.appendChild(h('button', { type: 'button', class: 'b', text: '全部显示', onclick: function () { cur = -1; paint(); } }));
  var table = h('table', { class: 'wtable' });
  var note = h('div', { class: 'wnote' });
  el.appendChild(h('div', { class: 'hint', text: '选一条指令，上面的图里只留下它用到的部分：' }));
  el.appendChild(chips);
  el.appendChild(table);
  el.appendChild(note);

  function paint() {
    btns.forEach(function (b, i) { b.classList.toggle('primary', i === cur); });
    table.textContent = '';
    if (!svg) return;
    if (cur < 0) {
      svg.classList.remove('dp-live');
      note.textContent = '现在显示的是完整的数据通路。';
      return;
    }
    var r = rows[cur], a = M.active(r);
    svg.classList.add('dp-live');
    Array.prototype.forEach.call(svg.querySelectorAll('.dp-w'), function (g) { g.classList.toggle('on', a.wires.indexOf(g.getAttribute('data-w')) >= 0); });
    Array.prototype.forEach.call(svg.querySelectorAll('.dp-b'), function (g) { g.classList.toggle('on', a.blocks.indexOf(g.getAttribute('data-b')) >= 0); });
    M.explain(r).forEach(function (row) {
      table.appendChild(h('tr', {}, [h('td', {}, [h('b', { text: row[0] })]), h('td', {}, [h('code', { text: row[1] })]), h('td', { text: row[2] })]));
    });
    note.textContent = a.note;
  }
  paint();
};

/* 纯函数部分：由控制信号推出用到了哪些连线和部件（用 node 做对照测试）。 */
window.SVLAB_WIDGETS.dptrace.model = (function () {
  var A = ['rs1', 'pc', '0'], B = ['rs2', 'imm'], WB = ['alu', 'mem', 'pc+4'];
  var ALU = { 0: '加', 8: '减', 1: '左移', 2: '有符号比较', 3: '无符号比较', 4: '异或', 5: '逻辑右移', 13: '算术右移', 6: '或', 7: '与' };

  function active(r) {
    var w = ['pc', 'insn'], b = ['pc', 'imem', 'dec', 'add4', 'pcmux'], note = '';
    if (r.halt || r.illegal) {
      return { wires: w, blocks: ['pc', 'imem', 'dec'], note: r.halt ? 'ebreak：译码器认出它之后让处理器停在原地，PC 不再变化，什么也不写。' : '译码器不认识这条指令。' };
    }
    w.push('pcnext'); b.push('alu', 'amux', 'bmux'); w.push('alu_a', 'alu_b');
    if (r.a_sel === 0) w.push('f_rs1', 'rs1');
    if (r.a_sel === 1) w.push('pc_a');
    if (r.b_sel === 0) w.push('f_rs2', 'rs2'); else { w.push('imm'); b.push('imm'); }
    if (r.branch) { w.push('f_rs1', 'f_rs2', 'cmp_in', 'take', 'target', 'pc4_pc'); b.push('cmp'); note = '分支：比较器的结果决定下一个 PC 走“+4”还是走 ALU 算出的目标，所以两条路都亮着。'; }
    else if (r.jump) { w.push('take', 'target'); note = r.jalr ? 'jalr：目标是 rs1 + 立即数，由 ALU 算出；同时把 PC + 4 写进 rd。' : 'jal：目标是 PC + 立即数，由 ALU 算出；同时把 PC + 4 写进 rd。'; }
    else w.push('pc4_pc');
    if (r.mem_re || r.mem_we) { w.push('alu_dmem'); b.push('dmem'); }
    if (r.mem_we) { w.push('f_rs2', 'rs2_dmem'); note = '存数：ALU 算地址，rs2 的值绕过 ALU 直接送到存储器。没有东西写回寄存器。'; }
    if (r.reg_we) {
      w.push('f_rd', 'wb'); b.push('regs', 'wbmux');
      w.push(['alu_wb', 'dmem_wb', 'pc4_wb'][r.wb_sel]);
    }
    if (r.mem_re) note = '取数：ALU 算地址，存储器读出的数据经过写回选择器写进 rd。这是走得最长的一条路。';
    if (w.indexOf('f_rs1') >= 0 || w.indexOf('f_rs2') >= 0 || r.reg_we) b.push('regs');
    if (!note) note = r.a_sel === 2 ? 'lui：ALU 的 a 输入选 0，于是结果就是立即数本身。' : r.a_sel === 1 ? 'auipc：ALU 算 PC + 立即数，结果写进 rd。' : '运算结果从 ALU 直接绕回寄存器堆。数据存储器这一拍没有参与。';
    return { wires: uniq(w), blocks: uniq(b), note: note };
  }
  function uniq(a) { return a.filter(function (x, i) { return a.indexOf(x) === i; }); }

  function explain(r) {
    if (r.halt) return [['halt', '1', '停机']];
    if (r.illegal) return [['illegal', '1', '非法指令']];
    var out = [['a_sel / b_sel', A[r.a_sel] + ' / ' + B[r.b_sel], 'ALU 的两个输入'],
               ['alu_op', String(r.alu_op), 'ALU 做' + (ALU[r.alu_op] || '?')]];
    out.push(['reg_we', String(r.reg_we), r.reg_we ? '写寄存器 rd，数据来自 ' + WB[r.wb_sel] : '不写寄存器']);
    if (r.mem_re || r.mem_we) out.push([r.mem_we ? 'mem_we' : 'mem_re', '1', r.mem_we ? '写数据存储器' : '读数据存储器']);
    if (r.branch || r.jump) out.push([r.branch ? 'branch' : 'jump', '1', r.branch ? '条件成立时 PC = ALU 的结果' : 'PC = ALU 的结果']);
    return out;
  }
  return { active: active, explain: explain };
})();

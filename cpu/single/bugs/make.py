"""重新生成本目录里改坏的处理器（python3 -B bugs/make.py）。先别看这个文件：练习要你用测试把错误找出来。"""
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parents[1] / "tb"))
from mkbug import make  # noqa: E402

LSU, DEC, CORE = "../../common/lsu.sv", "../../common/decoder.sv", "../core_single.sv"
make(HERE, [
    # 错误 1：lh 的符号位看成了第 7 位
    (LSU, "lh", "{{16{shifted[15]}}, shifted[15:0]}", "{{16{shifted[7]}}, shifted[15:0]}"),
    # 错误 2：bge 用成了无符号比较
    (CORE, "bge", "3'b101:  cond = !lt;         // bge", "3'b101:  cond = !ltu;        // bge"),
    # 错误 3：srai 被当成 srli
    (DEC, "srai", "if (funct3 == 3'b001 || funct3 == 3'b101) begin    // 移位：funct7 区分逻辑 / 算术\n                    ctrl.alu_op = {alt, funct3};",
     "if (funct3 == 3'b001 || funct3 == 3'b101) begin    // 移位：funct7 区分逻辑 / 算术\n                    ctrl.alu_op = {1'b0, funct3};"),
    # 错误 4：jalr 没有把目标地址的最低位清零
    (CORE, "jalr", "take ? {alu_y[31:1], alu_y[0] && !ctrl.jalr} : pc_plus4", "take ? alu_y : pc_plus4"),
    # 错误 5：立即数运算也看了第 30 位
    (DEC, "sltiu", "ctrl.alu_op = {1'b0, funct3};", "ctrl.alu_op = {alt, funct3};"),
    # 错误 6：只错在退休口上，rd 是 x0 时仍然报告写了数据
    (CORE, "retx0", "(reg_we && rd != 5'd0) ? wb_data : 32'd0;", "reg_we ? wb_data : 32'd0;"),
    # 错误 7：条件分支偏移量的第 11 位在机器码的第 7 位，这里取成了符号位
    (DEC, "far", "{{19{insn[31]}}, insn[31], insn[7], insn[30:25], insn[11:8], 1'b0}",
     "{{19{insn[31]}}, insn[31], insn[31], insn[30:25], insn[11:8], 1'b0}"),
    # 练习 assume 用：存字节时忘了把数据复制到每条字节通道上，只有偏移是 0 的时候对
    (LSU, "lane", "(size == 2'b00) ? {4{store_data[7:0]}}  :", "(size == 2'b00) ? store_data :"),
    # 练习 hole 用：取数的目的寄存器和基址相同时不写回（有人担心这样会绕成一圈）
    (CORE, "list", "assign reg_we = ctrl.reg_we && !stop;", "assign reg_we = ctrl.reg_we && !stop && !(ctrl.mem_re && rd == rs1);"),
])

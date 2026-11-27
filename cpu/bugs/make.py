"""重新生成 cpu/bugs/ 下“只改了一处”的错误版本（python3 bugs/make.py）。

文件名是 原文件名__错误名.sv：make … BUG=lsu__lh 就用 bugs/lsu__lh.sv 顶替 rtl/lsu.sv。
"""
import subprocess
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
MKBUG = HERE.parents[1] / "tools" / "mkbug.py"

BUGS = [
    ("lsu", "lh",
     "3'b001:  load_data = {{16{shifted[15]}}, shifted[15:0]};    // lh",
     "3'b001:  load_data = {{16{shifted[7]}},  shifted[15:0]};    // lh",
     "错误 1：lh 的符号扩展看错了位（看的是第 7 位而不是第 15 位）"),
    ("rv32_single", "bge",
     "3'b101:  cond = !lt;         // bge",
     "3'b101:  cond = !ltu;        // bge",
     "错误 2：bge 用成了无符号比较"),
    ("decoder", "srai",
     """                if (funct3 == 3'b001 || funct3 == 3'b101) begin        // 移位：funct7 区分逻辑 / 算术
                    ctrl.alu_op = {funct7[5], funct3};""",
     """                if (funct3 == 3'b001 || funct3 == 3'b101) begin        // 移位：funct7 区分逻辑 / 算术
                    ctrl.alu_op = {1'b0, funct3};""",
     "错误 3：srai 被当成了 srli（丢了 funct7 的那一位）"),
    ("rv32_single", "jalr",
     "else if (take) pc_next = {alu_y[31:1], alu_y[0] && !ctrl.jalr};",
     "else if (take) pc_next = alu_y;",
     "错误 4：jalr 没有把目标地址的最低位清零"),
    ("decoder", "sltiu",
     "                    ctrl.alu_op = {1'b0, funct3};\n                end\n            end\n            rv_pkg::OP_LOAD",
     "                    ctrl.alu_op = {funct7[5], funct3};\n                end\n            end\n            rv_pkg::OP_LOAD",
     "错误 5：立即数运算也看了第 30 位（立即数是负数时 addi 变成 sub，srl 那一格之外全乱）"),
    ("rv32_single", "retx0",
     "if (reg_we && insn[11:7] != 5'd0) begin ret.rd = insn[11:7]; ret.rd_data = wb_data; end",
     "if (reg_we) begin ret.rd = insn[11:7]; ret.rd_data = wb_data; end",
     "错误 6：只错在退休口上（rd 是 x0 时仍然报告写了数据），处理器本身的行为没错"),
    # ── 流水线（第 13 章）──
    ("rv32_pipe", "fwdprio",
     "assign ex_rs1_data = fwd1_mem ? ex_mem.result : fwd1_wb ? mem_wb.wb_data : id_ex.rs1_data;",
     "assign ex_rs1_data = fwd1_wb ? mem_wb.wb_data : fwd1_mem ? ex_mem.result : id_ex.rs1_data;",
     "错误 A：MEM、WB 两级都能转发时，选了旧的（WB 级）而不是新的（MEM 级）"),
    ("rv32_pipe", "loaduse2",
     "&& ((id_uses_rs1 && id_rs1 == id_ex.insn[11:7]) || (id_uses_rs2 && id_rs2 == id_ex.insn[11:7]));",
     "&& (id_uses_rs1 && id_rs1 == id_ex.insn[11:7]);",
     "错误 B：“取数后马上使用”的检测只看了 rs1，漏了 rs2"),
    ("rv32_pipe", "flush1",
     "if (rst || kill || stall) begin",
     "if (rst || stall) begin",
     "错误 C：冲刷只作废了 IF 级的那条指令，ID 级的那条照样进了 EX"),
    ("rv32_pipe", "storefwd",
     "ex_mem.store_data <= ex_rs2_data;",
     "ex_mem.store_data <= id_ex.rs2_data;",
     "错误 D：存数指令要写出去的数据没有走转发"),
    ("rv32_pipe", "bypass",
     "regfile #(.BYPASS(FORWARD)) u_regs (",
     "regfile #(.BYPASS(1'b0)) u_regs (",
     "错误 E：寄存器堆没有“同一拍先写后读”，距离为 3 的那一档转发缺了"),
    ("rv32_pipe", "stallpc",
     "else if (!stall && !stopped)  pc <= pc + 32'd4;",
     "else if (!stopped)            pc <= pc + 32'd4;",
     "错误 F：停顿时 PC 没有停住，取指级的那条指令被跳了过去"),
    ("rv32_pipe", "fwdx0",
     "assign fwd2_wb  = FORWARD && mem_wb.valid && mem_wb.ctrl.reg_we && mem_wb.rd != 5'd0 && mem_wb.rd == ex_rs2;",
     "assign fwd2_wb  = FORWARD && mem_wb.valid && mem_wb.ctrl.reg_we && mem_wb.rd == ex_rs2;",
     "错误 G：转发时忘了 x0：写 x0 的指令的“结果”也被转发给了后面读 x0 的指令"),
    # ── 陷入（第 14 章）──
    ("rv32_core", "storetrap",
     "assign mem_store = ex_mem.valid && ex_mem.ctrl.mem_we && !take_trap;",
     "assign mem_store = ex_mem.valid && ex_mem.ctrl.mem_we;",
     "错误 T1：要陷入的那一拍，MEM 段的存数指令照样写了存储器"),
    ("rv32_core", "flushex",
     "if (rst || flush_all) begin",
     "if (rst) begin",
     "错误 T2：陷入时只作废了 IF、ID 两段，EX 段的那条指令漏网"),
    ("rv32_core", "mepc",
     ".trap_pc    (ex_mem.pc),",
     ".trap_pc    (id_ex.pc),",
     "错误 T3：mepc 记成了 EX 段那条指令的地址"),
    ("csr", "mret",
     "mie  <= mpie;",
     "mie  <= mie;",
     "错误 T4：mret 没有把中断开关恢复回去"),
    ("rv32_core", "irqwb",
     "mem_wb.valid   <= ex_mem.valid && !take_irq;",
     "mem_wb.valid   <= ex_mem.valid;",
     "错误 T5：被中断顶掉的指令仍然被当作执行过"),
    ("rv32_core", "csrstall",
     "assign load_use = id_ex.valid && (id_ex.ctrl.mem_re || id_ex.sys.csr) && id_ex.insn[11:7] != 5'd0",
     "assign load_use = id_ex.valid && id_ex.ctrl.mem_re && id_ex.insn[11:7] != 5'd0",
     "错误 T6：CSR 指令后面紧跟着用它的结果时没有停顿"),
    # ── 关键路径（第 19 章）：转发选择提前一拍算，只在 EARLY=1 时用到 ──
    ("rv32_core", "earlystall",
     "if (rst || kill || stall) fwd_q <= '0;",
     "if (rst || kill) fwd_q <= '0;",
     "错误 E1：提前算转发选择时，停顿那一拍没有清零"),
    ("rv32_core", "earlyshift",
     "else fwd_q <= {id_ex.valid  && id_ex.ctrl.reg_we  && id_ex.insn[11:7] != 5'd0 && id_ex.insn[11:7] == id_rs1,",
     "else fwd_q <= {ex_mem.valid && ex_mem.ctrl.reg_we && ex_mem.rd != 5'd0       && ex_mem.rd == id_rs1,",
     "错误 E2：提前一拍算，却忘了下一拍流水线会往前走一级：和 rs1 比的还是 MEM 段的 rd"),
]

for stem, name, old, new, note in BUGS:
    rc = subprocess.run([sys.executable, "-B", str(MKBUG), str(HERE.parent / "rtl" / f"{stem}.sv"),
                         str(HERE / f"{stem}__{name}.sv"), old, new, note]).returncode
    if rc:
        sys.exit(rc)

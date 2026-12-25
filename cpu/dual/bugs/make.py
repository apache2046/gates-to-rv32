#!/usr/bin/env python3
"""重新生成这个目录里的错误版本（改过正确的源文件之后运行一次）：python3 -B bugs/make.py

每个错误只改坏一处，都是写双发射时真会犯的。先让测试去找，再来看这里写了什么。
"""
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parents[1] / "tb"))
from mkbug import make  # noqa: E402  （cpu/tb/mkbug.py）

SWAP_OLD = """        .src_we   ({mem_wb0.valid && mem_wb0.we, mem_wb1.valid && mem_wb1.we,
                    ex_mem0.valid && ex_mem0.ctrl.reg_we && ex_mem0.rd != 5'd0, ex_mem1.valid && ex_mem1.ctrl.reg_we && ex_mem1.rd != 5'd0}),
        .src_rd   ({mem_wb0.rd,      mem_wb1.rd,      ex_mem0.rd,     ex_mem1.rd}),
        .src_data ({mem_wb0.wb_data, mem_wb1.wb_data, ex_mem0.result, ex_mem1.result}),
"""
SWAP_NEW = """        .src_we   ({mem_wb0.valid && mem_wb0.we, mem_wb1.valid && mem_wb1.we,
                    ex_mem1.valid && ex_mem1.ctrl.reg_we && ex_mem1.rd != 5'd0, ex_mem0.valid && ex_mem0.ctrl.reg_we && ex_mem0.rd != 5'd0}),
        .src_rd   ({mem_wb0.rd,      mem_wb1.rd,      ex_mem1.rd,     ex_mem0.rd}),
        .src_data ({mem_wb0.wb_data, mem_wb1.wb_data, ex_mem1.result, ex_mem0.result}),
"""
HUNT_NEW = """        .src_we   ({mem_wb1.valid && mem_wb1.we, mem_wb0.valid && mem_wb0.we,
                    ex_mem0.valid && ex_mem0.ctrl.reg_we && ex_mem0.rd != 5'd0, ex_mem1.valid && ex_mem1.ctrl.reg_we && ex_mem1.rd != 5'd0}),
        .src_rd   ({mem_wb1.rd,      mem_wb0.rd,      ex_mem0.rd,     ex_mem1.rd}),
        .src_data ({mem_wb1.wb_data, mem_wb0.wb_data, ex_mem0.result, ex_mem1.result}),
"""
HOLD = """            id_ex0.rs1_data <= ex_data[0];                          // 给出它的那条指令过两个周期就离开流水线了
            id_ex0.rs2_data <= ex_data[1];
            id_ex1.rs1_data <= ex_data[2];
            id_ex1.rs2_data <= ex_data[3];
"""

if __name__ == "__main__":
    make(HERE, [
        ("../pair_rule.sv", "rs2", "((b.uses_rs1 && b.rs1 == a.rd) || (b.uses_rs2 && b.rs2 == a.rd))", "(b.uses_rs1 && b.rs1 == a.rd)"),
        ("../core_dual.sv", "fwdprio", SWAP_OLD, SWAP_NEW),
        ("../regfile2.sv", "order", "for (int w = 0; w < WRITES; w++)\n            if (we[w]) regs", "for (int w = WRITES - 1; w >= 0; w--)\n            if (we[w]) regs"),
        ("../core_dual.sv", "loaduse1", "(ex_we1 && ex_rd1 == id_rs[k]) ? ex_late1 : (ex_we0 && ex_rd0 == id_rs[k]) && ex_late0", "(ex_we0 && ex_rd0 == id_rs[k]) && ex_late0"),
        ("../core_dual.sv", "wrongpath", "id_ex1.valid && !md_busy && !wrong0;", "id_ex1.valid && !md_busy;"),
        ("../core_dual.sv", "redirprio", "(wrong1 && !wrong0) ? next1 : next0;", "wrong1 ? next1 : next0;"),
        ("../core_dual.sv", "trapstore", "assign use1       = req1 && !trap0;", "assign use1       = req1;"),
        ("../core_dual.sv", "trappc", ".trap_pc (trap_sel ? ex_mem1.pc : ex_mem0.pc)", ".trap_pc (ex_mem0.pc)"),
        ("../core_dual.sv", "hold", HOLD, ""),
        ("../core_dual.sv", "started", "assign no_irq    = started || ex_mem0.ctrl.halt", "assign no_irq    = ex_mem0.ctrl.halt"),
        ("../core_dual.sv", "divirq", " || ex_mem0.ctrl.halt || ex_mem0.muldiv || (ex_mem1.valid && ex_mem1.muldiv);", " || ex_mem0.ctrl.halt;"),
        ("../core_dual.sv", "minstret", "{1'b0, ex_mem0.valid && !trap0} + {1'b0, ex_mem1.valid && !trap0 && !exc1};", "{1'b0, ex_mem0.valid && !trap0};"),
        ("../iqueue.sv", "room", "(int'(left) + 2 <= DEPTH)", "(int'(left) + 1 <= DEPTH)"),
        ("../pair_rule.sv", "slowmem", "(a.mem    && b.mem)", "(a.mem    || b.mem)"),
        ("../core_dual.sv", "hunt", SWAP_OLD, HUNT_NEW),                      # 练习 hunt 用的，正文里不讲
        ("../core_dual.sv", "slowup", "assign up_valid    = ex_go && (wrong0 || cf0 || wrong1 || cf1);", "assign up_valid    = ex_go && (wrong0 || cf0);"),
    ])

"""重新生成本目录里改坏的处理器（python3 -B bugs/make.py）。先别看这个文件：正文会一个一个讲，练习要你自己找。"""
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parents[1] / "tb"))
from mkbug import make  # noqa: E402

CORE, CSR = "../core_trap.sv", "../csr.sv"
make(HERE, [
    # T1：要进 trap 的那个周期，MEM 段的存数指令照样写了存储器
    (CORE, "storetrap", "assign mem_store = ex_mem.valid && ex_mem.ctrl.mem_we && !take_trap;", "assign mem_store = ex_mem.valid && ex_mem.ctrl.mem_we;"),
    # T2：进 trap 时只作废了 IF、ID 两段，EX 段的那条漏网
    (CORE, "flushex", "if (rst || flush_all) begin", "if (rst) begin"),
    # T3：mepc 记成了 EX 段那条指令的地址
    (CORE, "mepc", ".trap_pc    (ex_mem.pc),", ".trap_pc    (id_ex.pc),"),
    # T4：mret 没有把中断开关恢复回去
    (CSR, "mret", "st_mie  <= st_mpie;", "st_mie  <= st_mie;"),
    # T5：被中断顶掉的指令仍然被当作执行过
    (CORE, "irqwb", "mem_wb.valid   <= ex_mem.valid && !take_irq;", "mem_wb.valid   <= ex_mem.valid;"),
    # T6：CSR 指令后面紧跟着用它的结果时，没有 stall
    (CORE, "csrstall", "(id_ex.ctrl.mem_re || id_ex.sys.csr) &&", "id_ex.ctrl.mem_re &&"),
    # T7：向量模式下，异常也按编号跳
    (CSR, "vector", "assign by_number   = mtvec[0] && trap_cause[31];", "assign by_number   = mtvec[0];"),
    # T8：软件中断和定时器中断一起来时，先响应了定时器
    (CSR, "prio", "(irq_software && msie) ? 32'h8000_0003 : 32'h8000_0007;", "(irq_timer && mtie) ? 32'h8000_0007 : 32'h8000_0003;"),
    # T9：minstret 把引发异常的指令也数了进去
    (CORE, "instret", ".retired    (ex_mem.valid && !take_trap),", ".retired    (ex_mem.valid),"),
    # T10：被顶掉的取数指令照样读了总线。读内存无妨，读设备就可能丢数据
    (CORE, "irqload", "assign mem_load  = ex_mem.valid && ex_mem.ctrl.mem_re && !take_trap;", "assign mem_load  = ex_mem.valid && ex_mem.ctrl.mem_re;"),
    # T11：MEM 段是取数指令时不响应中断
    (CORE, "late", "irq_pending && !ex_mem.ctrl.halt;", "irq_pending && !ex_mem.ctrl.halt && !ex_mem.ctrl.mem_re;"),
])

# 不是笔误，是一种看上去更快的做法：在 ID 段一发现异常就立刻进 trap，不等指令走到 MEM。要改好几处
text = (HERE / CORE).read_text(encoding="utf-8")
for old, new in [
    ("        else if (do_mret)             pc <= mepc;",
     "        else if (take_early)          pc <= trap_target;  // 【早】\n        else if (do_mret)             pc <= mepc;"),
    ("    // ───────────────────────── 【trap】在 MEM 段做决定 ─────────────────────────\n",
     "    // 【早】ID 段认出了非法指令或 ecall：当场进 trap\n    assign take_early = if_id.valid && id_sys.exc && !flush_all;\n\n"
     "    // ───────────────────────── 【trap】在 MEM 段做决定 ─────────────────────────\n"),
    ("    logic        flush_all;           // 作废 IF、ID、EX 三段里的指令\n",
     "    logic        flush_all;           // 作废 IF、ID、EX 三段里的指令\n    logic        take_early;          // 【早】\n"),
    ("        .trap       (take_trap),\n        .trap_pc    (ex_mem.pc),\n        .trap_cause,\n        .trap_tval  (take_irq ? 32'd0 : exc_tval),\n",
     "        .trap       (take_trap || take_early),\n        .trap_pc    (take_trap ? ex_mem.pc : if_id.pc),\n"
     "        .trap_cause (take_trap ? trap_cause : {28'b0, id_sys.cause}),\n"
     "        .trap_tval  (take_irq ? 32'd0 : take_trap ? exc_tval : id_sys.cause == 4'd2 ? if_id.insn : 32'd0),\n"),
    ("|| ex_stop || flush_all;", "|| ex_stop || flush_all || take_early;"),
]:
    if text.count(old) != 1:
        sys.exit(f"early：要替换的文字出现了 {text.count(old)} 次：{old[:60]}")
    text = text.replace(old, new)
(HERE / "core_trap__early.sv").write_text("// core_trap.sv 的一份拷贝：异常在 ID 段一发现就处理，不等走到 MEM。改动的地方标着【早】\n" + text, encoding="utf-8")
print("bugs/core_trap__early.sv")

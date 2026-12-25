#!/usr/bin/env python3
"""core_trap 的几个改法：每一种都是原文件换掉几行，写进 rtl/<名字>/core_trap.sv。

    python3 variants.py                 重新生成全部（原文件改了以后要跑一次）
    python3 variants.py --check         只检查：已经生成的和现在的原文件对不对得上
    python3 variants.py --diff early    和原文件比，改了哪几行；--diff early_shift early 和另一个改法比

要换掉的文字在原文件里必须恰好出现一次，否则报错：原文件变了，改法也要跟着看一遍。
"""
from __future__ import annotations

import difflib
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[1]
GOOD = ROOT / "cpu/trap/core_trap.sv"

# ── 原文件里要换掉的两段 ──
FWD = """    assign fwd1_mem = FORWARD && ex_mem.valid && ex_mem.ctrl.reg_we
                      && ex_mem.rd != 5'd0 && ex_mem.rd == id_ex.rs1;
    assign fwd1_wb  = FORWARD && mem_wb.valid && mem_wb.ctrl.reg_we
                      && mem_wb.rd != 5'd0 && mem_wb.rd == id_ex.rs1;
    assign fwd2_mem = FORWARD && ex_mem.valid && ex_mem.ctrl.reg_we
                      && ex_mem.rd != 5'd0 && ex_mem.rd == id_ex.rs2;
    assign fwd2_wb  = FORWARD && mem_wb.valid && mem_wb.ctrl.reg_we
                      && mem_wb.rd != 5'd0 && mem_wb.rd == id_ex.rs2;
"""
OPS = """    assign alu_a = (id_ex.ctrl.a_sel == rv_pkg::A_PC)   ? id_ex.pc  :
                   (id_ex.ctrl.a_sel == rv_pkg::A_ZERO) ? 32'd0     : ex_rs1_data;
    assign alu_b = (id_ex.ctrl.b_sel == rv_pkg::B_IMM)  ? id_ex.imm : ex_rs2_data;
"""
BUBBLE = "rst || kill || stall || !if_id.valid"        # id_ex 变成 bubble 的条件

# 证明时用：原来的写法照抄一份，和新的每个周期比
NOW = FWD
for k, name in ((3, "fwd1_mem"), (2, "fwd1_wb "), (1, "fwd2_mem"), (0, "fwd2_wb ")):
    NOW = NOW.replace(f"assign {name} = FORWARD && ", f"assign now[{k}] = ")


def early(clear: str = BUBBLE, mem: str = "id_ex", wb: str = "ex_mem") -> str:
    """四个 forwarding 选择提前一个周期算。参数用来生成写错的版本。"""
    hit = lambda s, r: f"{s}.valid && {s}.ctrl.reg_we && {s}.rd != 5'd0 && {s}.rd == {r}"
    return f"""    // 提前一个周期算：现在在 EX 段的（id_ex），下个周期到 MEM 段；在 MEM 段的（ex_mem），到 WB 段
    logic [3:0] soon, fwd_q;
    assign soon[3] = {hit(mem, 'id_rs1')};
    assign soon[2] = {hit(wb, 'id_rs1')};
    assign soon[1] = {hit(mem, 'id_rs2')};
    assign soon[0] = {hit(wb, 'id_rs2')};
    always_ff @(posedge clk) begin
        if ({clear}) fwd_q <= 4'b0000;      // 和 id_ex 一起变成 bubble
        else {' ' * (len(clear) + 1)}fwd_q <= soon;
    end
    assign {{fwd1_mem, fwd1_wb, fwd2_mem, fwd2_wb}} = FORWARD ? fwd_q : 4'b0000;
`ifdef FORMAL
    // 证明时多查一条：提前算好的，每个周期都和现算的一样
    logic [3:0] now;
{NOW}    initial assume (rst);
    always @(posedge clk) if (!rst) a_same: assert (fwd_q == now);
`endif
"""


FLAT = f"""    // ALU 的操作数：用不用 pc 和立即数，译码时就知道，在 ID 段先选好；EX 段只剩“换不换成 forwarding 来的”
    logic [31:0] a_base, b_base;
    logic [1:0]  a_fwd, b_fwd;                            // {{从 MEM 段来, 从 WB 段来}}
    always_ff @(posedge clk) begin
        if ({BUBBLE}) begin
            {{a_base, b_base, a_fwd, b_fwd}} <= '0;
        end else begin
            a_base <= (id_ctrl.a_sel == rv_pkg::A_PC)   ? if_id.pc :
                      (id_ctrl.a_sel == rv_pkg::A_ZERO) ? 32'd0    : id_rs1_data;
            b_base <= (id_ctrl.b_sel == rv_pkg::B_IMM)  ? id_imm   : id_rs2_data;
            a_fwd  <= (id_ctrl.a_sel == rv_pkg::A_RS1 && FORWARD) ? soon[3:2] : 2'b00;
            b_fwd  <= (id_ctrl.b_sel == rv_pkg::B_RS2 && FORWARD) ? soon[1:0] : 2'b00;
        end
    end
    assign alu_a = a_fwd[1] ? ex_mem.result : a_fwd[0] ? mem_wb.wb_data : a_base;
    assign alu_b = b_fwd[1] ? ex_mem.result : b_fwd[0] ? mem_wb.wb_data : b_base;
`ifdef FORMAL
    logic [31:0] a_now, b_now;
{OPS.replace('alu_a', 'a_now').replace('alu_b', 'b_now')}    always @(posedge clk) if (!rst) a_ops: assert (alu_a == a_now && alu_b == b_now);
`endif
"""

VARIANTS: dict[str, tuple[str, list[tuple[str, str]]]] = {
    "early": ("forwarding 的选择提前一个周期算好", [(FWD, early())]),
    "flat": ("再把 ALU 的操作数在 ID 段先选一半", [(FWD, early()), (OPS, FLAT)]),
    "early_stall": ("写错：stall 的那个周期忘了清零", [(FWD, early(clear="rst || kill || !if_id.valid"))]),
    "early_shift": ("写错：忘了下个周期流水线会往前走一段", [(FWD, early(mem="ex_mem", wb="mem_wb"))]),
}


def build(name: str) -> str:
    what, reps = VARIANTS[name]
    text = GOOD.read_text(encoding="utf-8")
    for old, new in reps:
        if text.count(old) != 1:
            sys.exit(f"variants.py：{name} 要换掉的文字在 {GOOD.name} 里出现了 {text.count(old)} 次（应为 1 次）：{old.strip()[:70]}")
        text = text.replace(old, new)
    return f"// core_trap.sv 的一个改法：{what}。由 asic/sta/variants.py 生成，改了哪几行看 make diff-{name}\n" + text


def main(argv: list[str]) -> int:
    if "--diff" in argv:
        k = argv.index("--diff") + 1
        name, base = argv[k], argv[k + 1] if len(argv) > k + 1 else ""
        old = build(base).split("\n", 1)[1] if base else GOOD.read_text(encoding="utf-8")
        for line in difflib.unified_diff(old.splitlines(), build(name).split("\n", 1)[1].splitlines(), f"{base + '/' if base else ''}core_trap.sv", f"{name}/core_trap.sv", lineterm="", n=0):
            print(line)
        return 0
    stale = 0
    for name in VARIANTS:
        f, text = HERE / "rtl" / name / "core_trap.sv", build(name)
        if "--check" in argv:
            if not f.exists() or f.read_text(encoding="utf-8") != text:
                print(f"FAIL  rtl/{name}/core_trap.sv 和现在的 cpu/trap/core_trap.sv 对不上，请运行 make variants")
                stale = 1
            continue
        f.parent.mkdir(parents=True, exist_ok=True)
        if not f.exists() or f.read_text(encoding="utf-8") != text:
            f.write_text(text, encoding="utf-8")
        print(f"rtl/{name}/core_trap.sv")
    if "--check" in argv and not stale:
        print(f"PASS  variants：{len(VARIANTS)} 个改法都是从现在的 core_trap.sv 生成的")
    return stale


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))

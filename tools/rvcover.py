#!/usr/bin/env python3
"""rvcover —— 功能覆盖：一组程序在模拟器上运行时，一些“要紧的情形”各出现了多少次。

用法：python3 tools/rvcover.py [--pipe] a.hex b.hex …      （--pipe：改数第 13 章流水线关心的那一组情形）
作为模块：count(paths) 返回 {情形: 次数}，EVENTS 是全部情形（按显示顺序）；count_pipe / PIPE_EVENTS 是流水线那一组。
这些情形是人挑出来的：每一条都对应处理器里一处容易写错的地方。
"""
from __future__ import annotations

import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import rvsim  # noqa: E402

EVENTS = [
    "执行的指令总数",
    "jalr 的目标地址最低位是 1",
    "jalr 的 rd 和 rs1 是同一个寄存器",
    "目的寄存器是 x0（写入应被丢弃）",
    "分支成立，往回跳",
    "分支成立，往前跳",
    "分支不成立",
    "移位量是 0",
    "移位量是 31",
    "sb / sh 写在一个字的高位字节（偏移 1 – 3）",
    "lb / lh 读到负数（需要符号扩展）",
    "加法有符号溢出",
    "有符号比较的一边是 0x80000000",
    "下一条指令就读刚写的寄存器",
    "取数后下一条指令就用它",
    "存数后下一条指令从同一地址取数",
]


def count(paths: list[str | Path], max_steps: int = 2_000_000) -> dict[str, int]:
    c = dict.fromkeys(EVENTS, 0)
    for path in paths:
        sim = rvsim.Sim()
        if isinstance(path, list):
            sim.load_words(path)             # 已经汇编好的字
        else:
            sim.load_hex(path)
        prev = None                      # (retire, name, fields) of the previous instruction
        while not sim.halted and sim.count < max_steps:
            a, b = None, None
            insn = int.from_bytes(sim.ram[sim.pc:sim.pc + 4], "little") if sim.pc + 4 <= len(sim.ram) else 0
            name, f = rvsim.mnemonic(insn), rvsim.fields(insn)
            if name:
                a, b = sim.x[f.rs1], sim.x[f.rs2]
            r = sim.step()
            c["执行的指令总数"] += 1
            if name is None:
                continue
            reads = set()
            if f.opcode in (rvsim.OP_JALR, rvsim.OP_BRANCH, rvsim.OP_LOAD, rvsim.OP_STORE, rvsim.OP_IMM, rvsim.OP_REG):
                reads.add(f.rs1)
            if f.opcode in (rvsim.OP_BRANCH, rvsim.OP_STORE, rvsim.OP_REG):
                reads.add(f.rs2)
            writes_rd = f.opcode in (rvsim.OP_LUI, rvsim.OP_AUIPC, rvsim.OP_JAL, rvsim.OP_JALR, rvsim.OP_LOAD, rvsim.OP_IMM, rvsim.OP_REG)
            if name == "jalr":
                c["jalr 的目标地址最低位是 1"] += (a + f.imm_i) & 1
                c["jalr 的 rd 和 rs1 是同一个寄存器"] += int(f.rd == f.rs1 and f.rd != 0)
            if writes_rd and f.rd == 0 and insn != 0x13:
                c["目的寄存器是 x0（写入应被丢弃）"] += 1
            if f.opcode == rvsim.OP_BRANCH:
                taken = r.next_pc != (r.pc + 4) & rvsim.MASK
                c["分支不成立"] += int(not taken)
                c["分支成立，往回跳"] += int(taken and r.next_pc < r.pc)
                c["分支成立，往前跳"] += int(taken and r.next_pc > r.pc)
            if name in ("slli", "srli", "srai", "sll", "srl", "sra"):
                sh = f.rs2 if name.endswith("i") else b & 31
                c["移位量是 0"] += int(sh == 0)
                c["移位量是 31"] += int(sh == 31)
            if name in ("sb", "sh") and r.mem_addr & 3:
                c["sb / sh 写在一个字的高位字节（偏移 1 – 3）"] += 1
            if name in ("lb", "lh") and r.rd and r.rd_val >> 31:
                c["lb / lh 读到负数（需要符号扩展）"] += 1
            if name in ("add", "addi"):
                y = f.imm_i & rvsim.MASK if name == "addi" else b
                s = (a + y) & rvsim.MASK
                c["加法有符号溢出"] += int((a >> 31) == (y >> 31) and (s >> 31) != (a >> 31))
            if name in ("slt", "blt", "bge", "slti") and 0x8000_0000 in (a, b if name != "slti" else None):
                c["有符号比较的一边是 0x80000000"] += 1
            if prev is not None:
                p_r, p_name = prev
                if p_r.rd and p_r.rd in reads:
                    c["下一条指令就读刚写的寄存器"] += 1
                    if p_name in rvsim.LOAD.values():
                        c["取数后下一条指令就用它"] += 1
                if p_r.mem_wmask and r.mem_rmask and (p_r.mem_addr & ~3) == (r.mem_addr & ~3):
                    c["存数后下一条指令从同一地址取数"] += 1
            prev = (r, name)
    return c


# ── 第 13 章：流水线关心的情形 ──
# 在模拟器上按“流水线里的位置”来数：一条指令在 EX 段时，MEM 段、WB 段、WB 再往前一格里各是谁。
# 改向之后跟着的两个气泡、取数后使用插进来的一个气泡，都算进去了。
PIPE_EVENTS = [
    "操作数来自 MEM 段的指令（前 1 格）",
    "操作数来自 WB 段的指令（前 2 格）",
    "操作数靠寄存器堆先写后读（前 3 格）",
    "MEM、WB 两段的指令写了同一个寄存器，这一条读它",
    "两个操作数一个来自 MEM 段、一个来自 WB 段",
    "取数后马上使用，当第一个操作数（rs1）",
    "取数后马上使用，当第二个操作数（rs2）",
    "存数指令要存的值来自 MEM 段的指令",
    "分支成立或跳转",
    "读 x0 当第一个操作数，而 WB 段是一条写 x0 的指令",
    "读 x0 当第二个操作数，而 WB 段是一条写 x0 的指令",
]


def _uses(f) -> tuple[bool, bool]:
    return (f.opcode in (rvsim.OP_JALR, rvsim.OP_BRANCH, rvsim.OP_LOAD, rvsim.OP_STORE, rvsim.OP_IMM, rvsim.OP_REG),
            f.opcode in (rvsim.OP_BRANCH, rvsim.OP_STORE, rvsim.OP_REG))


def count_pipe(paths: list, max_steps: int = 2_000_000) -> dict[str, int]:
    c = dict.fromkeys(PIPE_EVENTS, 0)
    writers = (rvsim.OP_LUI, rvsim.OP_AUIPC, rvsim.OP_JAL, rvsim.OP_JALR, rvsim.OP_LOAD, rvsim.OP_IMM, rvsim.OP_REG)
    bubble = (0, False, False)
    for path in paths:
        sim = rvsim.Sim()
        if isinstance(path, list):
            sim.load_words(path)
        else:
            sim.load_hex(path)
        # what sits in MEM, WB and one slot further when the current instruction is in EX (newest first):
        # (register it really writes, is a load, is a non-nop instruction whose destination is x0)
        hist: list[tuple] = [bubble, bubble, bubble]
        while not sim.halted and sim.count < max_steps:
            insn = int.from_bytes(sim.ram[sim.pc:sim.pc + 4], "little") if sim.pc + 4 <= len(sim.ram) else 0
            name, f = rvsim.mnemonic(insn), rvsim.fields(insn)
            a, b = sim.x[f.rs1], sim.x[f.rs2]
            r = sim.step()
            if name is None:
                hist = [bubble] + hist[:2]
                continue
            u1, u2 = _uses(f)

            def source(reg: int) -> int:
                for d, (rd, _, _) in enumerate(hist, 1):
                    if reg and rd == reg:
                        return d
                return 0

            s1, s2 = (source(f.rs1) if u1 else 0), (source(f.rs2) if u2 else 0)
            if hist[0][1] and 1 in (s1, s2):          # load-use: one bubble goes in between, then the data comes from WB
                c[PIPE_EVENTS[5]] += int(s1 == 1)
                c[PIPE_EVENTS[6]] += int(s2 == 1)
                hist = [bubble] + hist[:2]
                s1, s2 = (source(f.rs1) if u1 else 0), (source(f.rs2) if u2 else 0)
            for d in (1, 2, 3):
                c[PIPE_EVENTS[d - 1]] += int(d in (s1, s2))
            if hist[0][0] and hist[0][0] == hist[1][0] and ((u1 and f.rs1 == hist[0][0]) or (u2 and f.rs2 == hist[0][0])):
                c[PIPE_EVENTS[3]] += 1
            c[PIPE_EVENTS[4]] += int({s1, s2} == {1, 2})
            c[PIPE_EVENTS[7]] += int(f.opcode == rvsim.OP_STORE and s2 == 1)
            # the pipeline redirects on every jump and every taken branch, even when the target happens to be pc + 4
            sa, sb = a - (a >> 31 << 32), b - (b >> 31 << 32)
            taken = {"beq": a == b, "bne": a != b, "blt": sa < sb, "bge": sa >= sb, "bltu": a < b, "bgeu": a >= b}.get(name, False)
            redirect = name in ("jal", "jalr") or taken
            c[PIPE_EVENTS[8]] += int(redirect)
            c[PIPE_EVENTS[9]] += int(u1 and f.rs1 == 0 and hist[1][2])
            c[PIPE_EVENTS[10]] += int(u2 and f.rs2 == 0 and hist[1][2])
            me = (r.rd, name in rvsim.LOAD.values(), f.opcode in writers and f.rd == 0 and insn != 0x13)
            hist = ([bubble, bubble, me] if redirect else [me] + hist[:2])
    return c


if __name__ == "__main__":
    pipe = "--pipe" in sys.argv
    files = [a for a in sys.argv[1:] if a != "--pipe"]
    result = count_pipe(files) if pipe else count(files)
    for name in (PIPE_EVENTS if pipe else EVENTS):
        print(f"{result[name]:8d}  {name}")

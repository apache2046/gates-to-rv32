#!/usr/bin/env python3
"""一次 trap 的来回，逐步拆开：每一步是谁做的（硬件还是一条指令），做完之后相关的寄存器各是什么。

用法：python3 -B steps.py 名字 [--json]      先 make cosim-名字：中断落在哪一条指令上，要看处理器的记录
名字：ecall illegal misalign timer。页面上的分步演示用的就是这里的数据。

办法：模拟器跟着处理器的记录一条一条往前走，每走一条都核对地址和写回的值；处理器说“这里进了中断”，模拟器就在同一个地方进。
进 trap 那一下，指令本身什么也没有做，所以单独算一步，记在硬件账上。
"""
from __future__ import annotations

import argparse
import json
import re
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "tools"))
import rvasm  # noqa: E402
import rvsim  # noqa: E402

# 从哪条指令（标号或源文件里的一段文字）的前面开始演示，返回之后再多看几步
SCENES = {"ecall": ("li    a0, 1", 1), "illegal": ("li    a0, 0", 1), "misalign": ("lw    a1, 1(t2)", 2), "timer": ("", 3)}


def scene(name: str) -> dict:
    text = Path(f"prog/{name}.s").read_text(encoding="utf-8")
    asm = rvasm.Assembler(0, False, name)
    asm.scan(text)
    asm.layout()
    img = asm.emit()
    line_of: dict[int, int] = {}
    for st in asm.stmts["text"]:
        addr = asm.start["text"] + st.offset
        for size in st.sizes:
            line_of[addr] = st.line
            addr += size
    source = text.split("\n")

    sim = rvsim.Sim("small", "rv32i_zicsr_zicntr")
    sim.load_words(img.words)
    steps: list[dict] = []

    def state() -> dict:
        st = sim.csr["mstatus"]
        return {"pc": sim.pc, "mie": st >> 3 & 1, "mpie": st >> 7 & 1, "mepc": sim.csr["mepc"], "mcause": sim.csr["mcause"],
                "mtval": sim.csr["mtval"], "mtvec": sim.csr["mtvec"]}

    def add(kind: str, pc: int, before: dict, **more) -> None:
        now = state()
        steps.append({"kind": kind, "at": pc, "line": line_of[pc], "new": [k for k in now if now[k] != before[k]], **now, **more})

    for row in Path(f"build/{name}.trace").read_text(encoding="utf-8").split("\n"):
        w = row.split()
        if not w:
            continue
        mark = re.search(r" I([0-9a-f]+)$", row)
        if mark:                                              # 中断：借了这条指令的位置，它没有执行
            old, before = sim.pc, state()
            sim._enter_trap(rvsim.INTERRUPT | int(mark.group(1), 16), 0)
            add("irq", old, before, insn=rvsim.disasm(int(sim_word(img, old), 16), old), cause=int(mark.group(1), 16))
        pc, before = sim.pc, state()
        r = sim.step(irq=0, seen=int(w[3], 16) if w[3] != "xxxxxxxx" else None)
        if pc != int(w[0], 16) or r.insn != int(w[1], 16) or (r.rd and r.rd_val != int(w[3], 16)):
            raise SystemExit(f"{name}：第 {len(steps)} 步和处理器的记录对不上：{row}")
        kind = "exc" if r.trap is not None else "mret" if r.insn == 0x3020_0073 else "insn"
        add(kind, pc, before, insn=rvsim.disasm(r.insn, pc), cause=r.trap, rd=rvsim.ABI[r.rd] if r.rd else "", val=r.rd_val if r.rd else 0,
            mem=f"{r.mem_addr:08x}" if r.mem_wmask else "", put=f"{r.mem_wdata:x}" if r.mem_wmask else "")

    first, after = SCENES[name]
    hits = [i for i, s in enumerate(steps) if s["kind"] in ("exc", "irq")]
    start = next(i for i, s in enumerate(steps) if first in source[s["line"] - 1]) if first else hits[0] - 3
    if start > hits[0]:
        raise SystemExit(f"{name}：开始演示的地方在第一次 trap 之后")
    back = next(i for i, s in enumerate(steps) if i > hits[0] and s["kind"] == "mret")
    part = steps[start:back + 1 + after]
    used = sorted({s["line"] for s in part})
    lo, hi = used[0], used[-1]
    keep = [n for n in range(lo, hi + 1) if source[n - 1].strip() and not source[n - 1].lstrip().startswith(("#", ".equ"))]
    lines = [[n, source[n - 1].split("#")[0].rstrip()] for n in keep if source[n - 1].split("#")[0].strip()]
    shown, where = {n for n, _ in lines}, {}
    for addr, n in line_of.items():
        if n in shown:
            where.setdefault(n, addr)                         # 一行可能是两条指令（伪指令），记第一条的地址
    return {"name": name, "lines": [[n, t, where.get(n)] for n, t in lines], "steps": part, "handler": back - hits[0] - 1}


def sim_word(img, addr: int) -> str:
    return f"{img.words[addr >> 2]:08x}"


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("names", nargs="+", choices=sorted(SCENES))
    ap.add_argument("--json", action="store_true")
    a = ap.parse_args()
    data = [scene(n) for n in a.names]
    if a.json:
        print(json.dumps(data, ensure_ascii=False, separators=(",", ":")))
        return 0
    word = {"insn": "指令", "exc": "硬件：异常", "irq": "硬件：中断", "mret": "指令和硬件：返回"}
    for d in data:
        print(f"── {d['name']} ──")
        for s in d["steps"]:
            print(f"{s['at']:04x}  {s['insn']:<26} {word[s['kind']]:<12} → pc={s['pc']:04x} MIE={s['mie']} MPIE={s['mpie']} "
                  f"mepc={s['mepc']:x} mcause={s['mcause']:x} mtval={s['mtval']:x}  变了：{' '.join(s['new'])} {s.get('rd', '')}")
    return 0


if __name__ == "__main__":
    sys.exit(main())

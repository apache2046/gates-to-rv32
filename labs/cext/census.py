#!/usr/bin/env python3
"""给真实的程序做一次“指令普查”：哪些指令最常见，哪些能写成 16 位，不能的又是为什么。

    python3 census.py what [程序 …]      每种指令占多少，其中多少能压缩。看的是没有用 C 扩展编译的程序（rv32im）
    python3 census.py why  [程序 …]      不能压缩的那些，卡在哪一条规矩上
    python3 census.py regs [程序 …]      32 个寄存器各用了多少次
    python3 census.py size [程序 …]      同样的源文件用 rv32im 和 rv32imc 各编译一份：大小、16 位指令的比例、每条指令要取几个字节
    加 --json 输出给画图脚本用的数据

前三种默认看 C 标准库 newlib，整个链接成一个文件，十来万条指令；size 默认看 cpu/bench 里的十二个程序，再加上标准库。
"""
from __future__ import annotations

import json
import re
import subprocess
import sys
from collections import Counter
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
sys.path[:0] = [str(ROOT / "tools"), str(ROOT / "cpu/bench")]
import build as bench  # noqa: E402
import rv_rvc  # noqa: E402
import rvsim  # noqa: E402
from env import tool_env  # noqa: E402

START, STOP = "00102013", "00202013"                         # rt_start、rt_stop 的机器码：只数它们之间执行的
HAVE = {row.like for row in rv_rvc.ROWS}                     # 有 16 位写法的那些指令


def image(name: str, isa: str) -> Path:
    """编译好的程序。libc 是整个标准库：随工具链来的 .a 里地址和调用都还没有填，要链接过才是最后的样子"""
    if name != "libc":
        return bench.build(name, isa)
    out = Path("build") / f"libc_{isa}.elf"
    if not out.exists():
        out.parent.mkdir(exist_ok=True)
        subprocess.run(["riscv-none-elf-gcc", f"-march={isa}_zicsr_zifencei", "-mabi=ilp32", "-nostartfiles", "-static", "-Wl,--whole-archive", "-lc", "-Wl,--no-whole-archive", "-lgcc",
                        "-Wl,--unresolved-symbols=ignore-all", "-Wl,-z,muldefs", "-Wl,--entry=0", "-o", str(out)], env=tool_env(), check=True, capture_output=True)
    return out


def code(name: str, isa: str) -> list[tuple[int, int, int]]:
    """程序里的全部指令：(地址, 机器码, 占几个字节)"""
    out = subprocess.run(["riscv-none-elf-objdump", "-d", str(image(name, isa))], env=tool_env(), capture_output=True, text=True, check=True).stdout
    found = re.findall(r"^\s*([0-9a-f]+):\t([0-9a-f]{4}|[0-9a-f]{8})\s", out, re.M)
    return [(int(a, 16), int(c, 16), len(c) // 2) for a, c in found]


def fields(raw: int) -> tuple[str, int, int, int, int] | None:
    """拆开一条 32 位指令，没有的字段填 0：机器码的那几位其实是立即数"""
    i = rvsim.decode(raw)
    if i is None:
        return None
    kind = rvsim.INSNS[i.name][0]
    return (i.name, 0 if kind in "SB" else i.rd, 0 if kind in "UJ" else i.rs1, i.rs2 if kind in ("R", "S", "B") else 0, i.imm if kind != "R" else 0)


def why(f: tuple[str, int, int, int, int]) -> str:
    """能压缩返回空串；不能就一条一条地放宽规矩，看放宽哪一条之后就行了"""
    name, rd, rs1, rs2, imm = f
    if rv_rvc.compress(*f) is not None:
        return ""
    if name not in HAVE:
        return "没有对应的 16 位指令"
    easy = {"lui": 1 << 12, "addi": 4, "andi": 4}.get(name, 8)
    if rv_rvc.compress(name, rd, rs1, rs2, easy) is not None:
        return "立即数太大"
    if name in ("beq", "bne") and rs1 and rs2:
        return "分支要比较两个寄存器"
    # 把用到的寄存器换成 x8、x9、x10 …：谁和谁相同照旧，零号和栈指针不换
    new: dict[int, int] = {}
    a, b, c = (r if r in (0, 2) else new.setdefault(r, 8 + len(new)) for r in (rd, rs1, rs2))
    if rv_rvc.compress(name, a, b, c, imm) is not None:
        return "寄存器不在 x8 – x15 里"
    if rv_rvc.compress(name, a, b, c, easy) is not None:
        return "立即数和寄存器都不合适"
    return "结果写到第三个寄存器"


def what(names: list[str]) -> list[dict]:
    total, small, reasons = Counter(), Counter(), Counter()
    for n in names:
        for _, raw, size in code(n, "rv32im"):
            f = fields(raw) if size == 4 else None
            if f:
                r = why(f)
                total[f[0]] += 1
                small[f[0]] += not r
                reasons[r] += 1
    return [{"insns": [[k, v, small[k]] for k, v in total.most_common()], "why": reasons.most_common()}]


def regs(names: list[str]) -> list[int]:
    used = [0] * 32
    for n in names:
        for _, raw, size in code(n, "rv32im"):
            f = fields(raw) if size == 4 else None
            if f:
                kind = rvsim.INSNS[f[0]][0]
                for r in ([f[1]] if kind not in "SB" else []) + ([f[2]] if kind not in "UJ" else []) + ([f[3]] if kind in ("R", "S", "B") else []):
                    used[r] += 1
    return used


def executed(name: str, isa: str) -> tuple[int, int]:
    """(执行了几条, 其中几条是 16 位的)，只数计时的那一段"""
    lines = Path("build") / f"{name}_{isa}.lines"
    lines.parent.mkdir(exist_ok=True)
    subprocess.run([str(ROOT / "iss/build/iss"), "--isa", f"{isa}_zicsr_zifencei_zicntr", "--quiet", "--lines", str(lines), str(bench.build(name, isa))],
                   check=True, stdout=subprocess.DEVNULL)
    n = short = 0
    on = False
    with open(lines) as f:
        for line in f:
            insn = line[9:17]
            if insn == START:
                on = True
            elif insn == STOP:
                break
            elif on:
                n += 1
                short += int(insn, 16) & 3 != 3
    lines.unlink()
    return n, short


def size(names: list[str]) -> list[dict]:
    rows = []
    for n in names:
        row = {"name": n}
        for isa in ("rv32im", "rv32imc"):
            c = code(n, isa)
            ran, short = executed(n, isa) if n != "libc" else (0, 0)
            row[isa] = {"bytes": sum(s for _, _, s in c), "insns": len(c), "short": sum(s == 2 for _, _, s in c), "ran": ran, "ran_short": short}
        rows.append(row)
    return rows


def main() -> int:
    if len(sys.argv) < 2 or sys.argv[1] not in ("what", "why", "regs", "size"):
        print(__doc__)
        return 2
    mode, names = sys.argv[1], [a for a in sys.argv[2:] if not a.startswith("-")] or ([*bench.PROGRAMS, "libc"] if sys.argv[1] == "size" else ["libc"])
    data = {"what": what, "why": what, "regs": regs, "size": size}[mode](names)
    if "--json" in sys.argv:
        print(json.dumps(data, ensure_ascii=False))
        return 0
    if mode in ("what", "why"):
        insns, reasons = data[0]["insns"], data[0]["why"]
        n = sum(v for _, v, _ in insns)
        if mode == "what":
            print(f"{'、'.join(names)}：{n:,} 条指令\n指令     占全部   其中能压缩")
            for k, v, s in insns[:16]:
                print(f"{k:<7}{100 * v / n:7.1f}%{100 * s / v:10.0f}%")
            print(f"合计   {100:7.1f}%{100 * sum(s for _, _, s in insns) / n:10.0f}%")
        else:
            left = sum(v for r, v in reasons if r)
            print(f"{n:,} 条里有 {left:,} 条写不成 16 位，卡在：")
            for r, v in reasons:
                if r:
                    print(f"{100 * v / left:6.1f}%  {r}")
    elif mode == "regs":
        n = sum(data)
        for k in sorted(range(32), key=lambda r: -data[r])[:16]:
            print(f"x{k:<3}{rvsim.ABI[k]:<5}{100 * data[k] / n:6.1f}%" + ("   ← 三位的寄存器号够得着" if 8 <= k < 16 else ""))
        print(f"x8 – x15 一共 {100 * sum(data[8:16]) / n:.1f}%；x0、ra、sp 一共 {100 * sum(data[:3]) / n:.1f}%")
    else:
        print("            rv32im      rv32imc     小了    16 位的指令      每条要取几个字节")
        print("            字节        字节                写着的  执行的   rv32im  rv32imc")
        for r in data:
            a, b = r["rv32im"], r["rv32imc"]
            print(f"{r['name']:<12}{a['bytes']:>6}{b['bytes']:>12}{100 * (1 - b['bytes'] / a['bytes']):>9.0f}%{100 * b['short'] / b['insns']:>10.0f}%"
                  + (f"{100 * b['ran_short'] / b['ran']:>7.0f}%{4:>10.2f}{4 - 2 * b['ran_short'] / b['ran']:>9.2f}" if b["ran"] else ""))
    return 0


if __name__ == "__main__":
    sys.exit(main())

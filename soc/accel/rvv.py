#!/usr/bin/env python3
"""让编译器自己用向量指令（V 扩展）做 int8 点积，看它写出了什么；再在向量寄存器长短不同的机器上跑同一个程序。

    python3 -B rvv.py        打印最里层的循环；装了 Sail 的话，在 128、256、512 位的机器上各跑一遍

课程的处理器没有 V 扩展，跑不了这个程序。跑它的是 RISC-V 官方的 Sail 模型，它只管结果对不对，不管要几个周期，所以这里只数指令。
没有装 Sail 也能看到前一半。安装：python3 tools/rv_sail.py --install
"""
from __future__ import annotations

import re
import subprocess
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parents[1] / "tools"))
import rv_sail  # noqa: E402
from env import riscv_prefix, tool_env  # noqa: E402

B = HERE / "build"


def run(cmd: list[str]) -> str:
    p = subprocess.run(cmd, cwd=HERE, env=tool_env(), stdin=subprocess.DEVNULL,
                       stdout=subprocess.PIPE, stderr=subprocess.STDOUT, text=True)
    if p.returncode:
        sys.exit(f"{' '.join(cmd)}\n{p.stdout}")
    return p.stdout


def build(name: str, march: str) -> dict:
    """编译成 build/rvv_<name>.elf。code 是函数 dot 的反汇编 {地址: 指令}，back 是循环末尾往回跳的那一条的地址"""
    pre, elf = riscv_prefix(), B / f"rvv_{name}.elf"
    # -n：不按页对齐，否则文件头会被放到 0x80000000 前面，那里没有内存
    run([f"{pre}gcc", f"-march={march}", "-mabi=ilp32", "-O3", "-ffreestanding", "-nostdlib", "-Wl,-n,-Ttext=0x80000000",
         "-Wl,--defsym=_stack=0x80010000", "-Wl,--no-warn-rwx-segments", "rvv_dot.c", "-o", str(elf)])
    text = run([f"{pre}objdump", "-d", "--no-show-raw-insn", "--disassemble=dot", str(elf)])
    code = {int(a, 16): re.sub(r"\s+", " ", t).strip()
            for a, t in re.findall(r"^\s*([0-9a-f]+):\s+(.*)$", text, re.M)}
    jumps = {a: int(m[1], 16) for a, t in code.items() if (m := re.match(r"b\w+ .*?([0-9a-f]{8}) <", t))}
    back = next(a for a, to in jumps.items() if to < a)
    done = int(re.search(r"^(\w+) \w done$", run([f"{pre}nm", str(elf)]), re.M)[1], 16)
    return {"elf": elf, "code": code, "top": jumps[back], "back": back, "done": done}


def sail(prog: dict, bits: int) -> tuple[int, int, int]:
    """在向量寄存器 bits 位的机器上跑：(dot 的返回值, dot 执行了几条指令, 循环走了几圈)"""
    trace = B / f"rvv_{bits}.trace"
    trace.unlink(missing_ok=True)
    run([str(rv_sail.simulator()), "--config", str(rv_sail.HOME / f"share/sail-riscv/config/rv32d_v{bits}_e64.json"),
         "--trace-instr", "--trace-gpr", "--trace-output", str(trace),
         "--inst-limit", "100000", "--stop-at-pc", f"{prog['done']:#x}", str(prog["elf"])])
    count = rounds = value = 0
    inside = False
    for line in trace.read_text().splitlines():
        if m := re.match(r"\[\d+\] \[\w\]: 0x(\w+) ", line):
            pc = int(m[1], 16)
            inside = pc in prog["code"]
            count, rounds = count + inside, rounds + (pc == prog["back"])
        elif inside and (m := re.match(r"x10 <- 0x(\w+)", line)):
            value = int(m[1], 16)                                    # 最后一次写 a0，就是返回值
    return value - (value >> 31 << 32), count, rounds


def main() -> int:
    B.mkdir(exist_ok=True)
    plain, vector = build("plain", "rv32imc_zicsr"), build("v", "rv32imcv_zicsr")
    if not any(t.startswith("vsetvli") for t in vector["code"].values()):
        print("FAIL  这个编译器没有写出向量指令，换成课程安装的那个 gcc")
        return 1
    print("gcc -O3 -march=rv32imcv，最里层的循环：")
    for a, t in vector["code"].items():
        if vector["top"] <= a <= vector["back"]:
            print("    " + re.sub(r"[0-9a-f]{8} <.*", "回到第一条", t))
    if not rv_sail.simulator():
        print("没有装 Sail，后面的运行跳过。安装：python3 tools/rv_sail.py --install")
        return 0
    want, count, rounds = sail(plain, 128)
    print(f"100 对数，不用向量指令    和 {want}  {count:4} 条指令  {rounds:3} 圈")
    for bits in (128, 256, 512):
        got, count, rounds = sail(vector, bits)
        print(f"向量寄存器 {bits} 位         和 {got}  {count:4} 条指令  {rounds:3} 圈")
        if got != want:
            print("FAIL  和不一样")
            return 1
    print("PASS  三台机器跑的是同一个文件，和都一样")
    return 0


if __name__ == "__main__":
    sys.exit(main())

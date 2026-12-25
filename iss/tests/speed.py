#!/usr/bin/env python3
"""量模拟器的速度（在 iss/ 里运行 make speed）。

三个小程序：排序（读写和分支多）、CRC（移位和分支多）、矩阵乘法（乘法和读多），各跑几千万到一亿多条指令，不带 --trace。
再量逐条对照类核对一条指令要多少时间。量的是占用处理器的时间，不是墙上的钟：电脑同时在忙别的，结果也差得不多。
每个跑三次，取最快的一次。
"""
from __future__ import annotations

import re
import resource
import subprocess
import sys
import tempfile
from pathlib import Path

ISS_DIR = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ISS_DIR.parent / "tools"))
import rvasm  # noqa: E402

TARGET = 50                                    # 每秒至少多少百万条指令
END = """
    li t0, 0x00100000
    li t1, 0x5555
    sw t1, 0(t0)
    .data
    .align 4
buf: .zero 16384
"""
PROGRAMS = {
    "排序": """
    li s0, 30                   # 重复 30 遍：填 1000 个伪随机数，再做插入排序
again: la a0, buf
    li a1, 1000
    li t0, 12345
fill: slli t1, t0, 13           # xorshift32
    xor t0, t0, t1
    srli t1, t0, 17
    xor t0, t0, t1
    slli t1, t0, 5
    xor t0, t0, t1
    sw t0, 0(a0)
    addi a0, a0, 4
    addi a1, a1, -1
    bnez a1, fill
    la a0, buf
    addi a2, a0, 4              # a2：正要插进去的那个数
    addi a3, a0, 2000
    addi a3, a3, 2000
outer: lw t0, 0(a2)
    mv a4, a2
inner: beq a4, a0, place
    lw t1, -4(a4)
    ble t1, t0, place
    sw t1, 0(a4)
    addi a4, a4, -4
    j inner
place: sw t0, 0(a4)
    addi a2, a2, 4
    bne a2, a3, outer
    addi s0, s0, -1
    bnez s0, again
""",
    "CRC": """
    li s0, 160                  # 160 遍，每遍 16 KiB，一位一位地算 CRC-32
    li a5, 0xEDB88320
    li a0, -1
again: la a1, buf
    li a2, 16384
byte: lbu t0, 0(a1)
    xor a0, a0, t0
    li t1, 8
bit: andi t2, a0, 1
    srli a0, a0, 1
    beqz t2, skip
    xor a0, a0, a5
skip: addi t1, t1, -1
    bnez t1, bit
    addi a1, a1, 1
    addi a2, a2, -1
    bnez a2, byte
    addi s0, s0, -1
    bnez s0, again
""",
    "矩阵乘法": """
    li s0, 400                  # 400 遍 32 × 32 的矩阵乘法 C = A × B
again: la a0, buf               # A；B 在 A 后面 4096 字节，C 再后面 4096
    li a3, 32                   # 行
row: li a4, 32                  # 列
    la a1, buf
    li t6, 4096
    add a1, a1, t6
    add t5, a0, t6
    add t5, t5, t6              # C 的这一行
col: mv t0, a0
    mv t1, a1
    li t2, 32
    li t3, 0
dot: lw t4, 0(t0)
    lw a6, 0(t1)
    mul t4, t4, a6
    add t3, t3, t4
    addi t0, t0, 4
    addi t1, t1, 128
    addi t2, t2, -1
    bnez t2, dot
    sw t3, 0(t5)
    addi t5, t5, 4
    addi a1, a1, 4
    addi a4, a4, -1
    bnez a4, col
    addi a0, a0, 128
    addi a3, a3, -1
    bnez a3, row
    addi s0, s0, -1
    bnez s0, again
""",
}


def run(*cmd) -> str:
    p = subprocess.run([str(c) for c in cmd], cwd=ISS_DIR, stdin=subprocess.DEVNULL,
                       capture_output=True, text=True)
    if p.returncode:
        sys.exit(f"FAIL  {' '.join(map(str, cmd))}\n{p.stdout}{p.stderr}")
    return p.stdout


def cpu_seconds() -> float:
    return resource.getrusage(resource.RUSAGE_CHILDREN).ru_utime


def main() -> int:
    slowest = 1e9
    with tempfile.TemporaryDirectory() as tmp:
        for name, text in PROGRAMS.items():
            for compress in (False, True):
                img = rvasm.assemble(text + END, 0x8000_0000, name, compress)
                f = Path(tmp) / "p.hex"
                f.write_text("".join(f"{w:08x}\n" for w in img.words))
                best, count = 0.0, 0
                for _ in range(3):
                    before = cpu_seconds()
                    count = int(re.search(r"共执行 (\d+) 条指令", run("build/iss", f)).group(1))
                    best = max(best, count / (cpu_seconds() - before) / 1e6)
                slowest = min(slowest, best)
                print(f"  {name}{'（压缩指令）' if compress else ''}：{count / 1e6:.0f} 百万条指令，"
                      f"每秒 {best:.0f} 百万条")
        print("  " + run("build/test_lockstep", "speed", f).strip())
    print(f"{'PASS' if slowest > TARGET else 'FAIL'}  最慢的一个每秒 {slowest:.0f} 百万条（目标 {TARGET}）")
    return slowest <= TARGET


if __name__ == "__main__":
    sys.exit(main())

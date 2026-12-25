#!/usr/bin/env python3
"""检查练习 firmware：先在模拟器上，再在芯片上，看内核能不能报出这台机器的名字。    t_firmware.py 映像.elf 仿真程序"""
import re
import subprocess
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[3] / "tools"))
from env import iss_bin  # noqa: E402

image, sim = sys.argv[1:]
WANT = "Machine model: soc_top"


def run(cmd: list[str]) -> str:
    p = subprocess.run(cmd, stdout=subprocess.PIPE, stderr=subprocess.STDOUT, stdin=subprocess.DEVNULL)
    return p.stdout.decode("utf-8", "replace").replace("\r", "")


iss = run(["build/lab", "--until", WANT, "--max", "3M", image])
if WANT not in iss:
    pc = re.search(r"pc = (0x[0-9a-f]+)", iss)
    print(f"模拟器：执行了 3 百万条指令，还没有等到“{WANT}”，停在 {pc[1] if pc else '?'}")
    print("  停在 0x8000_0000 或者 0x8038_0000 附近：还在兜圈子，内核开头的 8 个字节没有还回去")
    print("  停在别处：内核已经开始跑了，可是没找到设备树。a1 里放的是什么？")
    print("FAIL  firmware：模拟器上就没有启动")
    sys.exit(1)
print(f"ok    模拟器：等到了“{WANT}”")

# 跳进内核之前，a0 写过没有。不写，模拟器里它碰巧是 0，照样能启动
trace, a0 = "build/ex_firmware.trace", None
subprocess.run([str(iss_bin()), "--ram", "64M", "--quiet", "--max", "2000", "--lines", trace, image], stdout=subprocess.DEVNULL, stdin=subprocess.DEVNULL)
with open(trace, encoding="ascii") as f:
    for k, line in enumerate(f):
        pc, _, rd, value, *_ = line.split()
        if k and pc == "80000000":                          # 第二次来到这里，就是进内核了
            break
        if rd == "x10":
            a0 = int(value, 16)
if a0 != 0:
    print("FAIL  firmware：" + ("进内核之前没有给 a0 写过值。复位以后寄存器里是几，没有人保证" if a0 is None else f"进内核的时候 a0 是 {a0:#x}") + "；它应当是这颗 hart 的编号，从 mhartid 读")
    sys.exit(1)
print("ok    a0 是 hart 的编号")

rtl = run([sim, "--lockstep", "--until", WANT, "--max", "6M", "--stuck", "200K", image])
if WANT not in rtl:
    lines = rtl.strip().split("\n")
    at = next((k for k, t in enumerate(lines) if "不一致" in t), max(0, len(lines) - 3))
    print("\n".join("      " + t for t in lines[at:at + 4]))
    print("FAIL  firmware：同一个映像，芯片取到的指令和模拟器的不一样。模拟器没有 cache；芯片上，写进内存的指令要怎样才能让取指那一边看到？")
    sys.exit(1)
print(f"ok    芯片：逐条对照，等到了“{WANT}”")
print("PASS  firmware")

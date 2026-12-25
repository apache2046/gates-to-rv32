#!/usr/bin/env python3
"""把 Linux 需要的东西一样一样拿掉，或者把设备树写错一行，看它能走到哪里。每一种都在指令集模拟器上真的启动一次，一两秒。

    python3 -B whatif.py missing          处理器和平台少了什么              （make missing）
    python3 -B whatif.py tree             设备树写错了什么                  （make wrong）
    python3 -B whatif.py missing timer    只跑这一种，打印它最后的 40 行输出
    python3 -B whatif.py --list           有哪些

每一种都写着应当看到什么；看到的不是这样，就报 FAIL。
"""
from __future__ import annotations

import re
import subprocess
import sys
import tempfile
from pathlib import Path

import dts

HERE = Path(__file__).resolve().parent
ISA = "rv32imacu_zicsr_zifencei_zicntr"
ALL = r"reboot: Power down"                      # 走完了全程：启动、登录、执行命令、关机


def ram(size: str) -> tuple[list[str], list[str]]:
    """内存真的只有这么大，设备树也照实说"""
    n = int(size[:-1]) << 20
    return ["--ram", size], [f"/memory@80000000:reg=<0 0x80000000 0 {n:#x}>"]


# 名字: (说明, 给 lab 的选项, 设备树改哪几行, 去掉哪几行, 应当看到（正则，全部都要有）, 不应当看到)
MISSING = {
    "none": ("什么都不少", [], [], [], [ALL], []),
    "A": ("没有 A 扩展（原子指令）", ["--isa", ISA.replace("a", "", 1), "--first", "3", "--max", "3M"], [], [], [r"amoor\.w.*非法指令"], ["Linux version"]),
    "M": ("没有 M 扩展（乘除法）", ["--isa", ISA.replace("m", "", 1), "--first", "3", "--max", "3M"], [], [], [r"\bdiv .*非法指令"], ["Linux version"]),
    "C": ("没有 C 扩展（压缩指令）", ["--isa", ISA.replace("c", "", 1)], [], [], [ALL], []),
    "U": ("没有 U 模式", ["--isa", ISA.replace("u", "", 1), "--first", "2"], [], [], ["Oops - environment call from M-mode", "Attempted to kill init"], [ALL]),
    "soft": ("剪断软件中断的线", ["--cut", "soft"], [], [], [ALL], []),
    "timer": ("剪断定时器中断的线", ["--cut", "timer"], [], [], ["Run /init as init process"], ["Welcome to Buildroot"]),
    "uart": ("剪断串口中断的线", ["--cut", "uart"], [], [], ["Run /init as init process"], ["Welcome to Buildroot"]),
    "ram16": ("内存只有 16 MiB", *ram("16M"), [], [ALL], []),
    "ram12": ("内存只有 12 MiB", *ram("12M"), [], ["Welcome to Buildroot", "Unable to allocate RAM for process"], [ALL]),
    "ram8": ("内存只有 8 MiB", *ram("8M"), [], ["No working init found"], ["Welcome to Buildroot"]),
}
TREE = {
    "memory": ("内存写成 128 MiB，其实只有 64 MiB", [], ["/memory@80000000:reg=<0 0x80000000 0 0x8000000>"], [], [r"Oops - store \(or AMO\) access fault"], ["Memory:"]),
    "cells": ("根节点的 #size-cells 写成 1", [], ["/:#size-cells=<1>"], [], [r"Oops - store \(or AMO\) access fault", "badaddr: 00000000"], ["Memory:"]),
    "clock": ("timebase-frequency 多写一个 0", [], ["/cpus:timebase-frequency=<100000000>"], [], [ALL], []),
    "irq": ("串口的中断写成 11 号", [], ["/soc/serial@10000000:interrupts=<11>"], [], ["ttyS0 at MMIO", "Run /init as init process"], ["Welcome to Buildroot"]),
    "compatible": ('串口的 compatible 写成 "ns16550b"', [], ['/soc/serial@10000000:compatible="ns16550b"'], [], ["unable to open an initial console"], ["ttyS0 at MMIO", "Welcome"]),
    "bus": ('/soc 没有 compatible = "simple-bus"', [], [], ["/soc:compatible"], ["unable to open an initial console"], ["ttyS0 at MMIO", "Welcome"]),
    "clint": ("没有 clint 这个节点", [], [], ["/soc/clint@2000000"], ["Oops - load access fault", "badaddr: 00000000", r"停在 wfi"], ["Welcome"]),
    "plic": ("PLIC 的中断线写成接在 9 号上", [], ["/soc/interrupt-controller@c000000:interrupts-extended=<&cpu_intc 9>"], [], ["with 0 handlers for 1 contexts", "Oops - load access fault"], ["Welcome"]),
    "poweroff": ("没有 poweroff 这个节点", [], [], ["/poweroff"], ["reboot: System halted"], [ALL]),
}


def boot(options: list[str], sets: list[str], drops: list[str], script: str = "session.txt") -> tuple[int, str]:
    with tempfile.TemporaryDirectory() as tmp:
        tree = Path(tmp) / "tree.dtb"
        tree.write_bytes(dts.build((HERE / "soc.dts").read_text(encoding="utf-8"), "soc.dts", sets, drops))
        limit = [] if "--max" in options else ["--max", "150M"]
        p = subprocess.run([HERE / "build/lab", "--script", HERE / script, *limit, *options, "--load", f"{tree}@0x80380040", HERE / "build/linux.elf"],
                           stdout=subprocess.PIPE, stderr=subprocess.STDOUT, stdin=subprocess.DEVNULL, cwd=HERE)
    return p.returncode, re.sub(r"\x1b\[[0-9;]*m", "", p.stdout.decode("utf-8", "replace").replace("\r", ""))


def ending(text: str) -> tuple[list[str], str]:
    """屏幕上最后几行有用的字，和 lab 的结束语"""
    lines = [t for t in text.split("\n") if t.strip()]
    end = next((k for k, t in enumerate(lines) if "执行了" in t and "处理器时间" in t), len(lines) - 1)
    screen = [t for t in lines[:end] if not t.startswith("[异常]")]
    why, _, count = lines[end].partition("：执行了 ")
    return screen, f"{why}，一共执行了 {int(count.split()[0]):,} 条指令".replace(",", " ")


def telling(screen: list[str], want: list[str]) -> list[str]:
    """挑出说明问题的那几行：应当看到的，加上最后一行"""
    screen = [t for t in screen if "---[ end" not in t and "] [<" not in t]            # 调用关系和结尾的重复不算
    keep = [t for t in screen if any(re.search(w, t) for w in want)][:3]
    if screen and screen[-1] not in keep:
        keep.append(screen[-1])
    return [t if len(t) < 130 else t[:127] + "…" for t in keep]


def one(name: str, case, full: bool = False) -> bool:
    title, options, sets, drops, want, forbid = case
    code, text = boot(options, sets, drops)
    screen, end = ending(text)
    bad = [f"没有出现 {w}" for w in want if not re.search(w, text)] + [f"不该出现 {f}" for f in forbid if re.search(f, text)]
    if full:
        print("\n".join(text.rstrip().split("\n")[-40:]))
    else:
        print(f"── {title}" + "".join(f"\n     改成 {s.split(':', 1)[1]}" if s.count(":") else "" for s in sets if name not in ("ram16", "ram12", "ram8")))
        for t in re.findall(r"\[异常\] .*", text)[:3]:
            print("   " + t)
        for t in telling(screen, want) or ["（屏幕上什么也没有）"]:
            print("   " + t)
        print("   " + end)
    if bad:
        print(f"   FAIL  {name}：{'；'.join(bad)}")
    return not bad


def main() -> int:
    args = sys.argv[1:]
    groups = {"missing": MISSING, "tree": TREE}
    if args == ["--list"]:
        for g, cases in groups.items():
            print(g + "\n" + "\n".join(f"    {k:<12}{v[0]}" for k, v in cases.items()))
        return 0
    if not args or args[0] not in groups or any(a not in groups[args[0]] for a in args[1:]):
        print(__doc__)
        return 2
    cases = groups[args[0]]
    ok = [one(k, v, len(args) == 2) for k, v in cases.items() if k in (args[1:] or cases)]
    print(f"\n{'PASS' if all(ok) else 'FAIL'}  {len(ok)} 种情形，{sum(ok)} 种和预期的一样")
    return 0 if all(ok) else 1


if __name__ == "__main__":
    sys.exit(main())

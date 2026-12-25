#!/usr/bin/env python3
"""make check 用：这个目录里的东西是不是都还好用。每一项都同时查“该成的成了”和“该坏的坏了”。完整的启动不在这里跑，看 record.py。"""
import re
import subprocess
import sys
from pathlib import Path

import dts

HERE = Path(__file__).resolve().parent
bad = 0


def run(cmd: list[str], timeout: int = 1800) -> tuple[int, str]:
    p = subprocess.run(cmd, cwd=HERE, stdout=subprocess.PIPE, stderr=subprocess.STDOUT, stdin=subprocess.DEVNULL, timeout=timeout)
    return p.returncode, p.stdout.decode("utf-8", "replace").replace("\r", "")


def say(ok: bool, what: str, text: str = "") -> None:
    global bad
    bad += not ok
    print(f"{'PASS' if ok else 'FAIL'}  {what}", flush=True)
    if not ok:
        print("\n".join("      " + t for t in text.rstrip().split("\n")[-15:]))


def make(*args: str) -> tuple[int, str]:
    return run(["make", "-s", *args])


# ── 设备树 ──
source = (HERE / "soc.dts").read_text(encoding="utf-8")
blob = dts.build(source, "soc.dts")
say(dts.build(dts.show(blob), "打印出来的") == blob, "设备树：编译、打印、再编译，一个字节也不差")
wrong = 0
for text in (source.replace("&plic>", "&plik>"), source.replace("};", "}", 1), source.replace("<10>;", "<10;"), source.replace("reg = <0>;", "reg = <zero>;")):
    try:
        dts.build(text)
    except dts.Error:
        wrong += 1
say(wrong == 4, f"设备树：4 处写错，认出来 {wrong} 处")

# ── 模拟器上 ──
rc, text = make("iss")
say(rc == 0 and "42\n" in text and "reboot: Power down" in text and "SiFive PLIC  10" in text, "模拟器：启动、登录、执行命令、关机", text)
rc, text = make("iss", "PROG=user/hello.c", "SCRIPT=hello.txt")
say(rc == 0 and "脚下是 Linux 6.1.14（riscv32）" in text and "写着 RISCV" in text, "模拟器：自己写的程序在 Linux 里运行", text)
rc, text = make("stale")
say(rc == 0 and "stale：没有" in text, "修好的内核：没有执行过期的指令", text)
rc, text = run(["build/lab", "--quiet", "--stale", "--script", "session.txt", "build/raw.elf"])
say(rc == 4 and "有 10 条指令" in text, "没有修过的内核：查出 10 条", text)
for group in ("missing", "tree"):
    rc, text = run([sys.executable, "-B", "whatif.py", group])
    say(rc == 0, f"whatif.py {group}：{text.rstrip().splitlines()[-1][6:]}", text)

# ── 芯片上 ──
rc, text = make("hello")
say(rc == 0 and "停在“Machine model: soc_top”" in text and "PASS  逐条对照" in text, "芯片：从复位到第一行输出，逐条对照", text)
rc, text = make("hello", "BOOT=bugs/boot_plain.S")
say(rc != 0 and "FAIL  逐条对照：第 14 条指令" in text, "芯片：固件少了 fence.i，第 14 条指令就对不上", text)
rc, text = make("shell", "KEYS=commands.txt", "PLUS=--lockstep")
say(rc == 0 and "\n42\n" in text and "reboot: Power down" in text and "PASS  逐条对照" in text, "芯片：从 checkpoint 接着跑，执行命令，关机", text)
rc, text = make("story")
say(rc != 0 and re.search(r"模拟器 +\d+ +807adbd0 +08b00893 +addi a7, zero, 139", text) is not None, "芯片：没有修过的内核，停在用户栈上的 li a7, 139", text)
rc, text = run([sys.executable, "-B", "record.py", "--check"])
say(rc == 0, "录音都还有效", text)
sys.exit(1 if bad else 0)

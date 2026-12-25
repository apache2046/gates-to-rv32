#!/usr/bin/env python3
"""检查练习 fixtree：编译这份设备树，在模拟器上启动一次，看走到了哪里。    t_fixtree.py 文件.dts"""
import re
import subprocess
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import dts  # noqa: E402

source = Path(sys.argv[1])
try:
    blob = dts.build(source.read_text(encoding="utf-8"), source.name, [], [])
except dts.Error as e:
    print(f"FAIL  fixtree：编译不过：{e}")
    sys.exit(1)
Path("build/fixtree.dtb").write_bytes(blob)
p = subprocess.run(["build/lab", "--script", "session.txt", "--max", "100M", "--load", "build/fixtree.dtb@0x80380040", "build/linux.elf"],
                   stdout=subprocess.PIPE, stderr=subprocess.STDOUT, stdin=subprocess.DEVNULL)
text = p.stdout.decode("utf-8", "replace").replace("\r", "")
STEPS = [
    (r"Memory: \d+K/65536K available", "内核知道有 64 MiB 内存"),
    (r"clint: .* timer running at", "定时器的驱动认得了 CLINT"),
    (r"Welcome to Buildroot", "用户程序能往串口写字"),
    (r"(?m)^ *1: +\d+ +SiFive PLIC +10 ", "串口的中断接在 PLIC 的 10 号上"),
    (r"timer running at 10000000 Hz", "内核的一秒是真的一秒"),
    (r"reboot: Power down", "关得了机"),
]
for want, what in STEPS:
    if not re.search(want, text):
        lines = [t for t in text.split("\n") if t.strip()]
        end = next((k for k, t in enumerate(lines) if "处理器时间" in t), len(lines))
        print("最后几行输出：")
        print("\n".join("      " + t[:140] for t in lines[max(0, end - 8):end]) or "      （什么也没有）")
        print(f"FAIL  fixtree：还没有做到“{what}”")
        sys.exit(1)
    print(f"ok    {what}")
print("PASS  fixtree")

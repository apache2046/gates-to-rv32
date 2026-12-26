#!/usr/bin/env python3
"""启动 ROM 的 .bin → $readmemh 的文件：正好 1024 行，每行一个 32 位的字。

    python3 -B sw/rom.py build/boot.bin -o rtl/boot.hex
    python3 -B sw/rom.py build/boot.bin --check rtl/boot.hex      只看 rtl/boot.hex 是不是最新的

rtl/boot.hex 放在仓库里，这样没有 RISC-V 编译器的人也能仿真、综合。没有用到的字写 0：不能空着，
Yosys 会把没有写到的字当成“随便什么”。
"""
from __future__ import annotations

import argparse
import struct
import sys
from pathlib import Path

WORDS = 1024

ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
ap.add_argument("bin", type=Path)
ap.add_argument("-o", type=Path)
ap.add_argument("--check", type=Path)
a = ap.parse_args()
data = a.bin.read_bytes()
if len(data) > 4 * WORDS:
    sys.exit(f"启动 ROM 装不下：{len(data)} 个字节，只有 {4 * WORDS}")
used = len(data)
data += bytes(4 * WORDS - used)
text = "".join(f"{w:08x}\n" for w in struct.unpack(f"<{WORDS}I", data))
if a.check:
    same = a.check.exists() and a.check.read_text() == text
    print(f"PASS  {a.check} 和源程序一致" if same else f"FAIL  {a.check} 不是最新的：make rom")
    sys.exit(0 if same else 1)
if not a.o.exists() or a.o.read_text() != text:
    a.o.write_text(text)
print(f"{a.o}：用了 {used} 个字节，一共 {4 * WORDS}")

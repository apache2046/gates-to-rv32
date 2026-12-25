#!/usr/bin/env python3
"""把一个程序（.bin，从 RAM 的第一个字开始）包成启动 ROM 认得的映像：4 个字的头加上程序。放进 flash，或者从串口送过去，格式都一样。

    python3 -B sw/image.py build/hello.bin -o build/hello.img
    python3 -B sw/image.py build/hello.bin -o build/bad.img --break      故意弄坏一个字节，看 ROM 发现不发现

头：0x32335652（字母 RV32）· 程序有多少个字 · 从哪里开始执行 · 校验和（每个字：旧的循环左移 5 位，再异或）
"""
from __future__ import annotations

import argparse
import struct
from pathlib import Path

MAGIC = 0x32335652


def checksum(words: list[int]) -> int:
    s = 0
    for w in words:
        s = ((s << 5 | s >> 27) & 0xffffffff) ^ w
    return s


def image(program: bytes, entry: int = 0x80000000) -> bytes:
    program += bytes(-len(program) % 4)
    words = list(struct.unpack(f"<{len(program) // 4}I", program))
    return struct.pack("<4I", MAGIC, len(words), entry, checksum(words)) + program


if __name__ == "__main__":
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("bin", type=Path)
    ap.add_argument("-o", dest="out", type=Path, required=True)
    ap.add_argument("--entry", type=lambda s: int(s, 0), default=0x80000000)
    ap.add_argument("--break", dest="broken", action="store_true")
    a = ap.parse_args()
    data = bytearray(image(a.bin.read_bytes(), a.entry))
    if a.broken:
        data[len(data) // 2] ^= 0x10
    a.out.write_bytes(data)
    print(f"{a.out}：{len(data)} 个字节，程序 {len(data) // 4 - 4} 个字，校验和 {struct.unpack_from('<I', data, 12)[0]:08x}")

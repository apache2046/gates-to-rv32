#!/usr/bin/env python3
"""sections —— 把 objdump -h 的输出压成一张小表：段名、起始地址、大小、要不要装进存储器。

用法：riscv64-elf-objdump -h prog.elf | python3 tools/sections.py
"""
import re
import sys

text = sys.stdin.read()
print(f"{'段':<10}{'起始地址':>8}{'大小（字节）':>10}   内容")
what = {".text": "指令", ".rodata": "只读数据：字符串、常数表", ".data": "有初值的全局变量", ".bss": "没有初值的全局变量（文件里不占地方）"}
for m in re.finditer(r"^\s*\d+\s+(\.\w+)\s+([0-9a-f]{8})\s+([0-9a-f]{8})\s+[0-9a-f]{8}.*\n\s+(.*)$", text, re.M):
    name, size, addr, flags = m.group(1), int(m.group(2), 16), int(m.group(3), 16), m.group(4)
    if "ALLOC" in flags and size:
        print(f"{name:<11}0x{addr:08x}{size:>12}     {what.get(name, '')}")

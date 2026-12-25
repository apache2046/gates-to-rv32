"""没有 M 扩展时，乘法和除法由 libgcc 里的函数一步步算出来：各要执行多少条指令。

    python3 softmul.py build        （平时用 make softmul）
"""
import sys
from pathlib import Path

from cc import HERE, Program

soft = Program(HERE / "c/muldiv.c", Path(sys.argv[1]) / "muldiv", "rv32i")
hard = Program(HERE / "c/muldiv.c", Path(sys.argv[1]) / "muldiv", "rv32im")
print("                            rv32i   rv32im      （从进入函数到返回，一共执行几条指令）")
for name, sign, cases in (("area", "×", [(6, 7), (1920, 1080), (-3, 100000), (12345, 67890)]), ("average", "÷", [(42, 7), (1000, 3), (-1000000, 7), (2000000000, 3)])):
    for a, b in cases:
        want = (a * b + 2**31) % 2**32 - 2**31 if name == "area" else int(a / b)
        (x, n, _), (y, k, _) = soft.call(name, a, b), hard.call(name, a, b)
        if x != want or y != want:
            sys.exit(f"FAIL  {a} {sign} {b} 应为 {want}，得到 {x} 和 {y}")
        print(f"  {f'{a} {sign} {b}':<24}{n:7d}{k:9d}")
print("PASS  softmul：两种编译结果算出的答案都正确")

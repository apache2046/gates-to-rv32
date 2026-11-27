#!/usr/bin/env python3
"""expect —— 比较程序的输出和预期的输出（练习用）。输出里以“停机：”开头的那一行不参与比较。

用法：python3 tools/expect.py 实际输出.txt 预期输出.txt
"""
import sys
from pathlib import Path

got = [t.rstrip() for t in Path(sys.argv[1]).read_text(errors="replace").split("\n") if t.strip() and not t.startswith(("停机：", "超时："))]
want = [t.rstrip() for t in Path(sys.argv[2]).read_text().split("\n") if t.strip()]
if got == want:
    print(f"PASS  输出与预期一致（{len(want)} 行）")
    sys.exit(0)
print("FAIL  输出与预期不同")
for i in range(max(len(got), len(want))):
    g = got[i] if i < len(got) else "（没有这一行）"
    w = want[i] if i < len(want) else "（没有这一行）"
    if g != w:
        print(f"      第 {i + 1} 行  实际：{g}")
        print(f"              预期：{w}")
        break
sys.exit(1)

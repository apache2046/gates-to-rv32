#!/usr/bin/env python3
"""比较两次仿真留下的跳变记录：python3 same.py 老版本.txt 新版本.txt
每一行是“第几个周期 tx lamp”。全部相同才算过；不同就指出第一处。"""
import sys
from pathlib import Path

old, new = (Path(p).read_text().splitlines() for p in sys.argv[1:3])
for k, (a, b) in enumerate(zip(old, new)):
    if a != b:
        ca, cb = a.split(), b.split()
        print(f"FAIL  第 {k + 1} 次跳变不一样：\n      老版本：第 {ca[0]} 个周期 tx={ca[1]} lamp={ca[2]}\n      新版本：第 {cb[0]} 个周期 tx={cb[1]} lamp={cb[2]}")
        sys.exit(1)
if len(old) != len(new):
    print(f"FAIL  跳变的次数不一样：老版本 {len(old)} 次，新版本 {len(new)} 次")
    sys.exit(1)
print(f"PASS  和第一版逐个周期相同：{old[-1].split()[0]} 个周期里，tx 和 lamp 跳变了 {len(old)} 次，时刻和值全都一样")

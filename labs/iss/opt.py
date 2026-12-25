"""同一个函数 sum（c/demo.c），几种优化级别各编译出几条指令、加 100 个数要执行几条。

    python3 opt.py build            （平时用 make opt）
"""
import json
import sys
from pathlib import Path

from cc import HERE, Program

DATA, N = 0x8000, 100
values = [7 * k % 50 - 20 for k in range(N)]
mem = {DATA: b"".join((v & 0xFFFF_FFFF).to_bytes(4, "little") for v in values)}
rows = []
for opt in ("-O0", "-O1", "-O2", "-Os"):
    p = Program(HERE / "c/demo.c", Path(sys.argv[1]) / "opt", opt=opt)
    got, count, _ = p.call("sum", DATA, N, mem=mem)
    if got != sum(values):
        sys.exit(f"FAIL  {opt} 编译出来的结果不对：{got}")
    rows.append({"opt": opt, "size": p.sizes["sum"] // 4, "count": count, "each": (count - p.call("sum", DATA, N - 1, mem=mem)[1])})
if "--json" in sys.argv:
    print(json.dumps(rows))
else:
    for r in rows:
        print(f"  {r['opt']}   函数有 {r['size']:2d} 条指令   加 {N} 个数执行 {r['count']:4d} 条   每加一个数 {r['each']:2d} 条")
    print(f"PASS  opt：四种编译结果算出的和都是 {sum(values)}")

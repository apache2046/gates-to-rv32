"""在网表或者读回来的电路里，把装在块 RAM 里的程序改错一位：测试台要是还说一字不差，就没有在看。

    python3 flipram.py build/back_soc.v            iCE40：程序从头放起，改的是末尾的文字
    python3 flipram.py build/net_ulx3s.v u_rom     ECP5：名字里有 u_rom 的块 RAM，改的是开头的指令
"""
import re
import sys
from pathlib import Path

p, name = Path(sys.argv[1]), sys.argv[2] if len(sys.argv) > 2 else ""
t = p.read_text(encoding="utf-8")
if name:
    # 每块 RAM 有 64 行初值，INITVAL_00 – INITVAL_3F，写在这个单元的名字前面
    cell = re.search(rf"DP16KD\s*#\(([^;]*?)\)\s*\\\S*{name}\S* ", t)
    rows = [m for m in re.finditer(r"\.(INITVAL_[0-9A-F]+)\(\d+'h([0-9a-f]+)\)", cell[1]) if int(m[2], 16)]
    m, off = rows[0] if rows else sys.exit("这块 RAM 里全是零"), cell.start(1)
    bit = min(i for i in range(320) if int(m[2], 16) >> i & 1)       # 最靠前的一个 1
else:
    # 256 行初值分成 INIT_0 – INIT_F。最后一段不全是 0 的，装的是末尾的文字
    rows = [m for m in re.finditer(r"\.(INIT_[0-9A-F])\(256'h([0-9a-f]+)\)", t) if int(m[2], 16)]
    m, off = max(rows, key=lambda m: m[1]), 0
    bit = max(i for i in range(256) if int(m[2], 16) >> i & 1)       # 最靠后的一个 1
p.write_text(t[:off + m.start(2)] + f"{int(m[2], 16) ^ 1 << bit:0{len(m[2])}x}" + t[off + m.end(2):], encoding="utf-8")
print(f"{m[1]} 的第 {bit} 位从 1 改成 0")

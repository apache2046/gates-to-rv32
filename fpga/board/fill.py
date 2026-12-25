"""把内存的初值文件补满：程序没有用到的字也写上 0，整块存储器一个未知的位也不留。

    python3 fill.py build/hello.hex 2048          就地改写，一共 2048 个字

为什么要补：Yosys 0.71+101 给 iCE40 的块 RAM 排初值时，会让“没有定义”传染给旁边的位，程序的最后几个字就坏了。
位流里反正没有“未知”，没说的就是 0，所以补上 0 不改变任何东西。来龙去脉见 ../style/short_rom.sv。
"""
import sys
from pathlib import Path

path, words = Path(sys.argv[1]), int(sys.argv[2])
mem, at = [0] * words, 0
for x in path.read_text(encoding="ascii").split():
    if x.startswith("@"):                           # @ 后面是接下来从第几个字放起
        at = int(x[1:], 16)
    elif at >= words:
        sys.exit(f"程序放不下：第 {at} 个字，存储器只有 {words} 个字")
    else:
        mem[at] = int(x, 16)
        at += 1
path.write_text("".join(f"{v:08x}\n" for v in mem), encoding="ascii")
print(f"{path}：补满到 {words} 个字")

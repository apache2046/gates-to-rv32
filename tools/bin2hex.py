#!/usr/bin/env python3
"""bin2hex —— 把 objcopy -O binary 得到的内存映像，写成每行一个 32 位字的十六进制文本（小端）。

用法：python3 tools/bin2hex.py prog.bin prog.hex
这种文本 $readmemh、测试台里的 $fscanf 和 rvsim 都能读。
"""
import sys
from pathlib import Path

data = Path(sys.argv[1]).read_bytes()
data += bytes(-len(data) % 4)
Path(sys.argv[2]).write_text("".join(f"{int.from_bytes(data[i:i + 4], 'little'):08x}\n" for i in range(0, len(data), 4)))

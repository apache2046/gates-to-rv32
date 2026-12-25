"""把内存映像（.bin）写成 $readmemh 用的 .hex：每行一个 32 位字，小端序。  python3 bin2hex.py 输入.bin 输出.hex"""
import sys
from pathlib import Path

data = Path(sys.argv[1]).read_bytes()
data += bytes(-len(data) % 4)                   # 不满 4 个字节的补 0
words = [int.from_bytes(data[i:i + 4], "little") for i in range(0, len(data), 4)]
Path(sys.argv[2]).write_text("".join(f"{w:08x}\n" for w in words))

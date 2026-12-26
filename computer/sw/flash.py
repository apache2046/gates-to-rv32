#!/usr/bin/env python3
"""拼一片 flash 的内容：开头放 FPGA 的位流，从 0x10_0000 起每 1 MiB 放一个程序。

    python3 -B sw/flash.py -o build/flash.bin build/monitor.bin build/snake.bin build/colors.bin
    python3 -B sw/flash.py -o build/flash.bin --bits build/g1.bin 4=build/linux.img build/monitor.bin …

.bin 是裸的程序，包成启动 ROM 认得的映像（soc/sw/image.py）；.img 已经是映像，原样放。
写成“N=文件”就放在第 N 个位置，不写就接着上一个。--hex 另写一份给 $readmemh 用（parts/flash_w25q128.sv）。
"""
from __future__ import annotations

import argparse
import re
import struct
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[2] / "soc/sw"))
from image import image  # noqa: E402

SLOT = 1 << 20
# 没有给位流的时候放一小段假的，只有真位流的开头四个字节：仿真里的 FPGA 模型（sim/parts/）只看它对不对
FAKE = b"\xff\x00no bitstream here, for simulation only\x00\x00\xff\x7e\xaa\x99\x7e"

ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
ap.add_argument("programs", nargs="+")
ap.add_argument("-o", type=Path, required=True)
ap.add_argument("--bits", type=Path, help="FPGA 的位流，放在最前面")
ap.add_argument("--hex", type=Path)
a = ap.parse_args()

parts = [(0, "位流", a.bits.read_bytes()) if a.bits else (0, "假位流，仿真用", FAKE)]
n = 0
for p in a.programs:
    m = re.fullmatch(r"(\d+)=(.+)", p)
    n, path = (int(m[1]), Path(m[2])) if m else (n + 1, Path(p))
    data = path.read_bytes()
    parts.append((n * SLOT, f"{n} 号 {path.stem}", data if path.suffix == ".img" else image(data)))
parts.sort()
for (at, what, data), (nxt, other, _) in zip(parts, parts[1:]):
    if at + len(data) > nxt:
        sys.exit(f"{what} 有 {len(data)} 个字节，压到了 {other}")
if parts[-1][0] + len(parts[-1][2]) > 16 * SLOT:
    sys.exit("flash 只有 16 MiB")

flash = bytearray(b"\xff" * (parts[-1][0] + len(parts[-1][2])))
for at, what, data in parts:
    flash[at:at + len(data)] = data
    print(f"  {at:08x}  {len(data):8d} 个字节  {what}")
a.o.write_bytes(flash)
if a.hex:
    with open(a.hex, "w") as f:
        for at, what, data in parts:
            data += b"\xff" * (-len(data) % 4)
            f.write(f"@{at // 4:x}\n" + "".join(f"{w:08x}\n" for w in struct.unpack(f"<{len(data) // 4}I", data)))

#!/usr/bin/env python3
"""做一张给仿真用的存储卡：python3 -B sim/sdcard.py -o build/card.img --hex build/card.hex

64 个扇区。每个扇区开头写着自己是第几个，其余是由扇区号算出来的字节，读错了地方一眼看得出来。
"""
import argparse
from pathlib import Path

ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
ap.add_argument("-o", type=Path, required=True)
ap.add_argument("--hex", type=Path, help="同样的内容，给 $readmemh 用，每行一个字节")
a = ap.parse_args()
card = bytearray()
for n in range(64):
    s = f"This is sector {n:x} of the card.".encode().ljust(32)
    card += s + bytes((n * 7 + i) & 255 for i in range(512 - len(s)))
a.o.write_bytes(card)
if a.hex:
    a.hex.write_text("".join(f"{b:02x}\n" for b in card))

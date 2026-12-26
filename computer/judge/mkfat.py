#!/usr/bin/env python3
"""做一张 FAT16 的小卡（2.3 MB，有分区表），把几个文件放进根目录；故意把它们切碎，一簇一簇隔着放。

    python3 -B judge/mkfat.py -o build/fat.img README.TXT=judge/card.txt COLORS.IMG=build/colors.img
"""
import argparse
import struct
from pathlib import Path

START, RESERVED, CLUSTERS, ENTRIES = 63, 1, 4200, 512                    # 分区从哪里开始、保留扇区、多少簇（一簇一个扇区）、根目录几项
FAT = (CLUSTERS + 2 + 255) // 256
ROOT, DATA = RESERVED + 2 * FAT, RESERVED + 2 * FAT + ENTRIES // 16
TOTAL = DATA + CLUSTERS

ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
ap.add_argument("files", nargs="+")
ap.add_argument("-o", dest="out", type=Path, required=True)
a = ap.parse_args()

card = bytearray((START + TOTAL) * 512)
card[446:462] = struct.pack("<B3sB3sII", 0, b"\xfe\xff\xff", 0x06, b"\xfe\xff\xff", START, TOTAL)
card[510:512] = b"\x55\xaa"
at = START * 512
card[at:at + 62] = struct.pack("<3s8sHBHBHHBHHHII", b"\xeb\x3c\x90", b"BOOK    ", 512, 1, RESERVED, 2, ENTRIES, TOTAL, 0xf8, FAT, 63, 255, START, 0) \
    + struct.pack("<BBBI11s8s", 0x80, 0, 0x29, 0x20261226, b"G1 CARD    ", b"FAT16   ")
card[at + 510:at + 512] = b"\x55\xaa"
table = [0] * (FAT * 256)
table[0], table[1] = 0xfff8, 0xffff
entries = [struct.pack("<11sB20s", b"G1 CARD    ", 0x08, bytes(20))]
lane = 2                                                                   # 每个文件用一组隔开的簇：2、5、8 …，3、6、9 …
for item in a.files:
    name, _, path = item.partition("=")
    data = Path(path).read_bytes()
    base, _, ext = name.upper().partition(".")
    n = (len(data) + 511) // 512
    chain = [lane + 3 * k for k in range(n)]
    lane += 1 if lane % 3 != 1 else 3 * 700
    for k, c in enumerate(chain):
        table[c] = chain[k + 1] if k + 1 < n else 0xffff
        where = (START + DATA + c - 2) * 512
        card[where:where + 512] = data[512 * k:512 * k + 512].ljust(512, b"\0")
    entries.append(struct.pack("<8s3sB8sHHHHI", base.encode().ljust(8), ext.encode().ljust(3), 0x20, bytes(8), 0, 0, 0x5b9a, chain[0] if n else 0, len(data)))
    assert len(entries[-1]) == 32
for copy in range(2):
    p = (START + RESERVED + copy * FAT) * 512
    card[p:p + FAT * 512] = struct.pack(f"<{FAT * 256}H", *table)
p = (START + ROOT) * 512
card[p:p + 32 * len(entries)] = b"".join(entries)
a.out.write_bytes(card)
print(f"{a.out.name}：{len(card)} 个字节，{len(a.files)} 个文件")

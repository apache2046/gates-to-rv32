"""data/ 里的小样是怎样从全套工艺库里抄出来的。换了工艺库的版本，再运行一次：python3 sample.py（要先装全套工艺库）。

整份抄的：技术 LEF、tracks.info、Magic 的提取规则和检查规则。
只抄一部分的：单元 LEF 和 GDS（六个单元），OpenRCX 的表（每一层只有衬底垫底的那一张，和上下都铺满的那一张），单元的 SPICE 网表。
"""
from __future__ import annotations

import csv
import re
import shutil
import struct
import sys

from kit import CELL_GDS, CELL_LEF, DATA, DRC, EXTRACT, FULL, RCX, SMALL, TLEF, TRACKS

KEEP = ["inv_1", "nand2_1", "nor2_1", "a21oi_1", "mux2_1", "tapvpwrvgnd_1"]


def gds(src: bytes) -> bytes:
    """只留 KEEP 里的单元，别的记录原样不动。"""
    out, p, start, name = bytearray(), 0, 0, None
    while p < len(src):
        n, what = struct.unpack_from(">HB", src, p)
        if what == 0x05:                                                 # BGNSTR：一个单元开始
            start, name = p, ""
        elif what == 0x06:
            name = src[p + 4:p + n].rstrip(b"\0").decode()
        p += n
        if what == 0x07:                                                 # ENDSTR
            if name.split("__")[-1] in KEEP:
                out += src[start:p]
            name = None
        elif name is None:
            out += src[p - n:p]
        if what == 0x04:
            break
    return bytes(out)


def lef(src: str) -> str:
    head = src[:src.index("MACRO ")]
    return head + "".join(re.search(rf"^MACRO sky130_fd_sc_hd__{c}\n.*?^END sky130_fd_sc_hd__{c}\n", src, re.S | re.M)[0] for c in KEEP) + "END LIBRARY\n"


def rcx(src: str) -> str:
    """表头，加上我们用得到的那些表。"""
    want = [f"Metal {k} OVER 0" for k in range(1, 7)] + [f"Metal {k} OVER {k - 1} UNDER {k + 1}" for k in range(2, 6)] + ["Metal 6 OVER 5"]
    out = [src[:src.index("Metal 1 OVER 0\n")]]
    for w in want:
        a = src.index(w + "\n")
        out.append(src[a:src.index("END DIST\n", a) + len("END DIST\n")] + "\n")
    return "".join(out)


def spice(src: str) -> str:
    return "".join(re.search(rf"^\.subckt sky130_fd_sc_hd__{c} .*?^\.ends\n", src, re.S | re.M)[0] for c in KEEP)


def census() -> list[list]:
    """全套工艺库里每个文件夹有几个文件、多大。"""
    rows = {}
    for f in FULL.rglob("*"):
        if f.is_file() and not f.is_symlink():
            w = f.relative_to(FULL).parts
            key = "/".join(w[:3]) if w[0] == "libs.ref" and len(w) > 3 else "/".join(w[:2]) if len(w) > 2 else w[0]
            n, s = rows.get(key, (0, 0))
            rows[key] = (n + 1, s + f.stat().st_size)
    return [[k, *v] for k, v in sorted(rows.items())]


def main() -> int:
    if not FULL:
        sys.exit("要先装全套工艺库：python3 tools/setup.py --gds")
    for rel in (TLEF, TRACKS, EXTRACT, DRC):
        shutil.copyfile(FULL / rel, DATA / SMALL[rel])
    (DATA / SMALL[CELL_GDS]).write_bytes(gds((FULL / CELL_GDS).read_bytes()))
    for rel, cut in ((CELL_LEF, lef), (RCX, rcx)):
        (DATA / SMALL[rel]).write_text(cut((FULL / rel).read_text()))
    (DATA / "cells.spice").write_text(spice((FULL / "libs.ref/sky130_fd_sc_hd/spice/sky130_fd_sc_hd.spice").read_text()))
    with open(DATA / "census.csv", "w", newline="") as f:
        w = csv.writer(f, lineterminator="\n")
        w.writerows([["folder", "files", "bytes"], *census()])
    for f in sorted(DATA.iterdir()):
        print(f"  {f.stat().st_size:>9,}  {f.name}")
    return 0


if __name__ == "__main__":
    sys.exit(main())

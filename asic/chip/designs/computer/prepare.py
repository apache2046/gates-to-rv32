"""小电脑的源文件清单：照 computer/rtl/g1_c.f 生成，写成 LibreLane 的配置。chip.py 每次运行以前都会调用它。

    python3 prepare.py 输出.yaml

照抄之外只动两处：
    · 两个存储器模块换成 SRAM 宏的版本（asic/chip/rtl/）；
    · g1_chip 里写着三份 ROM 内容的文件名，是从课程根目录写起的；LibreLane 在别的目录里运行，这里换成完整的路径。
"""
import sys
from pathlib import Path

CHIP = Path(__file__).resolve().parents[2]
ROOT = CHIP.parents[1]
SWAP = {"cpu/sys/rtl/ram.sv": CHIP / "rtl" / "ram.sv", "computer/rtl/mem/mem_1rw.sv": CHIP / "rtl" / "mem_1rw.sv"}

out = Path(sys.argv[1]).resolve()
out.parent.mkdir(parents=True, exist_ok=True)
names = [t.split("//")[0].strip() for t in (ROOT / "computer/rtl/g1_c.f").read_text(encoding="utf-8").splitlines()]
names = [n for n in names if n]
lost = [n for n in SWAP if n not in names]
if lost:
    sys.exit("computer/rtl/g1_c.f 里找不到 " + "、".join(lost) + "：存储器模块改名了？")
top = (ROOT / "computer/rtl/g1_chip.sv").read_text(encoding="utf-8").replace('"computer/rtl/', f'"{ROOT}/computer/rtl/')
(out.parent / "g1_chip.sv").write_text(top, encoding="utf-8")
SWAP["computer/rtl/g1_chip.sv"] = out.parent / "g1_chip.sv"
files = [CHIP / "gen" / "chip_top.sv"] + [SWAP.get(n, ROOT / n) for n in names]
out.write_text("# 由 designs/computer/prepare.py 生成\nVERILOG_FILES:\n" + "".join(f"  - {f}\n" for f in files), encoding="utf-8")

"""课程用到的两个开源工艺库：在哪里、单元怎么命名、三个工艺角是哪三个文件。

libview.py、lefview.py、asicsum.py 和 asic/Makefile 都按这里的描述找文件，用 --pdk sky130 / ics55 选。
    sky130  SkyWater 130 nm，高密度库 sky130_fd_sc_hd（python3 tools/setup.py --pdk）
    ics55   浙江创芯 ICsprout 55 nm，9T 标准阈值库 ICsprout55_SC9T_BASIC_SVT（python3 tools/setup.py --ics55）
"""
from __future__ import annotations

import re
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
TOOLS = ROOT / ".tools" / "pdk"

PDKS = {
    "sky130": {
        "key": "sky130", "label": "sky130", "node": "130 nm", "library": "sky130_fd_sc_hd",
        "dir": TOOLS / "sky130_fd_sc_hd", "setup": "python3 tools/setup.py --pdk",
        "prefix": "sky130_fd_sc_hd__", "suffix": "",
        "drive_re": r"^(.*)_(\d+)$",                      # nand2_4：功能 nand2，驱动强度 4
        "corners": {"tt": "timing/sky130_fd_sc_hd__tt_025C_1v80.lib",
                    "ss": "timing/sky130_fd_sc_hd__ss_100C_1v60.lib",
                    "ff": "timing/sky130_fd_sc_hd__ff_n40C_1v95.lib"},
        "cond": {"tt": "1.80 V，25 °C", "ss": "1.60 V，100 °C", "ff": "1.95 V，−40 °C"},
        "lef": "cells/{base}/sky130_fd_sc_hd__{short}.lef",          # 每个单元一个文件
        "spice": "cells/{base}/sky130_fd_sc_hd__{short}.spice",
        "spice_len": 1.0,       # 网表里的 w=650000u 换算出 0.65，模型以 µm 为单位（.option scale=1e-6）
        "techlef": None,        # 课程没有下载 sky130 的工艺 LEF
        "flop": "dfxtp_1", "nand": "nand2_1",
    },
    "ics55": {
        "key": "ics55", "label": "ICsprout55", "node": "55 nm", "library": "ICsprout55_SC9T_BASIC_SVT",
        "dir": TOOLS / "icsprout55", "setup": "python3 tools/setup.py --ics55",
        "prefix": "", "suffix": "_9TSVT",
        "drive_re": r"^(.*?)X(\d+(?:P\d+)?)$",            # NAND2X0P5：功能 NAND2，驱动强度 0.5
        "corners": {"tt": "liberty/ICsprout55_9TSVT_tt_v1p2_25c_basic_nldm.lib",
                    "ss": "liberty/ICsprout55_9TSVT_ss_v1p08_125c_basic_nldm.lib",
                    "ff": "liberty/ICsprout55_9TSVT_ff_v1p32_-40c_basic_nldm.lib"},
        "cond": {"tt": "1.20 V，25 °C", "ss": "1.08 V，125 °C", "ff": "1.32 V，−40 °C"},
        "lef": "IP/STD_cell/ICsprout55_SC9T_BASIC_SVT/lef/ICsprout55_9TSVT_basic.lef",    # 全部单元在一个文件里
        "spice": "IP/STD_cell/ICsprout55_SC9T_BASIC_SVT/cdl/ICsprout55_9TSVT_basic.cdl",
        "spice_len": 1e6,       # CDL 里写的是 W=470e-9（米），换成 µm 乘 10⁶
        "techlef": "prtech/techLEF/N551P6M.lef",       # 工艺 LEF：每层金属的方向、走线间距、线宽、线间距
        "flop": "DFFQX1", "nand": "NAND2X1",
    },
}


def get(key: str | None) -> dict:
    key = key or "sky130"
    if key not in PDKS:
        sys.exit(f"不认识的工艺库 {key}；可以写：{' '.join(PDKS)}")
    return PDKS[key]


def short_of(p: dict, name: str) -> str:
    """全名 → 短名：sky130_fd_sc_hd__nand2_1 → nand2_1，NAND2X1_9TSVT → NAND2X1。"""
    if p["prefix"] and name.startswith(p["prefix"]):
        name = name[len(p["prefix"]):]
    if p["suffix"] and name.endswith(p["suffix"]):
        name = name[:-len(p["suffix"])]
    return name


def full_of(p: dict, short: str) -> str:
    return short if short.startswith(p["prefix"]) and short.endswith(p["suffix"]) else p["prefix"] + short_of(p, short) + p["suffix"]


def split_drive(p: dict, short: str) -> tuple[str, float | None]:
    """短名 → (功能, 驱动强度)。"""
    m = re.match(p["drive_re"], short)
    if not m:
        return short, None
    d = float(m.group(2).replace("P", "."))
    return m.group(1), (int(d) if d == int(d) else d)


def corner_file(p: dict, tag: str) -> Path:
    return p["dir"] / p["corners"][tag]


def view_file(p: dict, kind: str, short: str) -> Path:
    base, _ = split_drive(p, short)
    return p["dir"] / p[kind].format(base=base, short=short)


def which(path: Path) -> dict:
    """一个 .lib / .lef 文件属于哪个工艺库（看它在不在那个库的目录下）。"""
    for p in PDKS.values():
        try:
            path.resolve().relative_to(p["dir"].resolve())
            return p
        except ValueError:
            pass
    return PDKS["sky130"]

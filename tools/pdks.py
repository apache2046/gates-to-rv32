"""课程用到的三个开源工艺库：文件在哪里、单元怎么命名、三个工艺角是哪三个文件、综合时要注意什么。

libview.py、lefview.py、asic.py 以及 asic/ 下面各章的脚本都按这里的描述找文件，用 --pdk 选：
    sky130  SkyWater 130 nm，高密度库 sky130_fd_sc_hd          （python3 tools/setup.py --pdk）
    ics55   浙江创芯 ICsprout 55 nm，9T 标准阈值库 SC9T SVT    （python3 tools/setup.py --ics55）
    ihp     IHP SG13G2 130 nm，标准单元库 sg13g2_stdcell       （python3 tools/setup.py --ihp）

单元名在页面和命令里都写短名：去掉每个库里人人都有的那一段前缀或后缀。
    sky130_fd_sc_hd__nand2_1 → nand2_1      NAND2X1_9TSVT → NAND2X1      sg13g2_nand2_1 → nand2_1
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
        "volt": {"tt": 1.80, "ss": 1.60, "ff": 1.95},
        "lef": "cells/{base}/sky130_fd_sc_hd__{short}.lef",          # 每个单元一个文件
        "spice": "cells/{base}/sky130_fd_sc_hd__{short}.spice",
        "spice_len": 1.0,       # 网表里的 w=650000u 换算出 0.65，模型以 µm 为单位（.option scale=1e-6）
        "spice_note": "W / L：网表写的是 w=650000u 这种数，按 SPICE 后缀换算是 0.65；sky130 的器件模型以 µm 为长度单位，所以就是 0.65 µm。",
        "techlef": None,        # 课程没有下载 sky130 的工艺 LEF
        "slew": 0.1, "shrink": 1.0,
        "flop": "dfxtp_1", "nand": "nand2_1", "inv": "inv_1", "enflop": "edfxtp_1", "latch": "dlxtp_1", "icg": "dlclkp_1",
        "icg_pins": "GATE:CLK:GCLK", "icg_tie": [],          # 时钟门控单元的引脚：使能:时钟:门控后的时钟；要接 0 的引脚
        "seq": ["*df*", "dlx*", "dlr*", "dlclk*", "sdlclk*"],  # 时序单元的短名长什么样
        # 不让综合拿来当普通逻辑用的单元：低功耗设计专用的（lpflow_*）和留给时钟树的（clk*）
        "dont_use": ["sky130_fd_sc_hd__lpflow*", "sky130_fd_sc_hd__clk*"],
        "drive": ("sky130_fd_sc_hd__inv_2", "Y"), "load_ff": 5.0,     # 假设输入端口由谁驱动，输出端口和触发器的 D 脚带多大负载（约两个最小与非门的输入）
        "tie": ("sky130_fd_sc_hd__conb_1 HI", "sky130_fd_sc_hd__conb_1 LO"),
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
        "volt": {"tt": 1.20, "ss": 1.08, "ff": 1.32},
        "lef": "IP/STD_cell/ICsprout55_SC9T_BASIC_SVT/lef/ICsprout55_9TSVT_basic.lef",    # 全部单元在一个文件里
        "spice": "IP/STD_cell/ICsprout55_SC9T_BASIC_SVT/cdl/ICsprout55_9TSVT_basic.cdl",
        "spice_len": 1e6,       # CDL 里写的是 W=470e-9（米），换成 µm 乘 10⁶
        "spice_note": "W / L：CDL 网表按米写（W=470e-9），这里换成 µm。",
        "techlef": "prtech/techLEF/N551P6M.lef",       # 工艺 LEF：每层金属的方向、走线间距、线宽、线间距
        "slew": 0.05, "shrink": 0.9,          # 设计规则手册 V1.1：版图按 65 nm 的规则画，做光罩时整体缩到 90 %（见“综合到标准单元”一章）
        "flop": "DFFQX1", "nand": "NAND2X1", "inv": "INVX1", "enflop": "EDFFQX1", "latch": "LATQX1", "icg": "CKGTX1",
        "icg_pins": "E:CK:Q", "icg_tie": ["TE"],
        "seq": ["*DFF*", "*LAT*", "CKGT*"],
        # 时钟树用的（CLK*、CKGT*）、修保持时间用的延迟单元（DEL*），以及库里已标了 dont_use 的 G* 单元
        "dont_use": ["CLK*", "CKGT*", "DEL*", "G*"],
        "drive": ("INVX2_9TSVT", "Y"), "load_ff": 2.5,
        "tie": ("TIEHIX1_9TSVT Y", "TIELOX1_9TSVT Y"),
    },
    "ihp": {
        "key": "ihp", "label": "IHP SG13G2", "node": "130 nm", "library": "sg13g2_stdcell",
        "dir": TOOLS / "ihp_sg13g2", "setup": "python3 tools/setup.py --ihp",
        "prefix": "sg13g2_", "suffix": "",
        "drive_re": r"^(.*)_(\d+)$",
        "corners": {"tt": "lib/sg13g2_stdcell_typ_1p20V_25C.lib",
                    "ss": "lib/sg13g2_stdcell_slow_1p08V_125C.lib",
                    "ff": "lib/sg13g2_stdcell_fast_1p32V_m40C.lib"},
        "cond": {"tt": "1.20 V，25 °C", "ss": "1.08 V，125 °C", "ff": "1.32 V，−40 °C"},
        "volt": {"tt": 1.20, "ss": 1.08, "ff": 1.32},
        "lef": "lef/sg13g2_stdcell.lef", "spice": "spice/sg13g2_stdcell.spice",
        "spice_len": 1e6,
        "spice_note": "W / L：网表里写的是 w=740.00n 这种数，这里换成 µm。",
        "techlef": "lef/sg13g2_tech.lef",
        "slew": 0.1, "shrink": 1.0,
        "flop": "dfrbpq_1", "nand": "nand2_1", "inv": "inv_1", "enflop": None, "latch": "dlhq_1", "icg": "lgcp_1",
        "icg_pins": "GATE:CLK:GCLK", "icg_tie": [],
        "seq": ["*dfrb*", "*dfbb*", "dlh*", "dll*", "*lgcp*"],
        # 延迟单元、三态门，以及库里已标了 dont_use 的
        "dont_use": ["sg13g2_dly*", "sg13g2_ebufn*", "sg13g2_einvn*", "sg13g2_lgcp*", "sg13g2_slgcp*", "sg13g2_sdf*", "sg13g2_sighold*", "sg13g2_antennanp*",
                     "sg13g2_decap*", "sg13g2_fill*"],
        "drive": ("sg13g2_inv_2", "Y"), "load_ff": 6.0,
        "tie": ("sg13g2_tiehi L_HI", "sg13g2_tielo L_LO"),
    },
}


def get(key: str | None) -> dict:
    key = key or "sky130"
    if key not in PDKS:
        sys.exit(f"不认识的工艺库 {key}；可以写：{' '.join(PDKS)}")
    return PDKS[key]


def installed(p: dict) -> bool:
    return corner_file(p, "tt").exists()


def short_of(p: dict, name: str) -> str:
    """全名 → 短名：sky130_fd_sc_hd__nand2_1 → nand2_1，NAND2X1_9TSVT → NAND2X1。"""
    if p["prefix"] and name.startswith(p["prefix"]):
        name = name[len(p["prefix"]):]
    if p["suffix"] and name.endswith(p["suffix"]):
        name = name[:-len(p["suffix"])]
    return name


def full_of(p: dict, short: str) -> str:
    return short if short.startswith(p["prefix"]) and short.endswith(p["suffix"]) else p["prefix"] + short_of(p, short) + p["suffix"]


def is_cell(p: dict, name: str) -> bool:
    """网表、统计里的一个名字是不是这个库的单元。"""
    return not name.startswith("$") and name.startswith(p["prefix"]) and name.endswith(p["suffix"])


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

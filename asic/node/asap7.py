"""把 ASAP7 登记成综合脚本认识的第四种工艺库。import 这个文件就登记好了。

ASAP7 是预测工艺：规则、模型和单元都是照着“7 纳米”的样子编出来给人学习的，
没有工厂照它生产。
先在课程根目录运行 python3 tools/setup.py --asap7，时序库会放进 .tools/pdk/asap7/。

登记只在本程序运行的时候有效，tools/pdks.py 一个字也不改：
那里的三种工艺都能送去流片，这一种不能。
"""
from __future__ import annotations

import re
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "tools"))
import pdks  # noqa: E402

pdks.PDKS["asap7"] = {
    "key": "asap7", "label": "ASAP7", "node": "7 nm（预测）",
    "library": "asap7sc7p5t_28_R", "prefix": "", "suffix": "_ASAP7_75t_R",
    "dir": ROOT / ".tools" / "pdk" / "asap7",
    "setup": "python3 tools/setup.py --asap7",
    # NAND2xp5：功能 NAND2，驱动强度 0.5（小数点写成 p）
    "drive_re": r"^(.*?)x((?:\d+)?(?:p\d+)?)(?:DC|f)?$",
    "corners": {"tt": "asap7sc7p5t_rvt_tt.lib"}, "cond": {"tt": "0.70 V，25 °C"},
    "volt": {"tt": 0.70}, "slew": 0.02, "shrink": 1.0,
    "flop": "DFFHQNx1", "nand": "NAND2xp5", "inv": "INVx1",
    "latch": "DHLx1", "enflop": None,
    "icg": "ICGx1", "icg_pins": "ENA:CLK:GCLK", "icg_tie": ["SE"],
    "seq": ["DFF*", "DHL*", "DLL*", "SDF*", "ICG*"],
    # 不用的单元。前四项照抄 OpenROAD-flow-scripts 给 ASAP7 的那张表：
    # 驱动强度带小数的、扫描触发器、时钟门控。DFFLQ* 在下降沿存数。
    # DFFHQx4 是唯一输出不反相的触发器，不去掉它，Yosys 会处处用这种又大又重的
    "dont_use": ["*x1p*", "*xp*", "SDF*", "ICG*", "DFFLQ*", "DFFHQx4*"],
    "drive": ("BUFx2_ASAP7_75t_R", "Y"), "load_ff": 3.898,
    "tie": ("TIEHIx1_ASAP7_75t_R H", "TIELOx1_ASAP7_75t_R L"),
}
_three = pdks.split_drive


def split_drive(p: dict, short: str) -> tuple[str, float | None]:
    """短名 → (功能, 驱动强度)。ASAP7 用小写的 p 当小数点；别的库照旧。"""
    if p["key"] != "asap7":
        return _three(p, short)
    m = re.match(p["drive_re"], short)
    if not m or not m[2]:
        return short, None
    d = float(m[2].replace("p", "."))
    return m[1], (int(d) if d == int(d) else d)


pdks.split_drive = split_drive

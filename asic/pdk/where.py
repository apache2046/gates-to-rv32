"""同一个数，在工艺库的哪几个文件里写着，各写成什么样，说的是不是同一个数。

    python3 where.py                全部几个问题
    python3 where.py 宽度           只看名字对得上的
没装全套工艺库就打印 rec/ 里录下来的。
"""
from __future__ import annotations

import re
import sys

from kit import CONT, DRC, EXTRACT, FULL, RCX, SPICE, TLEF, have, pad, recorded

KL = "libs.tech/klayout/drc/sky130A_mr.drc"
RES = "models/" + CONT + "/parameters_res_nom.spice"
GEN = "models/" + CONT + "/models_resistors.spice"
# 问题 → [(文件, 找到这一段的正则, 取数的正则, 怎样换算, 说明)]。先找到前一个正则，再从那里往下找后一个
ASK = {
    "met1 最细多宽，µm": [
        (TLEF, r"^LAYER met1$", r"^\s*WIDTH ([\d.]+)", 1, "布线工具照着它画"),
        (DRC, r"", r"^ width \*m1,rm1 (\d+)", .001, "Magic 里一格是 1 nm"),
        (KL, r"", r"^\s*m1\.width\(([\d.]+)", 1, "KLayout 的检查规则"),
        (RCX, r"^Metal 2 OVER 0$", r"width ([\d.]+)", 1, "li1 算第 1 层"),
    ],
    "met1 每方块多少 Ω": [
        (TLEF, r"^LAYER met1$", r"RESISTANCE RPERSQ ([\d.]+)", 1, "乘的是画的宽度"),
        (EXTRACT, r"^variants \(\),\(orig\),\(si\)\n\n resist", r"^ resist \(allm1\)/metal1\s+(\d+)", .001, "毫欧，也按画的宽度"),
        (RES, r"", r"res_generic_m1_rs = \{\(([\d.]+)", 1, "仿真用的电阻模型"),
    ],
    "met1 的线比画的窄多少，µm": [
        (GEN, r"", r"m1_dw\s*=\s*\{?\s*(-?[\d.eE+-]+)", 1, "负数：更窄"),
    ],
    "0.14 µm 宽的 met1，每 µm 多少 Ω": [
        (RCX, r"^Metal 2 OVER 0$", r"^0\.14 \S+ \S+ ([\d.]+)$", 2000, "只写一半，kΩ。流程用的是这一张"),
        (RCX.replace("calibre", "magic"), r"^Metal 2 OVER 0$", r"^0\.14 \S+ \S+ ([\d.]+)$", 2000, ""),
        (RCX.replace("calibre", "spef_extractor"), r"^Metal 2 OVER 0$", r"^0\.14 \S+ \S+ ([\d.]+)$", 2000, "没有 calibre 那张时才用它"),
    ],
    "met1 对衬底的电容，每 µm² 多少 aF": [
        (TLEF, r"^LAYER met1$", r"CAPACITANCE CPERSQDIST ([\d.eE+-]+)", 1e6, ""),
        (EXTRACT, r"^# Nominal capacitances", r"^ defaultareacap\s+allm1 metal1 ([\d.]+)", 1, ""),
    ],
    "met1 画在 GDS 的第几层": [
        ("libs.tech/klayout/tech/sky130A.lyp", r"<name>met1\.drawing", r"<source>(\d+)/20", 1, "KLayout 的颜色表"),
        ("libs.tech/klayout/tech/sky130A.map", r"", r"^met1\s+\S*NET\S*\s+(\d+)\s+20", 1, "DEF 换成 GDS 的对照表"),
        ("libs.tech/magic/sky130A-cifin.tech", r"", r"^\s*calma MET1\s+(\d+) 20", 1, "Magic 读 GDS 用的"),
    ],
    "过孔 via4，一个多少 Ω": [
        (TLEF, r"^LAYER via4$", r"RESISTANCE ([\d.]+)", 1, ""),
        (EXTRACT, r"^variants \(\),\(orig\),\(si\)\n\n resist", r"^ contact via4\s+(\d+)", .001, ""),
        (RES, r"", r"sw_rcvia4 = \{\(([\d.]+)", 1, "和 via3 一模一样"),
    ],
}


def find(rel: str, start: str, rx: str) -> tuple[int, str]:
    """（行号, 数）"""
    f = SPICE / rel if rel.startswith("models/") else FULL / rel
    text = f.read_text(encoding="utf-8", errors="replace")
    a = re.search(start, text, re.M).end() if start else 0
    m = re.compile(rx, re.M).search(text, a)
    if not m:
        sys.exit(f"{rel} 里没有找到 {rx}，工艺库的版本换了")
    return text.count("\n", 0, m.start(1)) + 1, m[1]


def main(argv: list[str]) -> int:
    if not have("full") or not (SPICE / RES).exists():
        recorded("where", "没有装全套工艺库")
    for q, places in ASK.items():
        if argv and argv[0] not in q:
            continue
        print(q)
        for rel, start, rx, k, note in places:
            line, s = find(rel, start, rx)
            print(f"  {float(s) * k:>8.4g}   {pad(rel.split('/')[-1] + ':' + str(line), 48)}{pad('写着 ' + s, 18)}{note}".rstrip())
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))

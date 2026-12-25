"""运行 iddq.sp，把一处短路对静态电流和逻辑电平的影响排成表；再和整块电路正常的漏电比一比。

    python3 py/iddq.py build/exu.json
"""
from __future__ import annotations

import re
import shutil
import subprocess
import sys
from pathlib import Path

from netlist import ROOT, Netlist


def amps(x: float) -> str:
    for unit, k in (("mA", 1e-3), ("µA", 1e-6), ("nA", 1e-9)):
        if x >= k:
            return f"{x / k:.3g} {unit}"
    return f"{x / 1e-12:.3g} pA"


def main() -> int:
    here = Path(__file__).resolve().parents[1]
    if not (ROOT / ".tools/pdk/sky130_spice/models_tt.spice").exists():
        raise SystemExit("还没有晶体管模型：在课程根目录运行 python3 tools/setup.py --spice")
    exe = shutil.which("ngspice") or next((p for p in ("/opt/homebrew/bin/ngspice", "/usr/local/bin/ngspice") if Path(p).exists()), None)
    if not exe:
        raise SystemExit("没有找到 ngspice：macOS 运行 brew install ngspice，Ubuntu 运行 sudo apt install ngspice")
    out = subprocess.run([exe, "-b", "iddq.sp"], cwd=here, capture_output=True, text=True, errors="replace", check=False).stdout
    rows = [[float(x) for x in t.split()[1:]] for t in out.split("\n") if t.startswith("ROW ")]
    if len(rows) != 8:
        raise SystemExit("ngspice 没有跑完：\n" + out[-800:])
    print("m 和地之间    a   m 应当是    电源的静态电流    m 的电压    y 应当是  y 的电压")
    ok = True
    for r, va, i, vm, vy in rows:
        a = va > 0.9
        right = (vy > 0.9) == a                                  # 两次取反，y 应当等于 a
        ok = ok and (right or r <= 1000)
        name = "没有缺陷" if r > 1e12 else f"{r / 1000:g} kΩ".ljust(7)
        print(f"{name}{int(a):>9}{int(not a):>9}{amps(i):>19}{vm:>11.2f} V{int(a):>9}{vy:>9.2f} V{'' if right else '   ← 错了'}")
    if len(sys.argv) > 1:
        nl = Netlist(sys.argv[1])
        nw = sum(nl.lib[c["type"]]["leak"] for c in nl.cells.values())
        print(f"对照：{nl.top} 有 {len(nl.fn):,} 个门，工艺库里写的漏电加起来 {nw:.2f} nW，1.8 V 下是 {amps(nw * 1e-9 / 1.8)}")
    return 0 if ok else 1


if __name__ == "__main__":
    sys.exit(main())

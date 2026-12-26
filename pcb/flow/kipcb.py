#!/usr/bin/env python3
"""用 KiCad 自带的 Python 运行：只有它能 import pcbnew。不直接敲，由 pcb.py 调用。

    kipcb.py place  <板名> <目录>     目录里的网表 -> 摆好器件的 .kicad_pcb 和 board.json
    kipcb.py finish <板名> <目录>     再加上 routes.json 里的线和过孔、铺铜、丝印
"""
import sys
from pathlib import Path

import pcbnew

sys.dont_write_bytecode = True
sys.path.insert(0, str(Path(__file__).resolve().parent))
from lib import board  # noqa: E402

step, name, folder = sys.argv[1], sys.argv[2], Path(sys.argv[3])
b = board.load(name)
if step == "place":
    pcbnew.KIID.SeedGenerator(1)               # KiCad 给每样东西随机编号；定下种子，每次做出来的文件都一样
    from lib.kiplace import place
    place(b, folder)
else:
    pcbnew.KIID.SeedGenerator(2)               # 不能和上一步相同：会编出重复的号
    from lib.kifinish import finish
    finish(b, folder)

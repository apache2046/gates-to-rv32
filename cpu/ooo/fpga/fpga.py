#!/usr/bin/env python3
"""cost.py 调用：把双发射或者乱序的核放进同一块 FPGA，各要多少资源，最高能跑多快。
用的是 ../../tb/fpga.py，有四处不同：芯片换成大一号的 ECP5-85，两颗核才能在同一块上比；外壳各用各的 depth_top.sv；
乱序的核换了一种布线算法；布局布线同时最多跑两个。

用法：python3 -B fpga/fpga.py dual|ooo --files "a.sv …" --name 名字 [--defs "…"] [--seeds 3]"""
import sys
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

CPU = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(CPU / "tb"))
import fpga  # noqa: E402  （cpu/tb/fpga.py）

core = sys.argv.pop(1)
if core not in ("dual", "ooo"):
    sys.exit(__doc__)
fpga.HERE = CPU / "dual/tb" if core == "dual" else Path(__file__).resolve().parent
# 乱序的核占了这块芯片三分之二的查找表。nextpnr 默认的 router1 布了一个多小时也没有布完，router2 一分半钟就布好了。双发射的用默认的
ROUTER = ["--router", "router2"] if core == "ooo" else []
fpga.CHIP["ecp5"] = ("synth_ecp5", ["nextpnr-ecp5", "--85k", "--package", "CABGA381", "--speed", "6", "--lpf-allow-unconstrained", *ROUTER], "ECP5-85，速度等级 6")
fpga.ThreadPoolExecutor = lambda n: ThreadPoolExecutor(min(n, 2))
sys.argv[1:1] = ["ecp5"]
sys.exit(fpga.main())

#!/usr/bin/env python3
"""make fpga-ecp5 / fpga-ice40：用的是 ../../tb/fpga.py，只是外壳换成这个目录里的 depth_top.sv（取指口一次读两个字）。
布局布线同时最多跑两个：双发射的核比前面几颗大，一个就要占一两分钟。"""
import sys
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parents[1] / "tb"))
import fpga  # noqa: E402  （cpu/tb/fpga.py）

fpga.HERE = HERE
fpga.ThreadPoolExecutor = lambda n: ThreadPoolExecutor(min(n, 2))
sys.exit(fpga.main())

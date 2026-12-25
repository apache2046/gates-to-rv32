"""tb_drive.sv 的四种写法，Icarus 和 Verilator 各跑一遍，排成一张表。

    python3 -B drive.py
"""
import re

from lab import icarus, pad, run, verilator
from race import WAYS

FILES = ["counter.sv", "tb_drive.sv"]
sims = [icarus("tb_drive", FILES, "build/drive.vvp"), verilator("tb_drive", FILES, "build/v_drive")]

print(pad("   什么时候、怎样改 en", 32) + "Icarus   Verilator")
for how, way in enumerate(WAYS):
    counts = [re.search(r"数到 (\d+)", run([*sim, f"+how={how}"])[1]).group(1) for sim in sims]
    print(pad(f"{how}  {way}", 32) + f"{counts[0]:>4}{counts[1]:>11}")

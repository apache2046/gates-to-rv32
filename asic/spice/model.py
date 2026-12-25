#!/usr/bin/env python3
"""翻一翻晶体管的模型文件：有几档尺寸，每档几个参数，w=0.65 l=0.15 的 N 管用的是哪一档（make model）。"""
import re

from spicelib import ROOT

FILE = "nfet_01v8/sky130_fd_pr__nfet_01v8__tt.pm3.spice"
SHOW = [("toxe", "栅极绝缘层的等效厚度，米"), ("vth0", "阈值电压的拟合起点，伏"), ("u0", "载流子迁移率，m²/(V·s)"), ("vsat", "载流子的饱和速度，m/s"), ("cgso", "栅极和源极重叠处的电容，每米宽多少法"),
        ("saref", "定参数时用的样管，栅极到隔离槽的距离，米")]

text = (ROOT / ".tools/pdk/sky130_spice/models/cells" / FILE).read_text(encoding="utf-8")
models = text.split("\n.model ")[1:]
count = {len(re.findall(r"^\+\s*\w+\s*=", m, re.M)) for m in models}
print(FILE.split("/")[1])
print(f"  {len(models)} 档尺寸，每一档有 {max(count)} 行参数")
for m in models:
    lo_l, hi_l, lo_w, hi_w = (float(x) * 1e6 for x in re.search(r"lmin = (\S+) lmax = (\S+) wmin = (\S+) wmax = (\S+)", m).groups())
    if lo_l <= 0.15 < hi_l and lo_w <= 0.65 < hi_w:
        print(f"  w=0.65 l=0.15 用的是 {m.split()[0].split('__')[-1]}：宽 {lo_w:.2f} – {hi_w:.2f} µm，长 {lo_l:.2f} – {hi_l:.2f} µm")
        for k, zh in SHOW:
            v = float(re.search(rf"^\+\s*{k}\s*=\s*\{{?([-\d.e+]*\d)", m, re.M)[1])
            print(f"    {k:<6} {v:<12.4g} {zh}")
        break

"""几种芯片里各有多少种格子。数字来自 ../chips/*.json，那是从 nextpnr 自己的芯片数据库里取出来的
（重新取一遍：python3 ../../tools/fpga_view.py --sites up5k）。"""
import json
from pathlib import Path

NAME = {"hx1k": "iCE40 HX1K", "up5k": "iCE40 UP5K", "ecp5-25": "ECP5 LFE5U-25F", "gw1n-9": "Gowin GW1NR-9", "gw2a-18": "Gowin GW2AR-18"}
COL = [("查找表", ("ICESTORM_LC", "TRELLIS_COMB", "LUT4")), ("触发器", ("ICESTORM_LC", "TRELLIS_FF", "DFF")), ("块 RAM", ("ICESTORM_RAM", "DP16KD", "BSRAM")),
       ("乘法器", ("ICESTORM_DSP", "MULT18X18D", "MULT18X18")), ("PLL", ("ICESTORM_PLL", "EHXPLLL", "rPLL"))]
print(f"{'芯片':<14}\t平面图\t" + "\t".join(c for c, _ in COL))
for f, name in NAME.items():
    m = json.loads((Path(__file__).resolve().parent.parent / "chips" / f"{f}.json").read_text(encoding="utf-8"))
    print(f"{name:<16}\t{m['w']} × {m['h']}\t" + "\t".join(str(next((m["count"][k] for k in ks if k in m["count"]), 0)) for _, ks in COL))

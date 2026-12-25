"""第 board 章的生成器：整个系统的两份位流。还没有生成过的，写明“待测”，构建时给警告。"""
import json

from genlib import GenError, escape, gen, table
import markup
from runner import ROOT


@gen("board_soc")
def soc(pg, pos, kw, cap):
    f = ROOT / "fpga/board/results.json"
    d = json.loads(f.read_text(encoding="utf-8")) if f.exists() else {}
    name = {"soc-ulx3s": ("ULX3S", "完整的系统，64 KiB 内存，启动 ROM，逻辑分析仪", "40 MHz（PLL）"), "soc-icesugar": ("iCESugar", "多周期处理器，8 KiB 内存，程序装在位流里", "12 MHz（晶振）")}
    unit = {"TRELLIS_COMB": "查找表", "ICESTORM_LC": "逻辑单元", "DP16KD": "块 RAM", "ICESTORM_RAM": "块 RAM", "MULT18X18D": "乘法器"}
    rows = []
    for k, (b, what, clk) in name.items():
        r = d.get(k)
        if not r:
            pg.warns.append(f"待测：{k} 的位流（make {k}）")
            rows.append([b, what, clk, '<span style="color:var(--hot);font-weight:650">〔待测〕</span>', ""])
            continue
        if r["fmax"] < r["need"]:
            raise GenError(f"{k} 的时序没有过：{r['fmax']} MHz")
        rows.append([b, what, clk, f"<b>{r['fmax']:.1f} MHz</b>，余量 {100 * (r['fmax'] / r['need'] - 1):.0f}%", "，".join(f"{unit[u]} {a} / {t}" for u, (a, t) in r["used"].items() if u in unit)])
    return markup.figure(pg, '<div style="text-align:left">' + table(["板子", "装了什么", "时钟", "布线后最高", "用了多少"], rows) + "</div>", cap, cls="chart", ident="board_soc", src="实测数据", zoom=False)

"""第 mem 章的生成器：几张资源表和两张数据图，数字全部来自 labs/mem 里的命令。"""
import re

import chart
from genlib import chart_figure, code, gen, need, run, table

LAB = "labs/mem"
KEYS = ("查找表", "触发器", "LUT RAM", "块 RAM", "二选一", "单元总数")


def res(target: str, name: str, p: str = "") -> dict[str, int]:
    """make ice40-NAME / ecp5-NAME / gates-NAME 的结果，取成字典；没有出现的资源是 0。"""
    arg = f' P="{p}"' if p else ""
    out = run(f"make -s {target}-{name}{arg}", LAB).out
    got = {k: int(v) for k, v in re.findall(r"^\s+(\S.*?)\s+(\d+)(?:\s+（.*）)?$", out, re.M)}
    if not got:
        raise RuntimeError(f"{target}-{name} 没有打印资源：{out[-400:]}")
    return {k: got.get(k, 0) for k in KEYS}


@gen("mem_read")
def mem_read(pg, pos, kw, cap):
    """同样的 256 × 8，异步读和同步读在两种 FPGA 上各用什么。"""
    rows = []
    for name, how in (("ram_async", "异步读"), ("ram_sync", "同步读")):
        for t, chip in (("ice40", "iCE40"), ("ecp5", "ECP5")):
            r = res(t, name, "-set DEPTH 256")
            rows.append([how, chip] + [str(r[k]) for k in ("查找表", "触发器", "LUT RAM", "块 RAM")])
    return table(["256 × 8 的 RAM", "放进", "查找表", "触发器", "LUT RAM", "块 RAM"], rows, "..rrrr")


@gen("mem_modes")
def mem_modes(pg, pos, kw, cap):
    """写优先、读优先、不变：在两种 FPGA 上要不要外加电路。"""
    rows = []
    for name, how in (("bram_nc", "不变"), ("bram_wf", "写优先"), ("bram_rf", "读优先")):
        i, e = res("ice40", name), res("ecp5", name)
        rows.append([f"{how}（{code(name)}）", str(i["块 RAM"]), str(i["触发器"]), str(i["查找表"]), str(e["块 RAM"]), str(e["触发器"]), str(e["查找表"])])
    return table(["512 × 8，单口", "iCE40 块 RAM", "触发器", "查找表", "ECP5 块 RAM", "触发器", "查找表"], rows, ".rrrrrr")


@gen("mem_tiles")
def mem_tiles(pg, pos, kw, cap):
    """公式算的块数和 Yosys 数出来的块数。"""
    shapes = {"ice40": [(256, 16), (512, 8), (1024, 4), (2048, 2)], "ecp5": [(512, 36), (1024, 18), (2048, 9), (4096, 4), (8192, 2), (16384, 1)]}

    def plan(dev, w, d):
        return min(-(-w // sw) * -(-d // sd) for sd, sw in shapes[dev])
    rows = []
    for w, d in ((32, 2048), (12, 512), (8, 4096), (33, 512), (40, 700)):
        r = [f"{d // 1024}K × {w}" if d % 1024 == 0 else f"{d} × {w}"]
        for dev in ("ice40", "ecp5"):
            got = res(dev, "ram_2p", f"-set WIDTH {w} -set DEPTH {d}")
            r += [str(plan(dev, w, d)), str(got["块 RAM"]), str(got["查找表"])]
        rows.append(r)
    return table(["深 × 宽", "iCE40 估算", "实测", "外加查找表", "ECP5 估算", "实测", "外加查找表"], rows, ".rrrrrr")


@gen("mem_outreg")
def mem_outreg(pg, pos, kw, cap):
    """有没有输出寄存器：最慢的那条路由哪几段组成。"""
    bars, rows = [], []
    for v, name in ((0, "直接进加法器"), (1, "先寄存一级")):
        out = run(f'make -s path-ram_sum P="-set OUTREG {v}"', LAB)
        clk = need(out, r"从时钟沿到输出\s+([\d.]+) ns")
        logic = need(out, r"多是进位链\s+([\d.]+) ns")
        wire = need(out, r"^\s+连线\s+([\d.]+) ns")
        setup = need(out, r"建立时间\s+([\d.]+) ns")
        fmax = need(out, r"最高 (\d+) MHz", int)
        bars.append((f"{name}（{fmax} MHz）", [clk, logic, wire, setup]))
        rows.append([name, f"{clk:.2f}", f"{logic:.2f}", f"{wire:.2f}", f"{setup:.2f}", f"{clk + logic + wire + setup:.2f}", str(fmax)])
    c = chart.stack_hbar(bars, ["时钟沿到输出", "逻辑（进位链）", "连线", "建立时间"], title="最慢的一条路，一段一段加起来（ns）", unit=" ns", w=700, bar=22, gap=14)
    return chart_figure(pg, [c], cap, ["RAM 的输出", "时钟沿到输出", "逻辑", "连线", "建立时间", "合计 ns", "最高 MHz"], rows, ident="outreg", src="nextpnr-ice40 实测")


@gen("mem_ports")
def mem_ports(pg, pos, kw, cap):
    """寄存器堆的端口数和电路大小。"""
    cfg = [(1, 1), (2, 1), (3, 1), (4, 1), (2, 2), (4, 2)]
    bars, rows = [], []
    for r, w in cfg:
        p = f"-set NR {r} -set NW {w}"
        g, e = res("gates", "rf_ports", p), res("ecp5", "rf_ports", p)
        name = f"{r} 读 {w} 写"
        bars.append((name, g["单元总数"]))
        rows.append([name, f'{g["单元总数"]:,}', f'{g["触发器"]:,}', f'{g["二选一"]:,}', f'{e["LUT RAM"]:,}', f'{e["触发器"]:,}', f'{e["查找表"]:,}'])
    c = chart.hbar_chart(bars, title="32 × 32 寄存器堆：通用门的单元总数", w=640)
    return chart_figure(pg, [c], cap, ["端口", "单元总数", "触发器", "二选一", "ECP5 LUT RAM", "ECP5 触发器", "ECP5 查找表"], rows, ident="ports", src="Yosys 实测")


@gen("mem_ecc")
def mem_ecc(pg, pos, kw, cap):
    """纠错码的编码器和解码器有多大、多慢。"""
    rows = []
    for name, how in (("secded_enc", "编码器"), ("secded_dec", "解码器")):
        g, i = res("gates", name), res("ice40", name)
        level = need(run(f"make -s depth-{name}", LAB), r"最长的组合路径：(\d+) 级门", int)
        rows.append([f"{how}（{code(name)}）", str(g["单元总数"]), str(level), str(i["查找表"])])
    return table(["32 位数据，7 位校验", "通用门", "最长的路要穿过几级", "iCE40 查找表"], rows, ".rrr")

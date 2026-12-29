"""整台小计算机：处理器加一块 1 KB 的 SRAM 宏。和 asic/gds/designs/soc 是同一份 RTL、同一块宏，比的是最小要多大一片芯片。

    python3 soc.py plan [行数] [格数]              只画平面规划，报出芯片多大
    python3 soc.py tool 名字 网表 行数 [格数]      同样形状的平面规划，单元全部交给工具摆；网表的写法见 nets.py，例如 :ll_a1_icg_g4
    python3 soc.py recipe 名字 网表 行数 [格数] [spread=0.04]   再把寄存器堆钉成一块，其余的仍然交给工具；网表要带 +rf，例如 rtl_tool+rf:ll_a2_g4
手工的那一颗：python3 core.py make 名字 soc rows=44 sites=1110；两边都用 python3 core.py route 名字 接着做到底。
"""
from __future__ import annotations

import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[2]
sys.path[:0] = [str(HERE), str(ROOT / "asic/hand/lib"), str(ROOT / "tools")]
import flow as F  # noqa: E402
import hand as H  # noqa: E402
import pnr  # noqa: E402

NAME = "sky130_sram_1kbyte_1rw1r_32x256_8"
W, HGT = 479.78, 397.5                                         # 宏的外形，µm
UP, DOWN = 0.525, 0.625                                        # 存储器时钟在周期的几成处上升、下降


def macro(at: tuple[float, float]) -> dict:
    d = pnr.pdk() / "libs.ref/sky130_sram_macros"
    d = d if d.is_dir() else HERE / "build/sram"               # 有的机器上 PDK 只装了标准单元，宏的四份文件另外拷一份
    return {"inst": "u_ram", "lef": str(d / f"lef/{NAME}.lef"), "lib": str(d / f"lib/{NAME}_TT_1p8V_25C.lib"), "gds": str(d / f"gds/{NAME}.gds"), "spice": str(d / f"spice/{NAME}.spice"), "at": at}


def sdc(up: float = UP, down: float = DOWN) -> str:
    """和 asic/gds/designs/soc/soc.sdc 说的是同一件事。"""
    return f"""create_clock -name clk -period @T@ [get_ports clk]
create_clock -name clk_mem -period @T@ -waveform [list [expr {up} * @T@] [expr {down} * @T@]] [get_ports clk_mem]
set clks [get_clocks {{clk clk_mem}}]
set ins [get_ports {{rst load ld_valid ld_byte[*]}}]
set_input_delay [expr 0.2 * @T@] -clock [get_clocks clk] $ins
set_output_delay [expr 0.2 * @T@] -clock [get_clocks clk] [all_outputs]
set_driving_cell -lib_cell sky130_fd_sc_hd__inv_2 -pin Y $ins
set_driving_cell -lib_cell sky130_fd_sc_hd__clkinv_2 -pin Y [get_ports {{clk clk_mem}}]
set_load 0.033442 [all_outputs]
set_max_fanout 100 [current_design]
set_max_transition 0.75 [current_design]
set_max_capacitance 0.2 [current_design]
set_clock_uncertainty 0.25 $clks
set_clock_transition 0.15 $clks
set_timing_derate -early 0.95
set_timing_derate -late 1.05
"""


def room(rows: int = 44, sites: int = 1110, gap: float = 5.0, top: float = 14.0) -> dict:
    """宏在上面，所有单元放在它下面的一条里。gap：宏和这一条之间留多宽走线；top：宏顶上留多宽。"""
    w, y = (sites + 2 * H.MX) * H.SITE, (H.MY + rows) * H.ROW + gap
    h = round((y + HGT + top) / 0.34) * 0.34
    return {"rows": rows, "sites": sites, "die": (round(w, 3), round(h, 3)), "macro": macro((round((w - W) / 2 / 0.46) * 0.46, round(y, 2)))}


def plan(rows: int = 44, sites: int = 1110, gap: float = 5.0, top: float = 14.0, s0: int = 0, r0: int | None = None, mirror: bool = False, upside: bool = False) -> dict:
    """手工的平面规划：再把寄存器堆整齐的那一块放进这一条里。"""
    return {**H.rf_plan(rows, sites, r0, s0, inst="u_cpu.u_core.u_regs.rf.", mirror=mirror, upside=upside), **room(rows, sites, gap, top)}


def tool(name: str, net: str, rows: int, sites: int = 1110, push: float = 0.15) -> dict:
    """工具这一边：平面规划的形状一样，条高一些；摆放、时钟树、修时序全部归工具。设置和核的最后一轮相同（sweep.py 的 FINAL 和 LEAN，看着时序摆）：
    时钟树只种到门控单元，边沿瞄准 1.2 ns，hold 留 0.1，全局布线以后再修两遍，摆合法以后再搜一遍。"""
    import nets
    import sweep
    q = room(rows, sites)
    k = knobs(q)
    k["sdc_all"] = k["sdc_all"].replace("set_max_transition 0.75", "set_max_transition 1.2")
    cts = sweep.CTS["root"].replace("-clk_nets clk", '-clk_nets "clk clk_mem"')
    return F.place({"name": name, "net": str(nets.path("soc/" + net)), "die": q["die"], **sweep.FINAL, **sweep.LEAN, "timing_driven": True, **k, "sdc": H.latch_sdc() if net.startswith("rtl_tool:") else "", "cts_args": cts, "push": push, "allow_congestion": True})


def recipe(name: str, net: str, rows: int, sites: int = 1110, push: float = 0.15, mirror: bool = True, s0: int = 0, spread: float = 0.12, away: bool = True, low: bool = False) -> dict:
    """同样的设置，只多一件事：寄存器堆照算好的坐标钉成一块。其余的单元、时钟树、修时序全部归工具。
    spread：全局摆放的目标密度比平均值高多少。阵列已经占掉一头，再许工具往一处挤，单元就堆在阵列底下那几行里，右边空着，线却排不下。
    away：芯片的引脚不放在阵列那一头。low：阵列上下翻过来、放在最底下，别的单元夹在它和宏之间。"""
    import nets
    import sweep
    q = plan(rows, sites, mirror=bool(mirror), s0=int(s0), **({"r0": 0, "upside": True} if low else {}))
    k = knobs(q)
    k["sdc_all"] = k["sdc_all"].replace("set_max_transition 0.75", "set_max_transition 1.2")
    k["hooks"] = {**k["hooks"], **sweep.pinned(q["fixed"])}
    cts = sweep.CTS["root"].replace("-clk_nets clk", '-clk_nets "clk clk_mem"')
    fixed = {i: (s * H.SITE, r * H.ROW, H.ORIENT[(r % 2, f)]) for i, (r, s, f) in q["fixed"].items()}
    free = (rows * sites - 35 * 496) * H.SITE * H.ROW          # 阵列占 35 行、496 格；别的单元综合完 30,500 µm²
    wide = (s0 + 496 + H.MX) * H.SITE
    return F.place({"name": name, "net": str(nets.path("soc/" + net)), "die": q["die"], **sweep.FINAL, **sweep.LEAN, "timing_driven": True, **k, "sdc": H.rf_sdc("u_cpu.u_core.u_regs.rf."), "cts_args": cts, "push": push, "fixed": fixed, "own_taps": q["taps"],
                    "density": round(min(0.95, 30500 / free + spread), 3), "allow_congestion": True, **({"pins_avoid": ["left:*", "top:*", f"bottom:0-{wide:.0f}"]} if away else {})})


def knobs(q: dict) -> dict:
    """平面规划 → flow.py 要的那几项。"""
    limit = round(1000 * (H.MY + q["rows"] - 0.5) * H.ROW)
    return {"top": "soc_top", "macros": [q["macro"]], "macro_halo": (2, 2), "sdc_all": sdc(), "pdn": {"vpitch": 60, "voff": 15, "hpitch": 60, "hoff": 15},
            "hooks": {"after_floorplan": f"foreach r [$block getRows] {{ if {{[[$r getBBox] yMin] > {limit}}} {{ odb::dbRow_destroy $r }} }}"}}


if __name__ == "__main__":
    a = sys.argv[1:]
    if a[:1] == ["plan"]:
        q = plan(*map(int, a[1:3]))
        print(f"芯片 {q['die'][0]:.1f} × {q['die'][1]:.1f} µm = {q['die'][0] * q['die'][1]:,.0f} µm²；单元那一条 {q['rows']} 行 × {q['sites']} 格 = {q['rows'] * q['sites'] * H.ROW * H.SITE:,.0f} µm²；宏在 {q['macro']['at']}")
    elif a[:1] in (["tool"], ["recipe"]):
        nums, opt = [int(x) for x in a[3:] if x.isdigit()], {k: float(v) for k, v in (x.split("=") for x in a[3:] if "=" in x)}
        r = {"tool": tool, "recipe": recipe}[a[0]](a[1], a[2], *nums, **opt)
        print(F.HEAD)
        print(F.line(r), flush=True)
        if "route" in a and "error" not in r:
            import core
            core.route(a[1], 4)
    else:
        print(__doc__)

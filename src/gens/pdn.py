"""pdn 一章的数据图和表。画图的代码是 asic/pdn/plots.py（读者用 make plot-… 画的是同一份），这里只负责运行、取数据、套上图注。"""
from __future__ import annotations

import csv
import json
from pathlib import Path

import chart
import runner
from genlib import chart_figure, data_block, gen, lab_module, table

HERE = Path(__file__).resolve().parents[2] / "asic" / "pdn"
# 每张图除了 plots.py 和 xyplot.py，还用到哪些文件
USES = {"current": ["pulse.py", "data/rv32_current.csv"],
        "droop": ["pulse.py", "grid.py", "mesh.py", "tech.py", "data/rv32_current.csv", "data/rv32_cells.csv", "data/rv32_grid.csv", "data/rv32_area.csv", "data/cellcap.csv"],
        "volts": ["sta.py", "data/rv32_volts.csv"], "xtalk": ["ng.py", "xtalk.py", "xtalk.sp", "cap2d.py", ".spiceinit"], "align": ["ng.py", "xtalk.py", "xtalk.sp", "cap2d.py", ".spiceinit"]}


def scope(*files: str) -> list[str]:
    return ["asic/spice/xyplot.py", *(f"asic/pdn/{f}" for f in files)]


@gen("pdn_plot")
def pdn_plot(pg, pos, kw, cap):
    """@gen pdn_plot 名字 :: 图注　　名字见 plots.PLOTS"""
    r = runner.run(f"python3 -B plots.py {pos[0]} --json", "asic/pdn", scope=scope("plots.py", *USES[pos[0]]))
    if r.rc:
        raise RuntimeError(f"plots.py {pos[0]} 返回 {r.rc}\n{r.out[-1500:]}")
    d = json.loads(r.out.strip().splitlines()[-1])
    return chart_figure(pg, d["svgs"], cap, d["head"], d["rows"], ident=f"pdn_{pos[0]}")


@gen("pdn_data")
def pdn_data(pg, pos, kw, cap):
    """@gen pdn_data：供电网格的数据，给 src/widgets/pdn_grid.js 用（和 asic/pdn/widget_check.py 核对时用的是同一份）。"""
    r = runner.run("python3 -B -c \"import json, widget_check; print(json.dumps(widget_check.block()))\"", "asic/pdn",
                   scope=scope("widget_check.py", "grid.py", "mesh.py", "tech.py", "data/rv32_cells.csv", "data/rv32_grid.csv"))
    if r.rc:
        raise RuntimeError(r.out[-1500:])
    return data_block("pdn-grid-data", json.loads(r.out.strip().splitlines()[-1]))


def rows(name: str) -> list[dict]:
    with open(HERE / "data" / name, encoding="utf-8") as f:
        return list(csv.DictReader(f))


@gen("pdn_share")
def pdn_share(pg, pos, kw, cap):
    """一根线的电容里，和邻居之间的占几成：处理器全部连线的分布。"""
    h = [(float(r["share_from"]), int(r["nets"])) for r in rows("rv32_share.csv")]
    svg = chart.col_chart([n for _, n in h], [f"{a * 100:.0f}" for a, _ in h], title="处理器的 11,833 根线，按“和邻居之间的电容占几成”分组", xlabel="从百分之几开始，每组宽 5%", unit=" 根", pw=720, h=250)
    return chart_figure(pg, [svg], cap, ["占百分之几", "几根线"], [[f"{a * 100:.0f} – {a * 100 + 5:.0f}", f"{n:,}"] for a, n in h], ident="pdn_share")


@gen("pdn_limits")
def pdn_limits(pg, pos, kw, cap):
    """技术 LEF 里每一层的上限，和两种电源条的电阻放在一起。"""
    tech = lab_module("asic/pdn/tech.py")
    out = [[tech.ZH[k] + f"（{k}）", f"{tech.THICK[k]:g}", f"{tech.R_SHEET[k]:g}", f"{tech.I_WIRE[k]:g}", f"{tech.I_WIRE[k] / tech.THICK[k] / 10:.2f}"] for k in ("met1", "met2", "met3", "met4", "met5")]
    vias = [[f"第 {n} – {n + 1} 层之间，一个通孔", "", f"{tech.R_VIA[k]:g} Ω", f"{tech.I_VIA[k]:g} mA", ""] for n, k in enumerate(("via", "via2", "via3", "via4"), 1)]
    return table(["", "厚度 µm", "电阻 Ω/方", "上限 mA/µm", "折合 MA/cm²"], out + vias, ".rrrr")


@gen("pdn_soc")
def pdn_soc(pg, pos, kw, cap):
    """练习里用的一份报告：本书 SoC 的 metrics.json 里和线有关的几项。"""
    d = {r["key"]: float(r["value"]) for r in rows("soc_report.csv")}
    items = [("慢工艺角，最差的 setup 余量", f"{d['timing__setup__ws']:+.3f} ns（周期 20 ns）"), ("最差的 hold 余量", f"{d['timing__hold__ws']:+.3f} ns"), ("时钟树上最大的 skew", f"{abs(d['clock__skew__worst_hold']):.3f} ns"),
             ("转换时间超过 0.75 ns 的地方", f"{d['design__max_slew_violation__count']:.0f} 处"), ("负载超过上限的地方", f"{d['design__max_cap_violation__count']:.0f} 处"), ("天线违规", f"{d['antenna__violating__nets']:.0f}"), ("DRC 违规", f"{d['route__drc_errors']:.0f}"),
             ("最大的静态压降", f"{d['ir__drop__worst'] * 1e3:.3f} mV"), ("总功耗", f"{d['power__total'] * 1e3:.2f} mW"), ("一共多长的线，最长一根", f"{d['route__wirelength'] / 1000:.0f} mm，{d['route__wirelength__max']:.0f} µm"), ("通孔", f"{d['route__vias']:,.0f} 个，全部是单个的")]
    return table(["报告里的一行", "数"], [[a, b] for a, b in items], ".r")

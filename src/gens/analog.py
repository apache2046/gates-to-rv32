"""analog 一章的数据图。画图的代码就是 asic/analog/analog_plots.py（读者用 make plot-… 画的是同一份），这里只负责运行、取数据、套上图注。"""
from __future__ import annotations

import json
from pathlib import Path

import runner
from genlib import chart_figure, data_block, gen, lab_module

HERE = Path(__file__).resolve().parents[2] / "asic" / "analog"
analog_plots = lab_module("asic/analog/analog_plots.py")
BASE = ["asic/analog/anlib.py", "asic/analog/.spiceinit"]


def analog(cmd: str, *files: str, save: tuple[str, ...] = ()) -> runner.Result:
    """在 asic/analog 里运行；只有点名的文件变了才重跑。"""
    r = runner.run(cmd, "asic/analog", save=[f"build/{f}" for f in save], scope=[*BASE, *(f"asic/analog/{f}" for f in files)])
    if r.rc:
        raise RuntimeError(f"{cmd} 返回 {r.rc}\n{r.out[-1500:]}")
    return r


def columns(r: runner.Result, name: str) -> list[list[float]]:
    lines = [[float(x) for x in t.split()] for t in r.files[f"build/{name}"].read_text().splitlines() if t.strip()]
    cols = list(zip(*lines))
    return [list(cols[0])] + [list(c) for c in cols[1::2]]


@gen("analog_plot")
def analog_plot(pg, pos, kw, cap):
    """@gen analog_plot 名字 :: 图注　　名字见 analog_plots.PLOTS"""
    cmds, files, draw, src = analog_plots.PLOTS[pos[0]]
    rs = [analog(c, *src, save=tuple(files)) for c in cmds]
    svgs, head, rows = draw([None if files else json.loads(r.out) for r in rs], lambda name: columns(rs[0], name))
    return chart_figure(pg, svgs, cap, head, rows, ident=f"analog_{pos[0]}")


@gen("analog_data")
def analog_data(pg, pos, kw, cap):
    """@gen analog_data bandgap|pll：把量出来的曲线嵌进页面，给 src/widgets/analog_*.js 用。"""
    cmds, _, _, src = analog_plots.PLOTS["r2" if pos[0] == "bandgap" else "vco"]
    d = json.loads(analog(cmds[0], *src).out)
    if pos[0] == "bandgap":
        return data_block("analog-bandgap-data", {"t": d["t"], "ref": {k: [round(x, 5) for x in v] for k, v in d["ref"].items()}})
    return data_block("analog-pll-data", {"v": d[0], "f": d[1]})

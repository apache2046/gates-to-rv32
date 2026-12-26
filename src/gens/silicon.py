"""silicon 一章的数据图。画图的代码就是 asic/device/device_plots.py（读者用 make plot-… 画的是同一份），这里只负责运行、取数据、套上图注。"""
from __future__ import annotations

import json
from pathlib import Path

import runner
from genlib import chart_figure, data_block, gen, lab_module

HERE = Path(__file__).resolve().parents[2] / "asic" / "device"
device_plots = lab_module("asic/device/device_plots.py")

LIB = ["silicon.py", "solver.py", "diode.py", "mos.py", "textbook.py", "show.py"]
# 每个实验除了公用的几份，还用到哪些文件
MORE = {"moscap.py": ["data/ihp_moscap.csv"], "realdiode.py": ["data/ihp_diode.csv"], "mosfet.py": ["ng.py", "data/ihp_nmos.csv", "data/ihp_body.csv"],
        "short.py": ["ng.py", "data/ihp_nmos.csv"], "barrier.py": ["ng.py", "short.py"], "speed.py": ["ng.py", "short.py", "barrier.py"], "temp.py": ["ng.py", "data/ihp_temp.csv"], "iv.py": ["pn.py"]}
WHERE = {"pn": "仿真器和公式", "carriers": "由公式计算", "bernoulli": "由公式计算", "iv": "仿真器 · 实测数据", "moscap": "仿真器 · 实测数据", "mosfet": "仿真器 · ngspice", "short": "ngspice · 实测数据", "speed": "仿真器 · ngspice",
         "barrier": "仿真器 · ngspice", "temp": "ngspice · 实测数据"}


def lab(command: str) -> dict:
    """在 asic/device 里运行一个实验，取它的数据；只有用到的文件变了才重跑。"""
    script = command.split()[0]
    r = runner.run(f"python3 -B {command} --json", "asic/device", scope=[f"asic/device/{f}" for f in [*LIB, script, *MORE.get(script, [])]])
    if r.rc:
        raise RuntimeError(f"{command} 返回 {r.rc}\n{r.out[-1500:]}")
    return json.loads(r.out.strip().splitlines()[-1])


@gen("silicon_plot")
def silicon_plot(pg, pos, kw, cap):
    """@gen silicon_plot 名字 :: 图注　　名字见 device_plots.PLOTS"""
    commands, draw = device_plots.PLOTS[pos[0]]
    svgs, head, rows = draw([lab(c) for c in commands])
    return chart_figure(pg, svgs, cap, head, rows, ident=f"silicon_{pos[0]}", src=WHERE[pos[0]])


@gen("silicon_data")
def silicon_data(pg, pos, kw, cap):
    """@gen silicon_data short：九种长度的阈值，给 src/widgets/silicon_barrier.js 画绿点用。"""
    return data_block("silicon-short-data", [[r["length"], round(r["vt"], 4)] for r in lab("short.py")["rows"]])

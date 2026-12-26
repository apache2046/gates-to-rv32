"""一个边沿沿着线走：横着是位置，往远处是时间，高低是电压。
数据：pcb/si/line.py 算出来的（20 Ω 的驱动器，0.3 ns 的边沿，76 Ω、100 mm 的线，线尾开路；后一步在驱动器旁边串 56 Ω），
    python3 -B pcb/si/scene_data.py src/scenes/data
100 mm 画成 40 格，1 ns 画成 11 格，1 V 画成 3 格。颜色按 PSRAM 的手册分：0.4 V 以下是 0，2.9 V 以上是 1，超过 3.8 V 不允许。"""
# data: src/scenes/data/si_wave.json
import json
from pathlib import Path

from _si_relief import bands, fans, skirt
from kit import Scene

D = json.loads((Path(__file__).resolve().parent / "data/si_wave.json").read_text(encoding="utf-8"))
WIDE, NS, UP = 40.0, 11.0, 3.0
LEVELS = (0.4, 2.9, 3.8)
TINTS = ("#dbe4ef", "#f3d38a", "#5cc0a4", "#d8413c")
STEP, TD = D["every"] * 1e9, D["mm"] * 5.70e-3                 # 一行多少 ns；走一趟多少 ns
s = Scene(azim=-30, elev=36, size=(1500, 1120))


def x(i):
    return WIDE * i / (len(D["open"]["at"][0]) - 1)


def y(j):
    return NS * STEP * j


def volt(name, ns, where):
    """某一时刻（ns）、某一处（0 是驱动器，1 是线尾）的电压，和它在图上的位置。"""
    row = D[name]["at"][round(ns / STEP)]
    i = round(where * (len(row) - 1))
    return x(i), y(round(ns / STEP)), row[i] * UP


def relief(name, until=None):
    grid, mids = ([[v * UP for v in r] for r in D[name][k]] for k in ("at", "mid"))
    with s.group("volt", "电压"):
        for (verts, faces), tint in zip(bands(fans(grid, mids, x, y), [v * UP for v in LEVELS]), TINTS):
            if faces:
                s.mesh("white", verts, faces, smooth=False, tint=tint, name=name, until=until)
        s.mesh("white", *skirt(grid, x, y, -0.6), tint="#b9c6d6", name=name + "_side", until=until)


LONG = y(len(D["open"]["at"]) - 1)
s.step("线尾开路", "波到了线尾翻高一截，弹回来，再弹过去，几个来回才平")
with s.group("line", "线"):
    s.box("copper", (0, -2.2, -0.6), (WIDE, -1.0, 0.0), bevel=0.1)
relief("open", until=1)
s.label("驱动器", (0, -1.6, 0), side="L")
s.label("线尾", (WIDE, -1.6, 0), sub="离驱动器 100 mm", side="R")
s.label("波前", volt("open", 0.6 * TD + 0.16, 0.6), sub="斜着走：每毫米 5.7 ps", side="B", steps=(1, 1))
s.label("到了线尾：5.2 V", volt("open", TD + 0.24, 0.94), sub="红色超过手册的上限", side="R", steps=(1, 1))
s.label("弹回来又掉下去", volt("open", 3 * TD + 0.75, 1.0), sub="2.2 V，已经不算 1", side="R", steps=(1, 1))
s.step("串一只 56 Ω", "先走过去半高的一层，到线尾翻成满幅，弹回来正好填平，再也不动")
relief("matched")
s.label("半高：1.65 V", volt("matched", 0.13 * TD + 0.5, 0.13), sub="中间的接收脚先看见它", side="L", steps=(2, 2))
s.label("一次到位：3.3 V", volt("matched", TD + 0.9, 1.0), side="R", steps=(2, 2))
s.dim(f"{LONG / NS:.1f} ns", (0, LONG, -0.6), (0, 0, -0.6), off=18, steps=(1, 2))
s.done()

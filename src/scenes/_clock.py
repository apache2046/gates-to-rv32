"""把布完线的时钟树立起来：平面上的位置全是真的（单元、连线取自最后的 DEF），高度只表示“第几级”，和金属的层没有关系。gds_clock 等场景用它。"""
from __future__ import annotations

import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
sys.path[:0] = [str(ROOT / "tools")]
from gds_pics import Design, role  # noqa: E402

HUE = ["#b3340c", "#d64d10", "#ea7424", "#f3a043"]      # 缓冲器和它们之间的线：从引脚那一级的深橙到后面的浅橙
LEAF = "#86b8f2"                                        # 最后一段，从缓冲器到触发器：和触发器同一种蓝，浅一些


class Tree:
    """levels[k] = {"nets": [线名…], "bufs": [(缓冲器, 输入脚)…]}：第 k 级的缓冲器，和它们各自推的那条线。第 0 级没有缓冲器，线就是从引脚进来的那一根。
    sinks = [(触发器, 时钟脚, 挂在第几级后面)…]"""

    def __init__(self, design: str, tag: str = "run"):
        self.ds = Design(design, tag)
        d = self.d = self.ds.final
        out = {i: n.name for n in d.nets.values() for i, p in n.pins if p in ("X", "Y") and i in d.insts and role(d.insts[i]) == "clk"}
        self.levels, self.sinks = [{"nets": ["clk"], "bufs": []}], []
        while True:
            bufs = []
            for net in self.levels[-1]["nets"]:
                for i, p in d.nets[net].pins:
                    if i in out and p not in ("X", "Y"):
                        bufs.append((i, p))
                    elif i in d.insts and role(d.insts[i]) == "ff":
                        self.sinks.append((i, p, len(self.levels) - 1))
            if not bufs:
                break
            self.levels.append({"nets": [out[i] for i, _ in bufs], "bufs": bufs})

    def wires(self, net: str, w: float) -> list[tuple[float, float, float, float]]:
        """一条线在平面上走过的每一段，画成宽 w 的长方形。"""
        um, h, res = self.d.um, w / 2, []
        for g in self.d.nets[net].segs:
            if not g.via and g.w != -1 and (g.x0, g.y0) != (g.x1, g.y1):
                res.append((um(min(g.x0, g.x1)) - h, um(min(g.y0, g.y1)) - h, um(max(g.x0, g.x1)) + h, um(max(g.y0, g.y1)) + h))
        return res

    def pin(self, name: str = "clk") -> tuple[float, float]:
        """芯片边上的一只引脚在哪里。"""
        _, x0, y0, x1, y1 = self.d.ports[name]["rects"][0]
        return self.d.um(x0 + x1) / 2, self.d.um(y0 + y1) / 2

    def at(self, inst: str, pin: str) -> tuple[float, float]:
        """单元的一只脚在哪里。"""
        return self.ds.pin_at(self.d.insts[inst], pin, self.d)

    def box(self, inst: str) -> tuple[float, float, float, float]:
        return self.ds.box(self.d.insts[inst], self.d)

    def cells(self, *skip: str) -> list[tuple[float, float, float, float]]:
        return [self.ds.box(i, self.d) for i in self.d.insts.values() if role(i) not in skip]


def floor(s, t: Tree, *, thick: float, cell: float) -> None:
    """硅片和上面的单元：灰色是别的单元，蓝色是触发器。"""
    x0, y0, x1, y1 = (t.d.um(v) for v in t.d.die)
    with s.group("floor", "硅片和别的单元"):
        s.box("psub", (x0, y0, -thick), (x1, y1, 0), bevel=0)
        s.boxes("grey", [(a, b, 0, c, d, cell) for a, b, c, d in t.cells("fill", "tap", "end", "ff", "clk")], bevel=0)
    with s.group("ff", "触发器"):
        s.boxes("blue", [(a, b, 0, c, d, cell * 1.6) for a, b, c, d in (t.box(i) for i, _, _ in t.sinks)], bevel=0)


def _wires(s, t: Tree, k: int, z: float, w: float, tint: str) -> None:
    s.boxes("met2", [(a, b, z - w / 2, c, d, z + w / 2) for n in t.levels[k]["nets"] for a, b, c, d in t.wires(n, w)], bevel=0, tint=tint)


def stage(s, t: Tree, k: int, z: list[float], w: list[float], *, high: float = 1.0) -> None:
    """第 k 级：从上一级来的线（画在 z[k - 1]），一根根引线垂下来，接到这一级的缓冲器（站在 z[k]）。high：缓冲器画多高。"""
    hue, up = HUE[min(k - 1, len(HUE) - 1)], t.levels[k]["bufs"]
    with s.group(f"l{k}", f"第 {k} 级"):
        _wires(s, t, k - 1, z[k - 1], w[k - 1], hue)
        r = w[k - 1] * 0.45
        s.boxes("met2", [(x - r, y - r, z[k] + high, x + r, y + r, z[k - 1]) for x, y in (t.at(i, p) for i, p in up)], bevel=0, tint=hue)
        s.boxes("met2", [(a, b, z[k], c, d, z[k] + high) for a, b, c, d in (t.box(i) for i, _ in up)], bevel=0, tint=HUE[min(k, len(HUE) - 1)])


def leaves(s, t: Tree, z: list[float], w: list[float], *, cell: float) -> None:
    """最后一段：从最后一级的缓冲器到每一只触发器。"""
    k = len(t.levels) - 1
    with s.group("leaf", "最后一段"):
        _wires(s, t, k, z[k], w[k], LEAF)
        r = w[k] * 0.45
        s.boxes("met2", [(x - r, y - r, cell * 1.6, x + r, y + r, z[k]) for x, y in (t.at(i, p) for i, p, _ in t.sinks)], bevel=0, tint=LEAF)

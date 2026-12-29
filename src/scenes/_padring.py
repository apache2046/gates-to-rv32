"""把一整颗芯片搭起来，padring_chip 和 padring_esd 共用；它自己不是场景。单位 mm，三个方向同一个比例。
图形取自做好的 GDS，由 asic/chip/survey.py 量出来，存在 asic/chip/rec/shapes_scene_*.json；各层的高度取自 src/scenes/data/stack_sg13g2.csv。
画了的：焊盘、IO 单元的外形、最上面两层厚金属、SRAM 宏的外形和垫在它上面的 Metal5、标准单元（隔得不到 3 µm 的并成一条）。
没有画的：信号线、填充块、玻璃。硅片厚 0.254 mm，和封装那一章的场景 package_qfn 一样；方向也一样，第 1 脚在左上角。"""
from __future__ import annotations

import json
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
THICK = 0.254
M1, M4, M5, TM1, TM2 = 0.00106, 0.00415, (0.00469, 0.00518), (0.00603, 0.00803), (0.01083, 0.01383)
KIND, SIGNAL = {"IOVdd": "#a8842c", "Vdd": "#7462b4", "IOVss": "#3f8a55", "Vss": "#3f8a55"}, "#3d8a84"


class Chip:
    def __init__(self, design: str):
        self.d = json.loads((ROOT / f"asic/chip/rec/shapes_scene_{design}.json").read_text(encoding="utf-8"))
        self.k = self.d["unit"] / 1000
        self.w, self.h = (v / 1000 for v in self.d["die"])
        pads = self.d["pad"]
        near = lambda k, sign: [p for p in pads if (p[k] + p[k + 2]) * self.k * sign > (self.w, self.h)[k] - 0.3]  # noqa: E731
        # 每条边上的焊盘，都按引脚的次序：从左上角开始，逆时针
        self.west, self.south = sorted(near(0, -1), key=lambda p: -p[1]), sorted(near(1, -1), key=lambda p: p[0])
        self.east, self.north = sorted(near(0, 1), key=lambda p: p[1]), sorted(near(1, 1), key=lambda p: -p[0])

    def mid(self, p, z: float = TM2[1]) -> tuple[float, float, float]:
        """一个长方形的中心。"""
        return (p[0] + p[2]) / 2 * self.k, (p[1] + p[3]) / 2 * self.k, z

    def slab(self, rects, lo: float, hi: float) -> list:
        k = self.k
        return [(a * k, b * k, lo, c * k, d * k, hi) for a, b, c, d in rects]

    def layer(self, s, shapes: dict, z, tint: str) -> None:
        """一层厚金属：长方形一次画完，带斜角的几块单独拉高。"""
        s.boxes("aluminium", self.slab(shapes["r"], *z), bevel=0, tint=tint)
        for p in shapes["p"]:
            s.prism("aluminium", [(x * self.k, y * self.k) for x, y in zip(p[::2], p[1::2])], *z, bevel=0, tint=tint)

    def build(self, s) -> None:
        d, w, h = self.d, self.w, self.h
        with s.group("die", "硅片"):
            s.box("die", (-w / 2, -h / 2, -THICK), (w / 2, h / 2, 0), bevel=0.003)
        with s.group("io", "IO 单元"):
            for tint in sorted({KIND.get(r[0], SIGNAL) for r in d["io"]}):
                s.boxes("grey", self.slab([r[1:] for r in d["io"] if KIND.get(r[0], SIGNAL) == tint], 0, M5[1]), bevel=0, tint=tint)
        with s.group("cells", "标准单元"):
            s.boxes("blue", self.slab(d["cells"], 0, M1), bevel=0, tint="#5b8ae0")
        with s.group("ram", "SRAM 宏", lift=0.05):
            s.boxes("grey", self.slab([r[1:] for r in d["ram"]], 0, M4), bevel=0, tint="#d0903c")
            s.boxes("aluminium", self.slab(d["m5"], *M5), bevel=0, tint="#a9adb5")
        with s.group("tm1", "电源网格", lift=0.12):
            self.layer(s, d["tm1"], TM1, "#c3c8d0")
        with s.group("tm2", "焊盘和电源环", lift=0.2):
            self.layer(s, d["tm2"], TM2, "#aab3c0")
            s.boxes("aluminium", self.slab(d["pad"], *TM2), bevel=0, tint="#aab3c0")
            s.boxes("aluminium", self.slab(d["open"], TM2[1] - 0.001, TM2[1] + 0.0004), bevel=0)

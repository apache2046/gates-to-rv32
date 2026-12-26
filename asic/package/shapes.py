"""封装、裸片、键合线的尺寸，别的程序都从这里取。单位一律是 mm；原点在封装正中，从上往下看，x 向右，y 向上，z 从引线框架的底面算起。

每个数后面写着出处，方括号里的简称见 data/SOURCE.txt；写“取”的是没有查到公开的数、我们自己定的。
"""
from __future__ import annotations

import csv
import math
from dataclasses import dataclass
from pathlib import Path

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[1]
B = HERE / "build"
PADS = ROOT / "asic" / "chip" / "pads.csv"          # 自己那颗芯片的焊盘环（“整颗芯片”一章的产物）
PINS = ROOT / "computer" / "pins.csv"               # 小电脑的引脚表：第几脚是哪个网络

FRAME = 0.203                                       # 引线框架的厚度 [LAT-DRAW]
GLUE = 0.020                                        # 粘片胶膜的厚度，取
DIE_T = 0.254                                       # 裸片磨薄以后的厚度 [LAT-MAT]
TOP = FRAME + GLUE + DIE_T                          # 裸片表面的高度
WIRE = 0.0203                                       # 键合线的直径，0.8 mil [LAT-MAT]
LOOP = 0.15                                         # 线弧比裸片表面高出多少，取
BALL = 2.25                                         # 压扁以后球的直径是线径的几倍，取；标准允许 2 – 5 倍 [MIL2010]


@dataclass(frozen=True)
class Package:
    """四边出脚的扁平封装。脚按俯视图逆时针编号，第 1 脚在左边一排的最上面。"""
    name: str
    body: float                                     # 塑封体的边长
    leads: int                                      # 一共几只脚
    pitch: float                                    # 脚距
    pad: float                                      # 底部焊盘的边长
    lead_w: float = 0.225
    lead_l: float = 0.40
    height: float = 0.85

    @property
    def side(self) -> int:
        return self.leads // 4

    def lead(self, n: int) -> tuple[float, float, str]:
        """第 n 脚上打线的落点，和它在哪一边。落点在脚的里端往外 0.12 mm（取）。"""
        s, k = divmod(n - 1, self.side)
        a, r = ((self.side - 1) / 2 - k) * self.pitch, self.body / 2 - self.lead_l + 0.12
        x, y = ((-r, a), (-a, -r), (r, -a), (a, r))[s]
        return x, y, "WSEN"[s]


PACKAGES = {p.name: p for p in (
    Package("QFN-32", 5.0, 32, 0.50, 3.50, lead_w=0.23, height=0.55),          # [ST412] 表 101
    Package("QFN-48", 7.0, 48, 0.50, 5.35),                                    # [LAT-DRAW] 第 31 节，和 iCE40UP5K-SG48 脚对脚
    Package("QFN-72", 10.0, 72, 0.50, 6.20, lead_w=0.25),                      # [LAT-DRAW] 第 44 节
)}
QFN48 = PACKAGES["QFN-48"]
OUT = {"W": (-1, 0), "E": (1, 0), "S": (0, -1), "N": (0, 1)}                    # 每一边朝外的方向


def loop(x0: float, y0: float, x1: float, y1: float) -> list[tuple[float, float, float]]:
    """一根线的四个拐点：从球上竖直升起，平着走八分之一，再斜着落到框架上（JEDEC 的四点线弧，[ADI772]）。"""
    return [(x0, y0, TOP), (x0, y0, TOP + LOOP), (x0 + (x1 - x0) / 8, y0 + (y1 - y0) / 8, TOP + LOOP), (x1, y1, FRAME)]


def length(points) -> float:
    return sum(math.dist(a, b) for a, b in zip(points, points[1:]))


def rows(path: Path) -> list[dict[str, str]]:
    with open(path, encoding="utf-8", newline="") as f:
        return list(csv.DictReader(f))


def data(name: str) -> list[dict[str, str]]:
    return rows(HERE / "data" / name)

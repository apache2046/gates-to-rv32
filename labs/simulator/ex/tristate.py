"""练习 tristate：给 minisim 加上一种能有好几个驱动者的线，也就是 SystemVerilog 里的 wire。

每个驱动者各交一个值，取值有四种：0、1、X（不知道）、Z（松手，不驱动）。线上的值由大家合起来决定：
    全都松手           → Z
    只有一种 0 / 1     → 就是它（松手的不算）
    又有 0 又有 1      → X，两边打架
    有人交了 X         → X

要做的两件事（搜 TODO）。检查：make ex-tristate
"""
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from minisim import Signal, Unknown, X  # noqa: E402


class HighZ(Unknown):
    """z：没有人驱动。拿去算的时候和 x 一样，只是打印出来是 z。"""
    __repr__ = lambda self: "z"


Z = HighZ()


def resolve(values):
    """几个驱动者交来的值 → 线上的值。"""
    # TODO 1：现在只听第一个驱动者的，别人说什么都不管
    return values[0]


class Wire(Signal):
    def __init__(self, sim, name):
        super().__init__(sim, name, 1, Z)
        sim.signals[name] = self
        self.drivers = {}                       # 驱动者的名字 → 它现在交的值

    def drive(self, who, value):
        """驱动者 who 把自己那一份改成 value，线上的值随之重算。"""
        # TODO 2：记下 who 交的值，再用 resolve 算出线上的值，用 self.set 写进去
        self.set(value)

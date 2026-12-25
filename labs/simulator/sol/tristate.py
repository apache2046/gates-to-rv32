"""练习 tristate 的参考答案：能有好几个驱动者的线。"""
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
    talking = [v for v in values if v is not Z]            # 松手的不算
    if not talking:
        return Z
    first = talking[0]
    return first if all(v == first for v in talking) else X


class Wire(Signal):
    def __init__(self, sim, name):
        super().__init__(sim, name, 1, Z)
        sim.signals[name] = self
        self.drivers = {}                       # 驱动者的名字 → 它现在交的值

    def drive(self, who, value):
        """驱动者 who 把自己那一份改成 value，线上的值随之重算。"""
        self.drivers[who] = value
        self.set(resolve(list(self.drivers.values())))

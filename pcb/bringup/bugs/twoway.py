"""把二极管当成两个方向都通的。"""
from circuit import Diode

INTO = [("Diode", "flow")]
right = Diode.flow


def flow(self, v):
    i, g = right(self, abs(v))
    return (i, g) if v >= 0 else (-i, g)

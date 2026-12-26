"""计数器的时钟树：1 个缓冲器、再 2 个、再 8 只触发器。平面上的位置全部取自布完线的 DEF（make gds D=counter）；高度表示第几级，是画出来的，连线也画粗了。"""
# data: src/scenes/_clock.py
# data: asic/gds/build/counter/run/final/def/counter.def
import _clock
from kit import Scene

t = _clock.Tree("counter")
s = Scene(azim=-20, elev=24, size=(1300, 950))
Z = [34.0, 23.0, 12.0]
W = [0.8, 0.75, 0.55]
CELL, THICK, HIGH = 0.6, 2.0, 1.8


def buf(k, j=0, right=True):
    a, b, c, d = t.box(t.levels[k]["bufs"][j][0])
    return (c - 1 if right else a + 1), b, Z[k] + HIGH / 2


s.step("从引脚到第 1 级", "一根线从左边的引脚进来，由一个缓冲器接住")
_clock.floor(s, t, thick=THICK, cell=CELL)
_clock.stage(s, t, 1, Z, W, high=HIGH)
s.label("引脚 clk", (*t.pin(), Z[0]), side="L")
s.label("第 1 级", buf(1), side="R", sub="1 个缓冲器")
s.label("触发器", (12.5, 21.76, CELL), side="L", sub="8 只，蓝色", steps=(1, 3))
s.step("第 2 级", "再分给两个缓冲器，左右各管一片")
_clock.stage(s, t, 2, Z, W, high=HIGH)
two = max(range(2), key=lambda j: buf(2, j)[0])
s.label("第 2 级", buf(2, two), side="R", sub="2 个缓冲器", steps=(2, 3))
s.step("8 只触发器", "每个缓冲器带四只。到哪一只，都正好经过两个缓冲器")
_clock.leaves(s, t, Z, W, cell=CELL)
s.done()

"""处理器的时钟树，从引脚到 1,806 只触发器。每个单元、每一段连线在平面上的位置都取自布完线的 DEF（make gds D=rv32）；高度表示第几级，是画出来的，连线和引线也画粗了。"""
# data: src/scenes/_clock.py
# data: asic/gds/build/rv32/run/final/def/rv32_top.def
import _clock
from kit import Scene

t = _clock.Tree("rv32")
n = [len(x["bufs"]) for x in t.levels]                 # [0, 1, 16, 32, 182]
s = Scene(azim=-30, elev=31, size=(1000, 740))
Z = [232, 190, 138, 84, 18]
W = [4.6, 4.2, 3.4, 2.2, 1.2]
CELL, THICK = 3, 10
s.step("从引脚到第 1 级", "时钟从左后角的引脚进来，走到芯片中间，由一个缓冲器接住。蓝色的是等着它的触发器")
_clock.floor(s, t, thick=THICK, cell=CELL)
_clock.stage(s, t, 1, Z, W, high=9)
x, y = t.pin()
a, b, c, d = t.box(t.levels[1]["bufs"][0][0])
s.dim(f"{t.d.um(t.d.die[2]):.0f} µm", (0, 0, -THICK), (t.d.um(t.d.die[2]), 0, -THICK), off=16)
s.label("引脚 clk", (x, y, Z[0]), side="L")
s.label("第 1 个缓冲器", (c, (b + d) / 2, Z[1] + 4), side="R", steps=(1, 1))
s.label("寄存器堆", (70, 150, CELL * 1.6), side="L", sub="触发器最密", steps=(1, 3))
s.label("组合逻辑", (375, 85, CELL), side="R", sub="没有触发器", steps=(1, 3))
s.step(f"第 2 级：{n[2]} 个缓冲器", "一条线分成十六路，每一路管一片地方")
_clock.stage(s, t, 2, Z, W, high=8)
s.step(f"第 3 级：{n[3]} 个缓冲器", "每一路再分成两路")
_clock.stage(s, t, 3, Z, W, high=7)
s.step(f"第 4 级：{n[4]} 个缓冲器", "哪里触发器多，哪里就密")
_clock.stage(s, t, 4, Z, W, high=6)
s.step(f"{len(t.sinks):,} 只触发器", "每个缓冲器带十只左右。不管落在哪里，从引脚过来都正好经过四个缓冲器")
_clock.leaves(s, t, Z, W, cell=CELL)
s.done()

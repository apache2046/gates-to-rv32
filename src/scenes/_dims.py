"""试验：尺寸线和一个高高的东西（名字以下划线开头，不进书）。"""
from kit import Scene

s = Scene(azim=-35, elev=22, size=(1300, 1100))
with s.group("a", "柱子"):
    s.box("copper", (0, 0, 0), (2, 2, 5))
s.dim("2.0 mm", (0, 0, 0), (2, 0, 0), off=18)
s.dim("5.0 mm", (0, 2, 0), (0, 2, 5), off=-18)
s.label("铜柱", (1, 0, 3), side="R")
s.label("顶面", (0.4, 1, 5), side="L", sub="看得见的一面")
s.done()

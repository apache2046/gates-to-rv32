"""试验：分步骤的场景（名字以下划线开头，不进书）。"""
from kit import Scene

s = Scene(azim=-35, elev=30, size=(1500, 900))
s.step("一块硅片", "切好、磨平，表面像镜子一样")
with s.group("si", "硅片"):
    s.box("silicon", (0, 0, -1), (6, 4, 0))
s.label("硅片", (0, 1, -0.5), side="L", steps=(1, 9))
a = s.step("长一层氧化物", "放进高温的氧气里")
with s.group("ox", "氧化物", lift=1):
    s.box("oxide", (0, 0, 0), (6, 4, 0.35), alpha=0.6)
s.label("氧化硅", (6, 2, 0.2), side="R")
s.label("氧化硅", (3.0, 0.4, 0.35), sub="露出来了", side="R", steps=(5, 5))
b = s.step("涂光刻胶", "转起来甩匀")
with s.group("pr", "光刻胶", lift=2):
    s.box("resist", (0, 0, 0.35), (6, 4, 0.8), until=b)
c = s.step("曝光、显影", "照到的地方溶掉")
with s.group("pr", "光刻胶", lift=2):
    s.box("resist", (0, 0, 0.35), (2.2, 4, 0.8))
    s.box("resist", (3.8, 0, 0.35), (6, 4, 0.8))
s.label("光刻胶", (1, 0, 0.6), side="L", steps=(3, 4))
d = s.step("凑近看台阶", "光刻胶的边是陡的", near=((1.9, -0.05, -0.1), (2.7, 0.9, 0.9)))
with s.group("wire", "细线", lift=1):
    s.tube("gold", [(2.0, 0.3, 0.85), (2.2, 0.35, 1.1), (2.6, 0.4, 0.9), (2.9, 0.4, 0.37)], [0.05, 0.03, 0.03, 0.015])
s.label("台阶", (2.2, 0.3, 0.6), sub="高 0.45", side="L")
s.label("变细的线", (2.6, 0.4, 0.9), side="R")
s.dim("0.45", (2.2, 0, 0.35), (2.2, 0, 0.8), off=-12)
s.done()

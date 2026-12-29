"""自己画的存储单元 hand__rf4r2_1 里的第一个字，一层一层搭起来。平面图形取自 asic/hand/cell/out/hand.gds（那里的程序按棍棒图画的），高度取自工艺文档（见 _sky130.py），横竖同一个比例。绝缘层没有画。"""
# data: src/scenes/_sky130.py
# data: asic/hand/cell/out/hand.gds
import _sky130 as sky
from kit import Scene

s = Scene(azim=-32, elev=36, size=(1600, 1000))
F = (0.0, -0.24, 4.19, 2.96)                            # 四个字里的第一个
sh = sky.shapes(sky.load(sky.ROOT / "asic/hand/cell/out/hand.gds"), "hand__rf4r2_1", F)
L = 0.8
a = s.step("有源区", "下面一条做 N 管，上面一条做 P 管。P 的那一条中间空着一大段：写入只用 N 管")
sky.silicon(s, sh, F, base=0.75)
s.label("空出来的地方", (2.15, 2.0, 0.0), side="R", sub="后面给两根线交叉", steps=(1, 1))
s.label("N 管这一条", (1.0, 0.45, 0.0), side="L", steps=(1, 1))
b = s.step("八列栅极", "从左到右：读口 B 的选择、存储点 q 两列、写脉冲两列、存储点 m 两列、读口 A 的选择")
sky.gate(s, sh, F, lift=L)
s.label("读口 B 的选择", (0.48, 0.75, 0.184), side="L", sub="上下是反相的两根", steps=(2, 2))
s.label("写脉冲 W", (2.15, 0.88, 0.184), side="L", sub="两只写入管共用", steps=(2, 2))
s.label("存储点 q", (0.84, 1.3, 0.184), side="L", sub="一只反相器，一个读口", steps=(2, 2))
s.label("存储点 m", (3.04, 1.3, 0.184), side="R", sub="另一只反相器和读口", steps=(2, 2))
c = s.step("局部互连", "两根竖着的线把 N 管和 P 管的漏极接起来，就是 q 和 m；它们在空出来的地方各接到对面的栅极")
sky.metal(s, sh, "li1", F, lift=L)
s.label("m", (1.48, 1.2, 0.71), side="L", sub="左边反相器的输出", steps=(3, 3))
s.label("q", (2.82, 1.2, 0.71), side="R", sub="右边反相器的输出", steps=(3, 3))
s.label("m 接到右边的栅极", (2.38, 2.18, 0.71), side="R", steps=(3, 3))
d = s.step("第 1 层金属", "电源和地在上下两边。两根数据线、两根位线横着穿过整个单元；小方块是给工具接线的脚")
sky.metal(s, sh, "met1", F, lift=L)
s.label("电源", (3.6, 2.72, 1.41), side="R", steps=(4, 4))
s.label("两根位线", (1.3, 1.88, 1.41), side="L", sub="每个读口一根", steps=(4, 4))
s.label("写脉冲的脚", (2.0, 1.28, 1.41), side="L", steps=(4, 4))
s.label("数据线 D", (3.9, 1.2, 1.41), side="R", steps=(4, 4))
s.label("数据线 DN", (4.05, 0.5, 1.41), side="R", steps=(4, 4))
s.label("地", (3.3, -0.05, 1.41), side="R", steps=(4, 4))
s.done()

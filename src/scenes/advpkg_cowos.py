"""计算裸片和存储器并排坐在硅中介层上（CoWoS-S 那一类），从中间切开的右半边。单位 mm，横竖同一个比例。尺寸的出处：
计算裸片 26 × 33 × 0.775：光罩的大小（CATCH）和 300 mm 晶圆的标准厚度。存储器 11 × 12.8 × 0.775：SK hynix 在 Hot Chips 2026（媒体转述）。
每层存储裸片 0.030、缝 0.013、逻辑裸片 0.100：asic/advpkg/data/inputs.csv。微凸点间距 0.040、焊球间距 0.130：asic/advpkg/data/ways.csv。
硅通孔粗 0.010：Semiconductor Engineering 给中介层的 5 – 20 µm 之内。中介层厚 0.1、有机基板厚 1.5、两颗之间空 0.3、底下焊球 0.6 是假设。
画法：真的微凸点、硅通孔、倒装焊球只画了切口上看得清的那一小段，别处用一整片胶代替；中介层上连着两颗的线，粗细和间距都画大了 8 倍。盖子和侧面的电容没有画。
# data: asic/advpkg/data/inputs.csv
# data: asic/advpkg/data/ways.csv
"""
from kit import Scene

s = Scene(azim=-31, elev=25, size=(1500, 860), margin=0.04)
SUB, C4, INT, MU, CHIP = 1.5, 0.07, 0.1, 0.02, 0.775
Z1 = SUB + C4                                            # 中介层的底面
Z2 = Z1 + INT                                            # 中介层的顶面
Z3 = Z2 + MU                                             # 裸片的底面
EDGE, HBM0 = 13.0, 13.3                                  # 计算裸片的右边，存储器的左边
HW, HD = 11.0, 9.6                                       # 存储器的宽；切口后面还剩多深
A, B = 12.0, 14.6                                        # 细节只画在这一段

with s.group("sub", "有机基板"):
    s.box("laminate", (0, 0, 0.15), (31, 24, SUB - 0.15), bevel=0)
    s.boxes("prepreg", [(0, 0, 0, 31, 24, 0.15), (0, 0, SUB - 0.15, 31, 24, SUB)], bevel=0, tint="#a9c08f")
    for k in range(4):                                   # 基板上面几层铜，切口上露出断面
        z = SUB - 0.028 - 0.036 * k
        s.boxes("copper", [(x, -0.0012, z, min(x + w, 31), 0.05, z + 0.012) for x, w in [(0.0 + 0.9 * i + 0.13 * k, 0.62 - 0.1 * k) for i in range(34)]], bevel=0)
with s.group("bga", "接电路板的焊球"):
    s.balls("solder", [(0.5 + i, 0.32, -0.2) for i in range(31)] + [(30.5, 1.32 + j, -0.2) for j in range(23)], 0.3, squash=0.85, detail=2)
with s.group("c4", "倒装焊球", lift=(0, 0, 2.2)):
    s.box("underfill", (0, 0.1, SUB), (26.2, 17.6, Z1), bevel=0, alpha=1.0, tint="#59636f")
    xs = [A + 0.065 + 0.13 * i for i in range(int((B - A) / 0.13))]
    s.balls("solder", [(x, 0.05, SUB + C4 / 2) for x in xs], 0.042, squash=0.85, detail=3)
with s.group("inter", "硅中介层", lift=(0, 0, 4.4)):
    s.box("silicon", (0, 0, Z1), (26.2, 17.6, Z2 - 0.006), bevel=0, tint="#8fa3bf")
    s.box("sti", (0, 0, Z2 - 0.006), (26.2, 17.6, Z2), bevel=0, tint="#d5e3ef")
    s.boxes("copper", [(x - 0.005, -0.0012, Z1, x + 0.005, 0.01, Z2 - 0.006) for x in xs], bevel=0)
    s.boxes("copper", [(EDGE - 0.10, 0.004 + 0.0064 * j, Z2 - 0.0005, HBM0 + 0.10, 0.0072 + 0.0064 * j, Z2 + 0.0015) for j in range(60)], bevel=0)
with s.group("micro", "微凸点", lift=(0, 0, 6.6)):
    s.boxes("underfill", [(0, 0.05, Z2, EDGE, 12.5, Z3), (HBM0, 0.05, Z2, HBM0 + HW, HD, Z3)], bevel=0, alpha=1.0, tint="#59636f")
    left = [EDGE - 0.02 - 0.04 * i for i in range(int((EDGE - A) / 0.04))]
    right = [HBM0 + 0.02 + 0.04 * i for i in range(int((B - HBM0) / 0.04))]
    for x in left + right:
        s.cyl("solder", (x, 0.02), 0.0125, Z2, Z3, segments=14, bevel=0)
with s.group("soc", "计算裸片", lift=(0, 0, 8.8)):
    s.box("die", (0, 0, Z3 + 0.012), (EDGE, 12.5, Z3 + CHIP), bevel=0, tint="#44566e")
    s.box("met2", (0, 0, Z3), (EDGE, 12.5, Z3 + 0.012), bevel=0, tint="#b9794f")
with s.group("hbm", "存储器（HBM）", lift=(0, 0, 8.8)):
    s.box("die", (HBM0, 0, Z3), (HBM0 + HW, HD, Z3 + 0.1), bevel=0, tint="#6a5f8f")
    z, dies, glue = Z3 + 0.1, [], []
    for k in range(12):
        glue.append((HBM0, 0, z, HBM0 + HW, HD, z + 0.013))
        z += 0.013
        top = z + 0.03 if k < 11 else Z3 + CHIP
        dies.append((HBM0, 0, z, HBM0 + HW, HD, top))
        z = top
    s.boxes("die", dies, bevel=0, tint="#6f8299")
    s.boxes("underfill", glue, bevel=0, alpha=1.0, tint="#c3ccd6")

s.step("全貌：几片薄饼叠在一起", "从中间切开，只画右半边。厚薄照真实比例，中介层薄得几乎看不见")
s.label("计算裸片", (6, 6, Z3 + CHIP), side="T", sub="26 × 33 mm，最大的一块", steps=(1, 1))
s.label("存储器（HBM）", (HBM0 + 5.5, 5, Z3 + CHIP), side="T", sub="11 × 12.8 mm，12 层", steps=(1, 1))
s.label("硅中介层", (25.6, 12, Z2), side="R", sub="0.1 mm 厚", steps=(1, 1))
s.label("有机基板", (21, 0, 0.8), side="B", sub="1.5 mm 厚", steps=(1, 1))
s.label("焊球", (3.5, 0.05, -0.25), side="B", sub="接电路板，间距 1 mm", steps=(1, 1))
s.step("凑近两颗之间，放大 17 倍", "电从下面上来：基板、焊球、硅通孔、微凸点、裸片。右边是一层层的存储器", near=((12.55, 0, SUB - 0.08), (13.75, 0.05, Z3 + 0.42)))
s.label("计算裸片", (12.75, 0, Z3 + 0.3), side="L", steps=(2, 2))
s.label("微凸点", (EDGE - 0.02 - 0.04 * 5, 0.008, Z2 + 0.01), side="L", sub="间距 40 µm", steps=(2, 2))
s.label("倒装焊球", (xs[5], 0.01, SUB + 0.035), side="L", sub="间距 130 µm", steps=(2, 2))
s.label("存储裸片", (13.62, 0, Z3 + 0.1 + 0.043 * 5 + 0.028), side="R", sub="每层 30 µm", steps=(2, 2))
s.label("逻辑裸片", (13.62, 0, Z3 + 0.05), side="R", sub="HBM 最底下的一颗", steps=(2, 2))
s.label("硅通孔", (xs[12], -0.001, Z1 + 0.045), side="R", sub="穿过 0.1 mm 的硅", steps=(2, 2))
s.label("基板里的铜", (13.68, -0.001, SUB - 0.022), side="R", steps=(2, 2))
s.step("再凑近，放大 53 倍", "两颗之间只隔 0.3 mm，线从这边底下钻出来，钻进那边底下。真的线比这里画的细八倍，也密八倍", near=((EDGE - 0.06, 0, Z2 - 0.05), (HBM0 + 0.06, 0.2, Z3 + 0.06)))
s.label("中介层上的线", (13.13, 0.1, Z2 + 0.001), side="L", sub="每根走一位数据", steps=(3, 3))
s.label("微凸点", (HBM0 + 0.02, 0.008, Z2 + 0.012), side="R", steps=(3, 3))
s.label("硅", (13.2, 0, Z2 - 0.03), side="R", sub="中介层自己不带晶体管", steps=(3, 3))
s.done()

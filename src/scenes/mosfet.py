"""一只 N 型晶体管，栅极接 0 和接 1 两种状态。结构示意，不按比例：真的栅氧只有几纳米厚，沟道更薄，这里画厚了几十倍才看得见。
前面一截栅极和栅氧切掉了，露出下面的硅面，沟道出现的时候从上面就能看见。隔离沟、侧墙没有画（讲工艺的章里有）。"""
from kit import Scene

s = Scene(azim=-32, elev=36, size=(1500, 1000))
W, CUT = 2.7, 0.95                                     # 管子的宽度方向（y）；栅极从 CUT 开始，前面一截切掉
X, G = 2.75, 0.62                                      # 硅片半边有多长，栅极半边有多长
OX, TOP, M = 0.07, 0.80, 1.32                          # 栅氧顶、栅极顶、金属线底
a = s.step("栅极接 0：断开", "源极和漏极之间隔着 P 型硅，电流过不去")
with s.group("sub", "P 型硅"):
    s.box("psub", (-X, 0, -1.25), (X, W, -0.5), bevel=0)
    s.box("psub", (-G, 0, -0.5), (G, W, -0.075), bevel=0)
    s.box("psub", (-G, 0, -0.075), (G, W, 0), bevel=0, until=a)
with s.group("sd", "源极和漏极"):
    s.box("ndiff", (-X, 0, -0.5), (-G, W, 0), bevel=0)
    s.box("ndiff", (G, 0, -0.5), (X, W, 0), bevel=0)
with s.group("ox", "栅氧", lift=0.5):
    s.box("gateox", (-G, CUT, 0.0), (G, W, OX), bevel=0)
with s.group("gate", "栅极", lift=1.1):
    s.box("poly", (-G, CUT, OX), (G, W, TOP), bevel=0.03)
with s.group("wire", "接触孔和引线", lift=1.9):
    for x, x0, x1 in ((-1.75, -X, -1.35), (1.75, 1.35, X)):
        s.cyl("licon", (x, 1.75), 0.2, 0.0, M)
        s.box("met1", (x0, 1.38, M), (x1, 2.12, M + 0.34), bevel=0.03)
    s.cyl("licon", (0, 2.1), 0.2, TOP, M)
    s.box("met1", (-0.37, 1.75, M), (0.37, W, M + 0.34), bevel=0.03)
s.label("引线", (-X, 1.75, M + 0.17), side="L", sub="源、漏、栅各一根")
s.label("栅氧", (-0.45, CUT, 0.035), side="L", sub="绝缘层，几纳米厚")
s.label("源极", (-1.6, 0, -0.25), side="L", sub="N 型硅")
s.label("栅极", (0.35, 1.3, TOP), side="R", sub="接 0", steps=(1, 1))
s.label("漏极", (2.2, 0.4, 0), side="R", sub="N 型硅")
s.label("还是 P 型硅", (0.1, 0.45, 0.0), side="R", sub="没有通路", steps=(1, 1))
s.label("衬底", (1.7, 0, -0.95), side="R", sub="P 型硅")
b = s.step("栅极接 1：导通", "栅极隔着绝缘层吸来电子，硅面上多出薄薄一层沟道，把两边接通")
with s.group("ch", "沟道"):
    s.box("channel", (-G, 0, -0.075), (G, W, 0.0), bevel=0)
s.label("栅极", (0.35, 1.3, TOP), side="R", sub="接 1", steps=(2, 2))
s.label("沟道", (0.1, 0.45, 0.0), side="R", sub="一层电子，电流走这里", steps=(2, 2))
s.done()

"""同一块 0.4 × 0.4 mm 的裸片，四种接法，一个比例。单位 µm，横竖同一个比例。尺寸的出处：
键合线：焊盘间距 80、边长 70、离边 105，抄自 asic/chip/pads.csv；铜线直径 20.3（Lattice iCE40UP5K-SG48 的物料声明），焊球直径 46、高 12，弧高 150，都是假设，和“封装（上）”一章的模型相同。
倒装焊球：间距 130、开孔 60、直径 80，IHP SG13G2 版图规则 6.9.1 节。
微凸点：间距 40（asic/advpkg/data/ways.csv），直径 25、铜 10 高、焊料 10 高是假设。
混合键合：间距 9（同上），铜块边长 4.5 是假设，按间距的一半画。
硅片只画了上面 60 µm；头发丝按 70 µm 粗画，用来比大小。
# data: asic/advpkg/data/ways.csv
# data: asic/advpkg/data/rules.csv
"""
from kit import Scene

s = Scene(azim=-13, elev=40, size=(1500, 640), margin=0.045, ortho=True)
T, GAP, DEEP = 400.0, 70.0, 60.0                       # 一块的边长，块和块之间的空，画出来的硅有多厚
X = [k * (T + GAP) for k in range(4)]


def tile(k, gid, title):
    """一块裸片：硅，上面一层布线和保护层。"""
    with s.group(gid, title):
        s.box("silicon", (X[k], 0, -DEEP), (X[k] + T, T, -14), bevel=0)
        s.box("die", (X[k], 0, -14), (X[k] + T, T, 0), bevel=0)


s.step("四种接法，一个比例", "每一块都是 0.4 mm 见方的裸片，正面朝上。从左到右，连接越来越密")
# 一、键合线：只有靠边一排
tile(0, "wire", "键合线")
with s.group("wire", "键合线"):
    for k in range(5):
        cx, cy = X[0] + 40 + 80 * k, 105.0
        s.box("aluminium", (cx - 35, cy - 35, 0), (cx + 35, cy + 35, 1.5), bevel=0)
        s.cyl("copper", (cx, cy), 23, 1.5, 13.5, segments=28, bevel=3)
        s.tube("copper", [(cx, cy, 10), (cx, cy, 90), (cx, cy - 6, 150), (cx, cy - 60, 165), (cx, cy - 150, 130), (cx, cy - 215, 60), (cx, cy - 250, -40)], 10.15, sides=3)
# 二、焊球
tile(1, "ball", "倒装焊球")
with s.group("ball", "倒装焊球"):
    at = [(X[1] + T / 2 + (i - 1) * 130, T / 2 + (j - 1) * 130) for i in range(3) for j in range(3)]
    for x, y in at:
        s.cyl("copper", (x, y), 40, 0, 5, segments=32, bevel=0)
    s.balls("solder", [(x, y, 36) for x, y in at], 41, squash=0.86, detail=3)
# 三、微凸点
tile(2, "micro", "微凸点")
with s.group("micro", "微凸点"):
    for i in range(10):
        for j in range(10):
            x, y = X[2] + 20 + 40 * i, 20 + 40 * j
            s.cyl("copper", (x, y), 12.5, 0, 10, segments=16, bevel=0)
            s.cyl("solder", (x, y), 12.5, 10, 20, r2=7.5, segments=16, bevel=0)
# 四、混合键合：铜和表面一样平
tile(3, "hybrid", "混合键合")
with s.group("hybrid", "混合键合"):
    n = int(T // 9)
    m = (T - (n - 1) * 9) / 2
    s.boxes("copper", [(X[3] + m + 9 * i - 2.25, m + 9 * j - 2.25, -2, X[3] + m + 9 * i + 2.25, m + 9 * j + 2.25, 0.02) for i in range(n) for j in range(n)], bevel=0)
with s.group("hair", "头发丝"):
    s.tube("dark", [(X[1] - 20, -62, -24), (X[2] - 60, -56, -24), (X[3] - 80, -64, -24), (X[3] + T + 40, -58, -24)], 35, tint="#4d3b2f", sides=8)

s.label("键合线", (X[0] + 200, 45, 163), side="T", sub="只有靠边一排：5 根", steps=(1, 1))
s.label("倒装焊球", (X[1] + 200, T / 2 + 130, 72), side="T", sub="间距 130 µm：9 个", steps=(1, 1))
s.label("微凸点", (X[2] + 220, T - 20, 20), side="T", sub="间距 40 µm：100 个", steps=(1, 1))
s.label("混合键合", (X[3] + 200, T - 20, 0.5), side="T", sub=f"间距 9 µm：{n * n} 个", steps=(1, 1))
s.label("头发丝", (X[2] + 40, -90, -24), side="B", sub="约 70 µm 粗", steps=(1, 1))
s.dim("0.4 mm", (X[3], 0, -DEEP - 40), (X[3] + T, 0, -DEEP - 40), off=12)

s.step("键合线：线要绕出去", "线从焊盘升起来，再落到旁边的引线框架上。中间的大片面积都用不上", near=((X[0], 40, 0), (X[0] + T, 150, 165)))
s.label("焊盘", (X[0] + 360 + 30, 105 - 30, 1.5), side="R", sub="70 µm 见方，铝", steps=(2, 2))
s.label("空着的面积", (X[0] + 215, 240, 0), side="T", sub="一根线也接不了", steps=(2, 2))
s.label("铜球", (X[0] + 40 - 18, 105, 9), side="L", sub="线头烧成的", steps=(2, 2))
s.step("焊球：整个面都能排", "把裸片翻过来扣在基板上，加热，焊球全部同时化开、同时焊好", near=((X[1], 0, -10), (X[1] + T, T, 72)))
s.label("焊球", (X[1] + 330 + 20, 200 - 20, 52), side="R", sub="直径 80 µm", steps=(3, 3))
s.step("微凸点：短铜柱戴顶锡帽", "铜柱不化，只有锡帽化，相邻两个不会流到一起，间距才缩得到 40 µm", near=((X[2] + 200, 0, 0), (X[2] + 400, 160, 22)))
s.label("锡帽", (X[2] + 20 + 40 * 8, 20 + 40 * 2, 19), side="L", steps=(4, 4))
s.label("铜柱", (X[2] + 20 + 40 * 9 + 9, 20 - 9, 5), side="R", sub="直径 25 µm", steps=(4, 4))
s.step("混合键合：只有铜和氧化物", "没有焊料。铜和表面一样平，两颗裸片直接贴在一起。整个画面只有头发丝那么宽", near=((X[3] + T - 62, 0, 0), (X[3] + T, 30, 1)))
s.label("铜", (X[3] + m + 9 * (n - 4), m + 9 * 1, 0.5), side="L", sub="4.5 µm 见方", steps=(5, 5))
s.label("氧化物", (X[3] + m + 9 * (n - 2) + 4.5, m + 9 * 1 + 4.5, 0), side="R", sub="贴上时先粘住的是它", steps=(5, 5))
s.done()

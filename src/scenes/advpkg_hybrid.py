"""混合键合的三个时刻：磨平、室温贴上、加热。从一排铜块的正中间切开看。单位 µm。
间距 9（2022 年起的产品，asic/advpkg/data/ways.csv），铜块宽 4.5、厚 1.3 是假设。铜面比氧化物低几个纳米（Tom's Hardware 2026 年的混合键合综述），按真实比例看不见，这里画成 0.3 µm，放大了约一百倍。
硅和布线层只画了靠近键合面的一小段，布线是示意。
# data: asic/advpkg/data/ways.csv
"""
from kit import Scene

s = Scene(azim=-27, elev=21, size=(1400, 900), margin=0.05)
P, C, NX, NY = 9.0, 4.5, 5, 3                           # 间距、铜块宽、一排几个、几排
W, D, LOW = P * NX, P * (NY - 0.5), 0.3                 # LOW：铜面低多少（放大了约一百倍）
TH, WIRE, SI = 1.4, 3.6, 7.0                            # 键合用的氧化层、布线层、硅画多厚


def half(face, up, until=None, low=LOW):
    """一颗裸片靠近键合面的一层皮。face：键合面的高度；up = 1 表示它在上面（硅在上），−1 表示在下面。"""
    z = lambda d: face + up * d                         # noqa: E731    d：离键合面多深
    gid, title = ("top", "上面的裸片") if up > 0 else ("low", "下面的裸片")
    with s.group(gid, title, lift=(0, 0, 9 if up > 0 else 0)):
        s.box("silicon", (0, 0, z(TH + WIRE)), (W, D, z(TH + WIRE + SI)), bevel=0, until=until)
        s.box("sti", (0, 0, z(TH)), (W, D, z(TH + WIRE)), bevel=0, until=until, tint="#c4d3e2")
        ox, cu, wi = [], [], []
        for i in range(NX):
            for j in range(NY):
                x, y = P * (i + 0.5), P * j                                  # 第 0 排正好在切面上，只剩半个
                a, b, c, d = x - C / 2, x + C / 2, max(0.0, y - C / 2), y + C / 2
                ox += [(x - P / 2, max(0, y - P / 2), z(0), a, min(D, y + P / 2), z(TH)), (b, max(0, y - P / 2), z(0), x + P / 2, min(D, y + P / 2), z(TH))]
                ox += [(a, d, z(0), b, min(D, y + P / 2), z(TH))] + ([(a, y - P / 2, z(0), b, c, z(TH))] if j else [])
                cu.append((a, c, z(low), b, d, z(TH)))
                if j == 0:
                    wi += [(x - 0.8, -0.02, z(TH), x + 0.8, 0.8, z(TH + 1.4)), (x - (3.4 if i % 2 else 2.2), -0.02, z(TH + 1.4), x + (2.2 if i % 2 else 3.4), 0.8, z(TH + 2.1)), (x + (1.4 if i % 2 else -1.4) - 0.4, -0.02, z(TH + 2.1), x + (1.4 if i % 2 else -1.4) + 0.4, 0.8, z(TH + WIRE))]
        s.boxes("sti", ox, bevel=0, until=until, tint="#eaf1f8")
        s.boxes("copper", cu, bevel=0, until=until)
        s.boxes("copper", wi, bevel=0, until=until, tint="#a85f38")


s.step("磨到一样平", "氧化物磨到粗糙度只有零点几纳米，铜面比它低几个纳米。图里把铜面低的这一点放大了约一百倍")
half(0, -1, until=3)
half(11, 1, until=1)
s.label("铜块", (P * 1.5, 0, -0.8), side="L", sub="间距 9 µm，宽 4.5", steps=(1, 1))
s.label("自己的布线", (P * 4.5, 0, -2.0), side="R", sub="从铜块接到里面", steps=(1, 1))
s.label("氧化物", (P * 4, D * 0.55, 0), side="R", sub="磨平以后用来粘合", steps=(1, 1))
s.label("硅", (W, D / 2, 11 + TH + WIRE + 3), side="R", steps=(1, 1))
s.label("上面那颗，正面朝下", (0, D / 2, 11 + TH + 1.5), side="L", steps=(1, 1))
s.step("室温下贴上", "对准，轻轻一碰，氧化物和氧化物就粘住了。不用胶，也还没有加热")
half(0, 1, until=3)
s.label("键合面", (0, D * 0.6, 0), side="L", sub="两层氧化物贴在一起", steps=(2, 2))
s.label("铜和铜之间还有缝", (P * 2.5, 0, 0), side="R", steps=(2, 2))
s.step("凑近看：铜还没有碰到", "两边各低一点点，中间留着一条缝。这时候电还不通", near=((P * 2, 0, -2.6), (P * 3, 0.5, 2.6)))
s.label("缝", (P * 2.5 + 1, 0, 0), side="R", sub="实际只有几个纳米", steps=(3, 3))
s.label("氧化物已经粘住", (P * 2 + 1.0, 0, 0), side="L", steps=(3, 3))
s.step("加热到 200 – 300 °C", "铜受热比氧化物胀得多，把缝填满，两块铜长成一块。冷下来也不分开", near=((P * 2, 0, -2.6), (P * 3, 0.5, 2.6)))
half(0, -1, low=0.0)
half(0, 1, low=0.0)
s.label("长成一块的铜", (P * 2.5 + 1, 0, 0.3), side="R", sub="电和热都从这里过", steps=(4, 4))
s.label("氧化物", (P * 2 + 1.0, 0, 0.8), side="L", steps=(4, 4))
s.done()

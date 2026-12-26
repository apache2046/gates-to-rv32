"""同一颗裸片装进五种封装，同一个比例。单位 mm，没有夸大。
外形和 θJA：ST DS12469 第 9 版（STM32L412xx，2022 年 12 月）表 94 – 103：LQFP48、UFQFPN48、UFQFPN32、UFBGA64、WLCSP36。
WLCSP 就是裸片本身，所以裸片的大小是 2.58 × 3.07 mm。里面的样子没有公布，按同类封装的常见做法画：裸片厚 0.20 – 0.25，线弧、脚的里端、
LQFP 里 5 mm 的托盘（ADI AN-772 里的同一种外形）；键合线的根数和脚数一样，位置是示意。"""
import math

from kit import Scene

s = Scene(azim=-30, elev=36, size=(1400, 1000), margin=0.04, exposure=0.35)
DX, DY = 2.58, 3.07
AT = {"LQFP48": (-4.6, 5.0), "UFQFPN48": (5.2, 5.6), "UFQFPN32": (-6.0, -4.2), "UFBGA64": (0.9, -4.2), "WLCSP36": (6.6, -4.2)}
SUB = {"LQFP48": ("脚伸到外面，81 mm²", "68 K/W", "没有散热焊盘"), "UFQFPN48": ("49 mm²", "30 K/W", "散热焊盘 5.6 mm 见方"), "UFQFPN32": ("25 mm²", "37 K/W", "散热焊盘 3.5 mm 见方"),
       "UFBGA64": ("25 mm²", "63 K/W", "64 个球，间距 0.5 mm"), "WLCSP36": ("7.9 mm²", "85 K/W", "36 个球，直接长在裸片上")}
TALL = {"LQFP48": 1.6, "UFQFPN48": 0.55, "UFQFPN32": 0.55, "UFBGA64": 0.53, "WLCSP36": 0.585}


class Place:
    """把一颗封装放到它的位置上；flip：翻过来，底面朝上。"""
    def __init__(self, name, flip):
        (self.x, self.y), self.h, self.flip = AT[name], TALL[name], flip

    def pt(self, p):
        x, y, z = p
        return (self.x + x, self.y - y, self.h - z) if self.flip else (self.x + x, self.y + y, z)

    def boxes(self, bs):
        return [(*self.pt(b[:3]), *self.pt(b[3:])) for b in bs]

    def poly(self, q):
        return [self.pt((x, y, 0))[:2] for x, y in q]

    def z(self, a, b):
        return (self.h - b, self.h - a) if self.flip else (a, b)


def ring(n, pitch, r0, r1, w):
    """四边各 n 个长条，从离中心 r0 伸到 r1。返回 (x0, y0, x1, y1)。"""
    out = []
    for k in range(n):
        a = (k - (n - 1) / 2) * pitch
        out += [(-r1, a - w / 2, -r0, a + w / 2), (r0, a - w / 2, r1, a + w / 2), (a - w / 2, -r1, a + w / 2, -r0), (a - w / 2, r0, a + w / 2, r1)]
    return out


def wires(place, n, land, z0, z1, span=0.86):
    """每边 n 根线，从裸片的边到离中心 land 的地方。示意。"""
    vs, fs = [], []
    for side in range(4):
        half, wide = (DX / 2, DY) if side % 2 == 0 else (DY / 2, DX)
        for k in range(n):
            u = (k - (n - 1) / 2) / n
            a, b = u * wide * span, u * 2 * land * span
            path = [(half - 0.10, a, z0), (half - 0.10, a, z0 + 0.10), (half, a + (b - a) * .1, z0 + 0.13), (land, b, z1)]
            path = [((-x, y, z), (y, -x, z), (x, y, z), (y, x, z))[side] for x, y, z in path]
            m = len(vs)
            for p in path:
                for t in range(4):
                    c, e = 0.0125 * math.cos(math.pi / 2 * t + .78), 0.0125 * math.sin(math.pi / 2 * t + .78)
                    vs.append(place.pt((p[0] + (0 if side % 2 == 0 else c), p[1] + (c if side % 2 == 0 else 0), p[2] + e)))
            fs += [(m + 4 * q + t, m + 4 * q + (t + 1) % 4, m + 4 * q + 4 + (t + 1) % 4, m + 4 * q + 4 + t) for q in range(len(path) - 1) for t in range(4)]
    return vs, fs


def gull(place, n=12, pitch=0.5, w=0.22):
    """LQFP 伸到外面的脚：从塑封体中间出来，拐两个弯，平着落到板上。"""
    vs, fs, t = [], [], 0.127
    mid = [(3.45, .80), (3.70, .80), (3.95, .70), (4.00, .16), (4.12, .07), (4.50, .07)]
    norm = [(0, 1), (0, 1), (.7, .7), (.8, .6), (.35, .94), (0, 1)]
    for side in range(4):
        for k in range(n):
            a, m = (k - (n - 1) / 2) * pitch, len(vs)
            for (r, z), (nr, nz) in zip(mid, norm):
                for e, o in ((-w / 2, -1), (w / 2, -1), (w / 2, 1), (-w / 2, 1)):
                    x, y = r + o * nr * t / 2, a + e
                    vs.append(place.pt((*((-x, y), (y, -x), (x, y), (y, x))[side], z + o * nz * t / 2)))
            q = len(mid)
            fs += [(m + 4 * i + j, m + 4 * i + (j + 1) % 4, m + 4 * i + 4 + (j + 1) % 4, m + 4 * i + 4 + j) for i in range(q - 1) for j in range(4)]
            fs += [(m, m + 1, m + 2, m + 3), (m + 4 * q - 4, m + 4 * q - 1, m + 4 * q - 2, m + 4 * q - 3)]
    return vs, fs


def mold(place, half, z0, z1, until, cut):
    """塑封体。cut：朝着我们的一半揭开。"""
    a, b = place.pt((-half, -half, z0)), place.pt((half, half, z1))
    if not cut:
        s.box("mold", a, b, bevel=0.02, until=until)
        return
    with s.cutaway((place.x - 9, place.y - 9, z0 - 1), (place.x + 9, place.y + 0.55, z1 + 1)):
        s.box("mold", a, b, bevel=0, until=until)


def die(place, z, t, until):
    s.box("die", place.pt((-DX / 2, -DY / 2, z)), place.pt((DX / 2, DY / 2, z + t)), bevel=0.004, until=until)


def frame(flip, until):
    """脚、底部焊盘、小电路板、球：合着、揭开的两步共用一份，翻过来的另造一份。"""
    p = Place("LQFP48", flip)
    with s.group("LQFP48", "LQFP48"):
        s.mesh("tin", *gull(p), until=until)
    for name, half, n, pad, w in QFN:
        p = Place(name, flip)
        c = .5 if n == 12 else .3
        with s.group(name, name):
            q = p.poly([(-pad, -pad), (pad, -pad), (pad, pad), (-pad + c, pad), (-pad, pad - c)])
            s.prism("tin" if flip else "copper", q, *p.z(0, .152), bevel=0, until=until)
            s.boxes("tin" if flip else "copper", p.boxes([(x0, y0, 0, x1, y1, .152) for x0, y0, x1, y1 in ring(n, 0.5, half - .4, half, w)]), bevel=0, until=until)
            s.box("mold", p.pt((-half, -half, .02)), p.pt((half, half, .150)), bevel=0, until=until)
    p = Place("UFBGA64", flip)
    with s.group("UFBGA64", "UFBGA64"):
        s.box("mask", p.pt((-2.5, -2.5, .08)), p.pt((2.5, 2.5, .21)), bevel=0, until=until)
        s.balls("solder", [p.pt((.5 * (i - 3.5), .5 * (j - 3.5), .055)) for i in range(8) for j in range(8) if flip or j == 0 or i == 0], .14, squash=.42, detail=2 if flip else 1, until=until)
    p = Place("WLCSP36", flip)
    with s.group("WLCSP36", "WLCSP36"):
        s.box("die", p.pt((-DX / 2, -DY / 2, .18)), p.pt((DX / 2, DY / 2, .56)), bevel=0.004, until=until)
        s.box("mold", p.pt((-DX / 2, -DY / 2, .56)), p.pt((DX / 2, DY / 2, .585)), bevel=0, until=until)
        s.balls("solder", [p.pt((.4 * (i - 2.5), .4 * (j - 2.5), .10)) for i in range(6) for j in range(6) if flip or j == 0 or i == 0], .125, squash=.85, detail=2 if flip else 1, until=until)


QFN = (("UFQFPN48", 3.5, 12, 2.8, .25), ("UFQFPN32", 2.5, 8, 1.75, .23))


def build(cut, flip, until):
    p = Place("LQFP48", flip)
    with s.group("LQFP48", "LQFP48"):
        mold(p, 3.5, .10, 1.55, until, cut)
        if cut:
            s.boxes("copper", p.boxes([(x0, y0, .74, x1, y1, .87) for x0, y0, x1, y1 in ring(12, 0.5, 2.85, 3.5, 0.22)]), bevel=0, until=until)
            s.box("copper", (p.x - 2.5, p.y - 2.5, .56), (p.x + 2.5, p.y + 2.5, .69), bevel=0, until=until)
            die(p, .71, .25, until)
            s.mesh("copper", *wires(p, 12, 3.0, .96, .87), until=until, tint="#d98a55")
        elif not flip:
            s.cyl("mold", (p.x - 2.8, p.y + 2.8), .3, 1.549, 1.551, bevel=0, tint="#3d434b", until=until)
    for name, half, n, _, _ in QFN:
        p = Place(name, flip)
        with s.group(name, name):
            mold(p, half, .152, .55, until, cut)
            if cut:
                die(p, .172, .20, until)
                s.mesh("copper", *wires(p, n, half - .28, .372, .152), until=until, tint="#d98a55")
            elif not flip:
                s.cyl("mold", (p.x - half + .5, p.y + half - .5), .18, .549, .551, bevel=0, tint="#3d434b", until=until)
    p = Place("UFBGA64", flip)
    with s.group("UFBGA64", "UFBGA64"):
        mold(p, 2.5, .21, .53, until, cut)
        if cut:
            s.boxes("enig", p.boxes([(x0, y0, .21, x1, y1, .222) for x0, y0, x1, y1 in ring(16, 0.24, 1.98, 2.22, .11)]), bevel=0, until=until)
            die(p, .225, .15, until)
            s.mesh("copper", *wires(p, 16, 2.08, .375, .222), until=until, tint="#d98a55")
        elif not flip:
            s.cyl("mold", (p.x - 2.1, p.y + 2.1), .15, .529, .531, bevel=0, tint="#3d434b", until=until)


def names(col, step, z=None):
    """五个名字，第二行是 SUB 里的第 col 项。"""
    for name, (x, y) in AT.items():
        side = {"LQFP48": "L", "UFQFPN48": "R", "UFQFPN32": "L", "UFBGA64": "B", "WLCSP36": "R"}[name]
        dx, dy = {"L": (-1.2, 0.2), "R": (1.0, -0.2), "B": (0.4, -1.2)}[side]
        s.label(name, (x + dx, y + dy, TALL[name] if z is None else z), side=side, sub=SUB[name][col], steps=(step, step))


k = s.step("五种封装，同一个比例", "里面是同一颗单片机。面积从 81 到 7.9 平方毫米，差十倍")
frame(False, k + 1)
build(False, False, k)
names(0, k)
k = s.step("揭开朝着我们的一半", "前四种都把裸片粘在铜或者小电路板上，再打线；WLCSP 没有外壳，裸片背面涂一层膜，正面长球")
build(True, False, k)
names(1, k)
k = s.step("翻过来看底面", "QFN 中间一大块焊盘贴着裸片，热从那里走；BGA 和 WLCSP 的脚全在肚子底下，焊好以后看不见")
frame(True, k)
build(False, True, k)
names(2, k)
s.done()

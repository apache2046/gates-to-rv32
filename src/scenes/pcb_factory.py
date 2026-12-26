"""小板 count4 的左上角，走完十二道工序。每一步的形状就是 pcb/basics/factory.py（读者自己运行的那座工厂）做出来的：
哪里有铜、哪里有膜、哪里有锡，都从它那里取；板子四周多留了 1.2 mm，算是还没有切掉的大板。
从 y = 20.8 mm 处切开，正好过一个插件孔（J1 的 2 脚）和一个过孔。
夸大的地方：铜、膜、锡、绿油、白字、镍金和孔壁都画厚了 3 倍；板材 1.51 mm 没有夸大。膜、锡、白字的厚度是取的，没有查到公开的数。"""
# data: src/scenes/_pcb.py
# data: pcb/basics/factory.py
# data: pcb/basics/bitmap.py
# data: pcb/basics/gerber.py
# data: pcb/basics/files.py
# data: pcb/flow/out/count4/fab/count4-F_Cu.gtl
# data: pcb/flow/out/count4/fab/count4-B_Cu.gbl
# data: pcb/flow/out/count4/fab/count4-F_Mask.gts
# data: pcb/flow/out/count4/fab/count4-F_Silkscreen.gto
import math

import _pcb as P
from kit import Scene

M, CUT, RIGHT, H = 1.2, 20.8, 13.0, 1.51                              # 四周多留的边；剖面的 y；窗口右边的 x；板材厚
F = P.factory
FOIL, SEED, PLATED = (3 * v / 1000 for v in (F.FOIL, F.SEED, F.PLATED))
FILM, TIN, MASK, SILK, GOLD = 0.12, 0.022, 0.0456, 0.03, 0.014


class Panel(P.files.Files):
    """同一套文件，四周各多 M 毫米。"""

    def __init__(self, res):
        super().__init__("count4", res)
        self.w, self.h = self.w + M, self.h + M
        self.holes = [(x + M, y + M, d) for x, y, d in self.holes]
        self.points = [p._replace(x=p.x + M, y=p.y + M) for p in self.points]

    def shapes(self, function):
        def move(q):
            return (q[0] + M, q[1] + M)
        return [q._replace(parts=[[move(v) for v in p] for p in q.parts], at=move(q.at) if q.kind != "draw" else [move(v) for v in q.at]) for q in super().shapes(function)]


art = Panel(80)
WIN = (0.0, CUT + M, RIGHT + M, art.h)
cut = lambda b: P.crop(b, *WIN)                                        # noqa: E731
states, plated = [], {s: art.blank() for s in "TB"}


def watch(name, b):
    """每做完一步，记下有哪些片：{名字: (组, 材料, 图, 从多高, 到多高)}。背面向下长。"""
    now = {"body": ("board", "laminate", cut(b.body), 0.0, H)}
    if name == "图形电镀":
        for s in "TB":
            plated[s] = b.tin[s] & b.cu[s]
    thin = FOIL + (SEED if b.um["T"] > F.FOIL else 0.0)
    for s in "TB":
        def lay(key, group, mat, bmp, a, z):
            bmp = cut(bmp)
            if bmp:
                now[key + s] = (group, mat, bmp, H + a, H + z) if s == "T" else (group, mat, bmp, -z, -a)
        t = thin + (PLATED if plated[s] else 0.0)
        lay("thin", "copper", "foil", b.cu[s] - plated[s], 0, thin)
        lay("thick", "copper", "foil", b.cu[s] & plated[s], 0, t)
        lay("film", "film", "film", b.film[s], thin, thin + FILM)
        lay("tin", "tin", "tin", b.tin[s], t, t + TIN)
        lay("mask", "mask", "oil", b.mask[s] - b.cu[s], 0, t + MASK)
        lay("over", "mask", "oil", b.mask[s] & b.cu[s], t, t + MASK)
        lay("silk", "silk", "silk", b.silk[s], t + MASK, t + MASK + SILK)
        lay("gold", "gold", "enig", b.gold[s], t, t + GOLD)
    for k, (x, y, d, wall) in enumerate(b.holes):
        if wall != "光" and WIN[1] - .2 < y and x < WIN[2] + .2:
            t = thin + (PLATED if wall == "厚" else 0.0)
            now[f"wall{k}"] = ("copper", "copper", (x, y, d / 2, 3 * (F.SEED + (F.PLATED if wall == "厚" else 0)) / 1000), -t, H + t)
    states.append(now)


F.make(art, list(F.STEPS), watch=watch)

TELL = {
    "开料": "玻璃布浸了树脂，压成一块硬板，两面贴着铜箔。厂家买来就是这样",
    "钻孔": "钻头把整块板打穿。孔壁上露出来的是板材，不导电：正面和背面还没有通",
    "沉铜": "泡进药水，铜落在每一处露着的地方，孔壁上也有了薄薄一层。从现在起，两面通了",
    "线路": "贴一层感光膜，照图纸曝光，冲洗。膜留在不要铜的地方，露出来的才是走线和焊盘",
    "图形电镀": "通上电，没有膜的地方铜越长越厚，孔壁也是；最外面再盖一层锡",
    "退膜": "膜洗掉。下面那层薄铜露了出来，整块板仍然全部连在一起",
    "蚀刻": "药水吃铜，不吃锡。没有锡盖着的铜全都没了，走线第一次分开",
    "退锡": "换一种药水把锡退掉。铜的形状到这里就定了",
    "阻焊": "整面刷上绿油，曝光、冲洗，只在焊盘上开窗。板子这时才变绿",
    "字符": "印上白字：这里焊哪个零件，哪只脚是第 1 脚",
    "沉金": "露着的铜很快会氧化，镀一层镍，再加薄薄一层金",
    "锣边": "铣刀沿着外形走一圈，板子从大板上掉下来，四角是圆的",
}
s = Scene(azim=-27, elev=33, size=(1100, 678), margin=0.03, exposure=0.1)
GROUPS = {"board": "板材", "copper": "铜", "film": "感光膜", "tin": "锡", "mask": "阻焊", "silk": "白字", "gold": "镍金"}


def same(a, b):
    return b is not None and a[1] == b[1] and a[3:] == b[3:] and (a[2] == b[2] if isinstance(a[2], tuple) else a[2].rows == b[2].rows)


def wall_ring(x, y, r, w):
    """孔壁的截面，切掉 y < 剖面的一半。"""
    n = 28
    if y - r > WIN[1]:
        return P.ring(x, y, r, r - w, n)
    a0, b0 = (math.asin(max(-1.0, min(1.0, (WIN[1] - y) / q))) for q in (r, r - w))
    a = [a0 + (math.pi - 2 * a0) * k / n for k in range(n + 1)]
    b = [b0 + (math.pi - 2 * b0) * k / n for k in range(n + 1)]
    return [([(x + r * math.cos(t), y + r * math.sin(t)) for t in a] + [(x + (r - w) * math.cos(t), y + (r - w) * math.sin(t)) for t in reversed(b)], [])]


for k, name in enumerate(F.STEPS):
    s.step(name, TELL[name])
    for key, q in states[k].items():
        if k and same(q, states[k - 1].get(key)):
            continue
        last = k
        while last + 1 < len(states) and same(q, states[last + 1].get(key)):
            last += 1
        group, mat, what, z0, z1 = q
        polys = wall_ring(*what) if isinstance(what, tuple) else P.trace(what, 0.018, WIN[0], WIN[1], 0.01)
        with s.group(group, GROUPS[group]):
            P.plate(s, mat, polys, z0, z1, bottom=key[-1] == "B", until=None if last + 1 == len(states) else last + 1)


def at(x, y, z=H):
    return (x + M, y + M, z)


J, TOP = 4.0, H + FOIL + SEED + PLATED
s.label("铜箔", at(10.5, 25.5, H + FOIL), side="R", sub="17.5 µm，半盎司", steps=(1, 1))
s.label("板材", at(7.0, CUT, H / 2), side="B", sub="玻璃布和树脂", steps=(1, 1))
s.label("孔壁", at(J, CUT + .5, H * .6), side="L", sub="还不导电", steps=(2, 2))
s.label("过孔", at(11.7, 21.62, H + FOIL), side="R", sub="0.35 mm", steps=(2, 2))
s.label("孔壁上的铜", at(J, CUT + .47, H * .6), side="L", sub="8 µm", steps=(3, 3))
s.label("感光膜", at(12.0, 28.3, H + FOIL + SEED + FILM), side="R", sub="盖着不要的铜", steps=(4, 4))
s.label("露着的铜", at(9.0, 23.1, H + FOIL + SEED), side="T", sub="以后的焊盘", steps=(4, 4))
s.label("锡", at(9.0, 23.1, TOP + TIN), side="T", sub="给下面的铜当雨衣", steps=(5, 5))
s.label("多余的铜", at(7.3, 22.05, H + FOIL + SEED), side="R", steps=(6, 6))
s.label("锡盖着的铜", at(10.5, 25.5, TOP + TIN), side="R", steps=(6, 6))
s.label("板材露出来了", at(9.5, 28.65, H), side="R", steps=(7, 7))
s.label("走线", at(7.3, 21.5, TOP), side="R", sub="0.4 mm 宽", steps=(8, 8))
s.label("焊盘", at(9.0, 23.1, TOP), side="T", steps=(8, 8))
s.label("铺铜", at(10.5, 25.5, TOP), side="R", sub="接地，占满空地", steps=(8, 8))
s.label("开窗", at(9.0, 23.1, TOP), side="T", sub="这里不要绿油", steps=(9, 9))
s.label("过孔被盖住了", at(6.3, 21.5, TOP + MASK), side="R", steps=(9, 9))
s.label("零件的编号", at(9.0, 24.7, TOP + MASK), side="T", steps=(10, 10))
s.label("镍和金", at(9.0, 23.1, TOP), side="T", steps=(11, 11))
s.label("圆角", at(0.6, 27.4, H), side="L", sub="半径 2 mm", steps=(12, 12))
s.done()

#!/usr/bin/env python3
"""一座写在 Python 里的电路板工厂：每道工序是一个函数，改的都是同一块板；做完送去检查。

    python3 factory.py                              照正常的次序做一遍，每一步打印一行
    python3 factory.py --swap 钻孔,沉铜             把两道工序对调
    python3 factory.py --skip 图形电镀              少做一道
    python3 factory.py --drill 0.4,0                钻孔机整个偏了，往右 0.4 mm
    python3 factory.py --etch 300                   蚀刻的深度，微米（正常 30）
    python3 factory.py --order ex/order.txt         次序写在文件里，一行一道
    python3 factory.py -o build/steps               每一步存一张图

这是模型，不是化学：每一层只分“有”和“没有”，厚度整面一样。电路板上常见的毛病，它已经演得出大半。
"""
from __future__ import annotations

import argparse
from pathlib import Path

import etest
from bitmap import Bitmap, circle, save_png
from files import Files

FOIL, SEED, PLATED = 17.5, 8.0, 10.0      # 微米：买来的铜箔；沉铜和一次铜加上的；图形电镀再加上的
SIDEWAYS = 1 / 3                          # 药水往下吃 3 µm，同时往旁边吃 1 µm


class Board:
    """正在做的一块板。T 是正面，B 是背面。每一样东西都是一张黑白图：哪里有，哪里没有。"""

    def __init__(self, art: Files):
        copper, blank = art.copper(), art.blank
        self.blank, self.points, self.want_holes = blank, art.points, art.holes
        self.want = {"T": art.layer(copper[0]), "B": art.layer(copper[-1])}                              # 图纸：想要铜的地方
        self.open = {"T": art.layer("SolderMask,Top"), "B": art.layer("SolderMask,Bot")}                # 图纸：不要阻焊的地方
        self.words = {"T": art.layer("Legend,Top"), "B": art.layer("Legend,Bot")}                        # 图纸：要印的字
        self.shape = art.outline()                                                                       # 图纸：外形
        self.fresh()

    def fresh(self) -> None:
        """什么都还没有。"""
        blank = self.blank
        self.body = blank()                                                                              # 板材
        self.cu, self.film, self.tin, self.mask, self.silk, self.gold = ({"T": blank(), "B": blank()} for _ in range(6))
        self.um = {"T": 0.0, "B": 0.0}                                                                   # 没有加厚过的铜有多厚
        self.holes = []                                                                                  # [x, y, 直径, 孔壁：光 薄 厚]


# ───────────────────────── 十二道工序 ─────────────────────────
def laminate(b: Board) -> None:
    """玻璃布和树脂压成的板，两面贴满铜箔。在这之前做的都不算数：那时还没有板。"""
    b.fresh()
    b.body = b.blank().full()
    for s in "TB":
        b.cu[s], b.um[s] = b.blank().full(), FOIL


def drill(b: Board, dx: float = 0.0, dy: float = 0.0) -> None:
    """钻头经过的地方什么都不剩。孔壁是板材，不导电。"""
    for x, y, d in b.want_holes if b.body else []:
        b.holes.append([x + dx, y + dy, d, "光"])
        for layer in everything(b):
            layer.fill(circle(x + dx, y + dy, d), False)


def seed(b: Board) -> None:
    """药水里的铜落在所有露着的地方，不管那里原来是不是铜。孔壁上也有了薄薄一层。"""
    for s in "TB":
        b.cu[s] = b.cu[s] | (b.body - b.film[s] - b.mask[s])
        b.um[s] += SEED
    for h in b.holes:
        h[3] = "薄" if h[3] == "光" else h[3]


def image(b: Board) -> None:
    """贴上感光膜，照图纸曝光，冲洗。膜留在不要铜的地方。"""
    for s in "TB":
        b.film[s] = b.body - b.want[s]


def plate(b: Board) -> None:
    """通电。没有膜、又导电的地方，铜长厚一点，外面再盖一层锡。"""
    for s in "TB":
        b.tin[s] = b.tin[s] | (b.cu[s] - b.film[s] - b.mask[s])
    for h in b.holes:
        if h[3] == "薄" and mouth_open(h, b.film):
            h[3] = "厚"


def strip(b: Board) -> None:
    """膜没有用了，洗掉。"""
    b.film = {"T": b.blank(), "B": b.blank()}


def etch(b: Board, um: float = 30.0) -> None:
    """药水吃铜，不吃锡，也不吃膜。它往下吃，也往旁边吃：盖着的铜，边上会被掏进去一点。"""
    for s in "TB":
        safe = b.film[s] | b.tin[s] | b.mask[s]
        if um < b.um[s]:                                    # 没有吃透，到处还剩薄薄一层
            b.um[s] -= um
        else:
            b.cu[s] = b.cu[s] & (safe | ~b.body).shrink(um * SIDEWAYS / 1000)
    for h in b.holes:
        if h[3] == "薄" and mouth_open(h, {s: b.film[s] | b.mask[s] for s in "TB"}):
            h[3] = "光"


def detin(b: Board) -> None:
    """锡也没有用了，换一种药水退掉。盖在阻焊下面的锡，药水碰不到。"""
    for s in "TB":
        b.tin[s] = b.tin[s] & b.mask[s]


def cover(b: Board) -> None:
    """整面刷上绿油，曝光、冲洗，在焊盘上开窗。过孔没有开窗，孔口也盖住了。"""
    for s in "TB":
        b.mask[s] = b.blank().full() - b.open[s]
        b.silk[s] = b.silk[s] - b.mask[s]                   # 先印的字，被盖在下面了


def legend(b: Board) -> None:
    """印字。"""
    for s in "TB":
        b.silk[s] = b.silk[s] | (b.words[s] & b.body)


def finish(b: Board) -> None:
    """金落在每一处还露着的铜上。"""
    for s in "TB":
        b.gold[s] = b.cu[s] - b.mask[s] - b.silk[s] - b.tin[s] - b.film[s]


def rout(b: Board) -> None:
    """铣刀沿着外形线走一圈，板子从大板上掉下来。"""
    b.body = b.body & b.shape
    for q in (b.cu, b.film, b.tin, b.mask, b.silk, b.gold):
        for s in "TB":
            q[s] = q[s] & b.shape


STEPS = {"开料": laminate, "钻孔": drill, "沉铜": seed, "线路": image, "图形电镀": plate, "退膜": strip,
         "蚀刻": etch, "退锡": detin, "阻焊": cover, "字符": legend, "沉金": finish, "锣边": rout}
USES = {"钻孔": "PTH.drl", "线路": "F_Cu.gtl、B_Cu.gbl", "阻焊": "F_Mask.gts、B_Mask.gbs", "字符": "F_Silkscreen.gto", "锣边": "Edge_Cuts.gm1"}


# ───────────────────────── 检查 ─────────────────────────
def test(b: Board) -> etest.Report:
    """电气测试：探针只管通不通，不管好不好看。"""
    barrels = [(x, y, d) for x, y, d, wall in b.holes if wall != "光"]
    return etest.check([b.cu["T"], b.cu["B"]], barrels, b.points, {s: b.mask[s] | b.silk[s] | b.film[s] for s in "TB"})


def look(b: Board) -> list[str]:
    """看外观：拍张照片和图纸比。它看得见表面，看不见孔里，也不知道通不通。"""
    out, px = [], 1.5 / b.body.res

    def area(what, least: float, text: str) -> None:
        mm2 = sum(what(s).area() for s in "TB")
        if mm2 > least:
            out.append(text.format(mm2))
    area(lambda s: (b.cu[s] - b.want[s].grow(px)), 0.05, "铜没有蚀刻干净，多出来 {:.1f} mm²")
    area(lambda s: (b.want[s].shrink(0.02 + px) & b.body) - b.cu[s], 0.05, "铜被啃掉太多，边上缩进去不止 0.02 mm，一共少了 {:.1f} mm²")
    broken = sum(any(q not in b.cu[s] for s in "TB" for q in etest.around(*h[:3], b.body.res)) for h in b.holes)
    if broken:
        out.append(f"{len(b.holes)} 个孔里有 {broken} 个钻到了焊盘边上，铜环缺了口")
    area(lambda s: b.tin[s] & b.mask[s], 0.05, "阻焊下面压着 {:.1f} mm² 的锡，以后一焊接就化")
    area(lambda s: (b.words[s] & b.body) - b.silk[s], 0.05, "字少了 {:.1f} mm²")
    area(lambda s: (b.cu[s] & b.open[s]) - b.gold[s] - b.silk[s], 0.05, "焊盘上有 {:.1f} mm² 没有盖上金")
    area(lambda s: b.gold[s] - b.open[s].grow(px), 0.05, "金镀到了不该有的地方，{:.1f} mm²")
    if b.body - b.shape:
        out.append(f"还连着 {(b.body - b.shape).area():.1f} mm² 的边角料，没有沿外形铣下来")
    return out


# ───────────────────────── 帮手 ─────────────────────────
def everything(b: Board) -> list[Bitmap]:
    return [b.body] + [q[s] for q in (b.cu, b.film, b.tin, b.mask, b.silk, b.gold) for s in "TB"]


def mouth_open(h: list, cover_: dict) -> bool:
    """两头的孔口，只要有一头没有盖严，药水就进得去。"""
    x, y, d, _ = h
    ring = [(x + u * d * 0.4, y + v * d * 0.4) for u, v in ((0, 0), (1, 0), (-1, 0), (0, 1), (0, -1), (.7, .7), (-.7, .7), (.7, -.7), (-.7, -.7))]
    return any(q not in cover_[s] for s in "TB" for q in ring)


def make(art: Files, order: list[str], offset=(0.0, 0.0), um: float = 30.0, watch=None) -> Board:
    """照 order 的次序做一块板。watch 每做完一步叫一次。"""
    b = Board(art)
    for name in order:
        step = STEPS[name]
        step(b, *offset) if step is drill else step(b, um) if step is etch else step(b)
        if watch:
            watch(name, b)
    return b


def picture(b: Board, side: str = "T") -> tuple[list[Bitmap], list[str]]:
    """从上面看下去：一层盖一层，每样东西一种颜色。返回给 save_png 用的图层和颜色。"""
    bare, under = b.cu[side] - b.mask[side], b.cu[side] & b.mask[side]
    return ([b.body, bare, b.tin[side], b.film[side], b.mask[side], under, b.gold[side], b.silk[side]],
            ["#2b2f36", "#d9c58a", "#c9713f", "#c6cad0", "#4a7fd0", "#2f7d55", "#1f9a63", "#e8b23a", "#f4f6f8"])


def report(b: Board) -> tuple[bool, str]:
    """两样检查都做，写成几行话。"""
    seen, r = look(b), test(b)
    return not seen and etest.good(r), "\n".join([f"外观  {t}" for t in seen or ["和图纸一样"]] + [etest.verdict(r)])


def read_order(path: str) -> list[str]:
    """一行一道工序，# 后面是注释。"""
    order = [t.split("#")[0].strip() for t in Path(path).read_text(encoding="utf-8").split("\n")]
    odd = [t for t in order if t and t not in STEPS]
    if odd:
        raise SystemExit(f"没有这道工序：{'、'.join(odd)}。有的是：{'、'.join(STEPS)}")
    return [t for t in order if t]


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--swap", default="")
    ap.add_argument("--skip", default="")
    ap.add_argument("--order", default="")
    ap.add_argument("--drill", default="0,0")
    ap.add_argument("--etch", type=float, default=30.0)
    ap.add_argument("--res", type=int, default=100)
    ap.add_argument("-o", dest="out", default="")
    a = ap.parse_args()
    order = read_order(a.order) if a.order else list(STEPS)
    if a.swap:
        x, y = (order.index(t) for t in a.swap.split(","))
        order[x], order[y] = order[y], order[x]
    order = [t for t in order if t not in a.skip.split(",")]
    print("工序　　　正面的铜　　露着的铜　　孔壁有铜　用到的文件")

    def show(name: str, b: Board) -> None:
        bare = (b.cu["T"] - b.mask["T"] - b.gold["T"] - b.silk["T"] - b.film["T"] - b.tin["T"]).area()
        walls = sum(h[3] != "光" for h in b.holes)
        print(f"{name}{'　' * (4 - len(name))} {b.cu['T'].area():8.1f} mm² {bare:7.1f} mm² {walls:5d}/{len(b.holes):<4d}　{USES.get(name, '')}")
        if a.out:
            Path(a.out).mkdir(parents=True, exist_ok=True)
            save_png(Path(a.out) / f"{order.index(name) + 1:02d}.png", *picture(b))
    b = make(Files(res=a.res), order, tuple(float(v) for v in a.drill.split(",")), a.etch, show)
    good, text = report(b)
    print(text)
    return 0 if good else 1


if __name__ == "__main__":
    raise SystemExit(main())

"""打线图的八种错法。每个函数拿到一张排好的图，照着“当时做了什么”改动它；ALL 里写着应当由哪条规则抓住。

    python3 -B bond.py break mirror      弄错一种，看检查程序怎么说
    python3 -B bond.py breaks            八种都试一遍
"""
import math

import bond
from shapes import OUT


def straight(dia):
    """打到底部焊盘的线，全部垂直于裸片的边拉出去，没有跟着两边的线倾斜。"""
    for w in dia.wires:
        if w.to == "EP":
            nx, ny = OUT[dia.side(w)]
            out = dia.die[0] / 2 + bond.DOWN - abs(w.x) if nx else dia.die[1] / 2 + bond.DOWN - abs(w.y)
            w.tx, w.ty = w.x + out * nx, w.y + out * ny


def swap(dia):
    """抄打线表的时候，相邻两个信号的脚号写反了。"""
    k = next(k for k, (a, b) in enumerate(zip(dia.wires, dia.wires[1:])) if bond.role(a.net) == bond.role(b.net) == "信号")
    a, b = dia.wires[k], dia.wires[k + 1]
    (a.to, a.tx, a.ty), (b.to, b.tx, b.ty) = (b.to, b.tx, b.ty), (a.to, a.tx, a.ty)


def mirror(dia):
    """对着数据手册上的底视图画的：左右反了。"""
    for w in dia.wires:
        w.x, w.side = -w.x, ""
        if w.to == "EP":
            w.tx = -w.tx


def rotate(dia):
    """裸片粘的时候转了 90 度。"""
    for w in dia.wires:
        w.x, w.y, w.side = -w.y, w.x, ""
        if w.to == "EP":
            w.tx, w.ty = -w.ty, w.tx


def tiny(dia):
    """换了更密的工艺，整颗裸片连同焊盘缩小到一半，封装没有换。"""
    s = 0.5
    dia.die = (s * dia.die[0], s * dia.die[1])
    for w in dia.wires:
        if w.to == "EP":
            w.tx, w.ty = w.tx - (1 - s) * w.x, w.ty - (1 - s) * w.y
        w.x, w.y, w.open = s * w.x, s * w.y, s * w.open


def shift(dia):
    """粘片机没有对准，裸片往左上偏了 0.6 mm。"""
    bond.move(dia, -0.6, 0.6)


def thick(dia):
    """机器上装的是 33 µm 的线，没有换成 20 µm 的。"""
    dia.d = 0.033


def forgot(dia):
    """少打了一根地线。"""
    w = next(w for w in reversed(dia.wires) if w.net == "GND")
    w.to, w.tx, w.ty = "", math.nan, math.nan


ALL = {"straight": (straight, "交叉"), "swap": (swap, "网络"), "mirror": (mirror, "交叉"), "rotate": (rotate, "交叉"),
       "tiny": (tiny, "间距"), "shift": (shift, "间距"), "thick": (thick, "球"), "forgot": (forgot, "网络")}

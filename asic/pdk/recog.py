"""从图形里认出晶体管，再顺着接触孔和金属把线连起来，得到一份网表；和工艺库自带的网表对一对。只用标准库，读 data/ 里的六个单元。

    python3 recog.py            六个单元都认一遍
    python3 recog.py nand2_1    只认一个，把每个晶体管列出来
"""
from __future__ import annotations

import csv
import re
import sys

import readgds
from kit import CELL_GDS, DATA, path, table
from plane import Plane

NUM = {r["name"]: (int(r["layer"]), int(r["datatype"])) for r in csv.DictReader(open(DATA / "layers.csv", encoding="utf-8"))}
USE = ["nwell", "diff", "tap", "poly", "nsdm", "psdm", "lvtn", "hvtp", "hvtr", "hvi", "licon", "li1", "mcon", "met1"]


def layers(cell: str) -> tuple[dict[str, Plane], list]:
    """（{层名: 一张黑白图}, [(层名, x, y, 名字)]）"""
    lib = readgds.cells(path(CELL_GDS))
    top = "sky130_fd_sc_hd__" + cell
    if top not in lib:
        sys.exit(f"没有这个单元：{cell}")
    shapes, name = readgds.flat(lib, top), {v: k for k, v in NUM.items()}
    pts = [p for *_, q in shapes for p in q]
    box = (min(p[0] for p in pts), min(p[1] for p in pts), max(p[0] for p in pts), max(p[1] for p in pts))
    out = {n: Plane.blank(box) for n in USE}
    for a, b, q in shapes:
        if name.get((a, b)) in out:
            out[name[a, b]].polygon(q)
    return out, [(name.get((a, b), "").split(".")[0], x, y, s) for a, b, x, y, s in lib[top]["texts"]]


def kind(at: Plane, L: dict[str, Plane]) -> str:
    """这块沟道上还盖着哪些层，就是哪一种管子。"""
    has = lambda n: bool(at & L[n])                                       # noqa: E731
    p = has("nwell")
    if has("hvi"):
        return "pfet_g5v0d10v5" if p else "nfet_g5v0d10v5"
    if p:
        return "pfet_01v8" + ("_hvt" if has("hvtp") else "_lvt" if has("lvtn") else "_mvt" if has("hvtr") else "")
    return "nfet_01v8" + ("_lvt" if has("lvtn") else "")


def netlist(L: dict[str, Plane], names: list) -> list[tuple[str, float, float, str, str, str]]:
    """[(种类, W, L, 源或漏, 栅, 漏或源)]，W、L 是微米。"""
    gate = L["diff"] & L["poly"]                                         # 有源区和多晶硅重叠的地方是沟道
    pieces = [(n, q) for n, plane in (("sd", L["diff"] - L["poly"]), ("tap", L["tap"]), ("poly", L["poly"]), ("li1", L["li1"]), ("met1", L["met1"])) for q in plane.islands()]
    father = list(range(len(pieces)))

    def root(k):
        while father[k] != k:
            k = father[k]
        return k
    for hole, below, above in (("licon", ("sd", "tap", "poly"), "li1"), ("mcon", ("li1",), "met1")):
        for h in L[hole].islands():                                      # 一个孔把它碰到的上下两块连成一根线
            hit = [k for k, (n, q) in enumerate(pieces) if (n in below or n == above) and h & q]
            for k in hit[1:]:
                father[root(k)] = root(hit[0])
    name = {}
    for layer, x, y, s in names:                                         # 版图里写着的名字
        for k, (n, q) in enumerate(pieces):
            if n == layer:
                dot = q.new([0] * len(q.rows))
                dot.paint(x, y, x + 0.005, y + 0.005)
                if dot & q:
                    name[root(k)] = s
    net = lambda k: name.get(root(k), f"n{root(k)}")                      # noqa: E731
    out = []
    for g in gate.islands():
        x0, y0, x1, y1 = g.box()
        side = [k for k, (n, q) in enumerate(pieces) if n == "sd" and g.grow(0.005) & q]
        across = any(q.box()[0] >= x1 - 1e-6 or q.box()[2] <= x0 + 1e-6 for k in side for q in [pieces[k][1]])      # 源漏在左右：电流横着走
        w, length = (y1 - y0, x1 - x0) if across else (x1 - x0, y1 - y0)
        wire = next(k for k, (n, q) in enumerate(pieces) if n == "poly" and g & q)
        out.append((kind(g, L), round(w, 3), round(length, 3), net(side[0]), net(wire), net(side[-1])))
    return out


def reference(cell: str) -> list[tuple[str, float, float, str, str, str]]:
    text = (DATA / "cells.spice").read_text()
    body = re.search(rf"^\.subckt \S+__{cell} .*?^\.ends", text, re.S | re.M)[0]
    # w=650000u：u 是百万分之一，650000u 就是 0.65，单位微米。写法很怪，数是对的
    return [(m[4], round(float(m[5]) / 1e6, 3), round(float(m[6]) / 1e6, 3), m[1], m[2], m[3])
            for m in re.finditer(r"^X\d+ (\S+) (\S+) (\S+) \S+ sky130_fd_pr__(\S+) w=(\S+)u l=(\S+)u$", body, re.M)]


def same(a: list, b: list, pins: set[str]) -> bool:
    """两份网表是不是同一个电路。引脚按名字认；中间的线没有共同的名字，就看它连着什么：
    每条线的记号由它连着的管子决定，管子的记号又由它连着的线决定，来回算几遍。"""
    def marks(t):
        colour = {n: n if n in pins else "?" for dev in t for n in dev[3:]}
        for _ in range(8):
            seen: dict = {n: [] for n in colour}
            for k, w, length, s, g, d in t:
                one = (k, w, length, colour[g], *sorted((colour[s], colour[d])))
                for n, role in ((s, "sd"), (d, "sd"), (g, "g")):
                    seen[n].append((role, one))
            colour = {n: c if c in pins else str(hash(str(sorted(seen[n], key=str)))) for n, c in colour.items()}
        return sorted(str((k, w, length, colour[g], *sorted((colour[s], colour[d])))) for k, w, length, s, g, d in t)
    return marks(a) == marks(b)


def main(argv: list[str]) -> int:
    every = re.findall(r"^\.subckt sky130_fd_sc_hd__(\S+)", (DATA / "cells.spice").read_text(), re.M)
    bad = 0
    for cell in argv or every:
        got = netlist(*layers(cell))
        want = reference(cell)
        ok = same(got, want, {"A", "B", "A0", "A1", "A2", "B1", "S", "X", "Y", "VPWR", "VGND"})
        bad += not ok
        print(f"{cell:<14}认出 {len(got):>2} 个晶体管，网表里有 {len(want):>2} 个：{'连法、种类、尺寸都一样' if ok else '对不上'}")
        if argv:
            print(table(["种类", "W µm", "L µm", "一头", "栅", "另一头"], [[k, f"{w:g}", f"{n:g}", s, g, d] for k, w, n, s, g, d in got]))
    print("FAIL" if bad else "PASS")
    return bool(bad)


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))

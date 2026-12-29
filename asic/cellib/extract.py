#!/usr/bin/env python3
"""从完整的 sky130 工艺包里取出这一章用的两份小数据。读者不必运行它：结果已经在 data/ 里。

    python3 extract.py               重新生成 data/cells.txt 和 data/shapes.json（要先装 python3 tools/setup.py --gds）
    python3 extract.py --check       不写文件，只和现有的两份逐字比较（make data-check）
    python3 extract.py --lvs         对库里全部单元做一遍“版图提取的管子 = 网表里的管子”

data/cells.txt     全部单元的晶体管网表，一只管子一行。内容来自 sky130_fd_sc_hd.spice，只是写法缩短了
data/shapes.json   几十个单元的版图：每块图形是哪一层、属于哪根线；每只管子在哪里、栅极和两头接哪根线

怎样从图形里认出管子（真正的版图提取工具也这样做）：
  多晶硅压过有源区的地方是栅极；栅极把有源区切成一段一段，每段是一个源极或漏极；
  接触孔把有源区、多晶硅和局部互连接起来，再上面的孔把局部互连和第 1 层金属接起来；连在一起的图形是同一根线。
认出来以后和网表对：管子的个数、种类、宽、长、接法都要一样。
"""
from __future__ import annotations

import collections
import hashlib
import json
import re
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[1]
sys.path.insert(0, str(ROOT / "tools"))
import gds_read  # noqa: E402

COMMIT = "18519922fbe66f4bb44388c662ab9bb1daa19f53"
REF = ROOT / f".tools/librelane/pdk/ciel/sky130/versions/{COMMIT}/sky130A/libs.ref/sky130_fd_sc_hd"
P = "sky130_fd_sc_hd__"
KIND = {"nfet_01v8": "N", "pfet_01v8_hvt": "P", "special_nfet_01v8": "n", "special_pfet_01v8_hvt": "p"}
LAYER = {(64, 20): "nwell", (65, 20): "diff", (65, 44): "tap", (66, 20): "poly", (66, 44): "licon", (67, 20): "li1", (67, 44): "mcon", (68, 20): "met1"}
LABEL = {(67, 5): "li1", (68, 5): "met1", (64, 5): "nwell", (64, 59): "sub", (122, 16): "sub"}
SHOWN = """inv_1 inv_2 inv_4 buf_1 nand2_1 nand2_2 nand3_1 nand4_1 nor2_1 nor4_1 a21oi_1 a21oi_2 o21ai_1 a22oi_1 o22ai_1 a31oi_1 a222oi_1 and2_1 a21o_1 xor2_1 xnor2_1 mux2_1 mux2i_1 mux4_2
           maj3_1 ha_1 fa_1 dlxtp_1 dfxtp_1 dfrtp_1 sdfxtp_1 dlclkp_1 ebufn_1 einvn_1 conb_1 tapvpwrvgnd_1 decap_3 diode_2 fill_1 clkinv_1 dlygate4sd3_1 lpflow_isobufsrc_1""".split()


# ───────────────────────── 网表 ─────────────────────────
def um(s: str) -> float:
    m = re.fullmatch(r"([\d.eE+-]+?)([uUnN]?)", s)
    return round(float(m[1]) * {"": 1, "u": 1e-6, "n": 1e-9}[m[2].lower()], 4)


def netlists() -> dict:
    """单元 → (引脚, [(种类, 宽, 长, 漏, 栅, 源)], 别的元件的原文)。"""
    out: dict = {}
    cur = None
    text = re.sub(r"\n\+", " ", (REF / f"spice/{P[:-2]}.spice").read_text(encoding="utf-8"))
    for t in text.splitlines():
        w = t.split()
        if t.startswith(".subckt"):
            cur = out[w[1].split("__")[1]] = (w[2:], [], [])
        elif t.startswith("X") and cur:
            i = next((k for k, x in enumerate(w) if x.startswith("sky130_fd_pr__")), None)
            kind = KIND.get(w[i][14:]) if i else None
            if kind:
                q = dict(x.split("=") for x in w[i + 1:])
                d, g, s = (x.replace("#", "") for x in w[1:4])
                cur[1].append((kind, um(q["w"]), um(q["l"]), d, g, s))
            else:
                cur[2].append(" ".join(w[1:]).replace("#", "").replace("sky130_fd_pr__", ""))
    return out


def cells_text(nets: dict) -> str:
    head = ["# sky130_fd_sc_hd 全部单元的晶体管网表，由 asic/cellib/extract.py 从 sky130_fd_sc_hd.spice 缩写而来（来源和许可见 SOURCE.txt）",
            "# 每个单元一段：.单元 引脚…    一只管子一行：种类 宽 漏极 栅极 源极 [长，不写就是 0.15]    单位 µm",
            "# 种类：N、P 是普通的 N 管和 P 管；n、p 是同样的管子，只是比设计规则允许的更窄，标准单元里专门放行。衬底一律接 VNB，N 阱一律接 VPB，不写出来",
            "# a_208_47 这样的名字是提取工具起的：两个数是这根线的一个角在版图里的位置，一格 0.005 µm"]
    for name in sorted(nets, key=lambda n: (n.rsplit("_", 1)[0], int(n.rsplit("_", 1)[1]) if n.rsplit("_", 1)[-1].isdigit() else 0)):
        pins, fets, other = nets[name]
        head.append(f".{name} {' '.join(p for p in pins if p not in ('VNB', 'VPB'))}")
        head += [f"{k} {w:g} {d} {g} {s}" + (f" {l:g}" if l != 0.15 else "") for k, w, l, d, g, s in fets]
        head += [f"* {t}" for t in other]
    return "\n".join(head) + "\n"


# ───────────────────────── 图形 ─────────────────────────
def rects(polys: list) -> list[tuple]:
    """一堆横平竖直的多边形的并集，切成互不重叠的长方形。"""
    ys = sorted({y for p in polys for _, y in p})
    out, live = [], {}
    for y0, y1 in zip(ys, ys[1:]):
        m, spans = (y0 + y1) / 2, []
        for p in polys:
            xs = sorted(xa for (xa, ya), (xb, yb) in zip(p, p[1:] + p[:1]) if xa == xb and min(ya, yb) < m < max(ya, yb))
            spans += list(zip(xs[::2], xs[1::2]))
        merged: list = []
        for a, b in sorted(spans):
            if merged and a <= merged[-1][1]:
                merged[-1][1] = max(merged[-1][1], b)
            else:
                merged.append([a, b])
        now = {(a, b): live.pop((a, b), y0) for a, b in merged}
        out += [(a, y, b, y0) for (a, b), y in live.items()]
        live = now
    return out + [(a, y, b, ys[-1]) for (a, b), y in live.items()]


def touch(a, b) -> bool:
    """有一条公共边（或者重叠）；只碰着一个角不算。"""
    dx, dy = min(a[2], b[2]) - max(a[0], b[0]), min(a[3], b[3]) - max(a[1], b[1])
    return (dx > 0 and dy >= 0) or (dx >= 0 and dy > 0)


def over(a, b) -> bool:
    return min(a[2], b[2]) > max(a[0], b[0]) and min(a[3], b[3]) > max(a[1], b[1])


def cut(rs: list, holes: list) -> list:
    """长方形减去长方形。"""
    for h in holes:
        out = []
        for r in rs:
            if not over(r, h):
                out.append(r)
                continue
            x0, y0, x1, y1 = r
            a, b = max(x0, h[0]), min(x1, h[2])
            out += [q for q in ((x0, y0, a, y1), (b, y0, x1, y1), (a, y0, b, h[1]), (a, h[3], b, y1)) if q[2] > q[0] and q[3] > q[1]]
        rs = out
    return rs


def clump(rs: list) -> list[list]:
    """碰在一起的长方形归成一块。"""
    left, out = list(rs), []
    while left:
        todo, one = [left.pop()], []
        while todo:
            r = todo.pop()
            one.append(r)
            near = [q for q in left if touch(q, r)]
            left = [q for q in left if q not in near]
            todo += near
        out.append(one)
    return out


class Layout:
    def __init__(self, cell):
        self.poly = collections.defaultdict(list)
        for layer, dt, pts in cell.polys:
            if (layer, dt) in LAYER:
                self.poly[LAYER[layer, dt]].append(pts)
        self.texts = [(LABEL[a, b], x, y, s) for a, b, x, y, s in cell.texts if (a, b) in LABEL]
        box = next((p for a, b, p in cell.polys if (a, b) == (236, 0)), None) or next((p for a, b, p in cell.polys if (a, b) == (235, 4)), None)
        self.width = max(x for x, _ in box) if box else 0
        self.extract()

    def extract(self) -> None:
        R = {k: rects(v) for k, v in self.poly.items()}
        gate = [(max(a[0], b[0]), max(a[1], b[1]), min(a[2], b[2]), min(a[3], b[3])) for a in R.get("diff", []) for b in R.get("poly", []) if over(a, b)]
        gates = clump(gate)
        self.pieces = [("sd", c) for c in clump(cut(R.get("diff", []), gate))]                       # 源极、漏极
        self.pieces += [(k, c) for k in ("tap", "poly", "li1", "met1") for c in clump(R.get(k, []))]
        up = list(range(len(self.pieces)))

        def root(i):
            while up[i] != i:
                up[i] = up[up[i]]
                i = up[i]
            return i

        def under(kinds, r):
            return [i for i, (k, c) in enumerate(self.pieces) if k in kinds and any(over(q, r) for q in c)]
        for hole, low, high in (("licon", ("sd", "tap", "poly"), "li1"), ("mcon", ("li1",), "met1")):
            for r in R.get(hole, []):
                hit = under(low, r) + under((high,), r)
                for i in hit[1:]:
                    up[root(i)] = root(hit[0])
        self.net = [root(i) for i in range(len(self.pieces))]
        self.name: dict = {}
        for layer, x, y, s in self.texts:
            for i, (k, c) in enumerate(self.pieces):
                if k == layer and any(q[0] <= x <= q[2] and q[1] <= y <= q[3] for q in c):
                    self.name.setdefault(self.net[i], s)
        well = R.get("nwell", [])
        self.fets = []
        for g in gates:
            x0, y0, x1, y1 = min(r[0] for r in g), min(r[1] for r in g), max(r[2] for r in g), max(r[3] for r in g)
            poly = under(("poly",), g[0])[0]
            sides = [i for i, (k, c) in enumerate(self.pieces) if k == "sd" and any(touch(q, r) for q in c for r in g)]
            horiz = any(q[2] <= x0 or q[0] >= x1 for i in sides for q in self.pieces[i][1] if any(touch(q, r) for r in g))      # 源漏在左右两边
            area = sum((r[2] - r[0]) * (r[3] - r[1]) for r in g)
            length = min(r[2] - r[0] for r in g) if horiz else min(r[3] - r[1] for r in g)
            kind = "P" if any(over(w, (x0, y0, x1, y1)) for w in well) else "N"
            if len(sides) == 1:                      # 两头是同一块有源区（去耦电容）
                sides *= 2
            self.fets.append({"k": kind, "w": round(area / length / 1000, 4), "l": length / 1000, "g": self.net[poly], "ds": tuple(self.net[i] for i in sides), "r": (x0, y0, x1, y1)})


def mark(*x) -> int:
    """和 hash() 一样把东西揉成一个数，只是每次运行都相同（字符串的 hash() 每次开机器都换）。"""
    return int.from_bytes(hashlib.blake2b(repr(x).encode(), digest_size=8).digest(), "big")


def refine(fets: list, fixed: dict) -> tuple[dict, list]:
    """给每根线算一个只和“接法”有关的记号：有名字的线从名字出发，每一轮把邻居的记号揉进来。两边记号一样，接法就一样。"""
    nets = {n for _, _, _, g, ds in fets for n in (g, *ds)}
    h = {n: mark("net", fixed.get(n, "")) for n in nets}
    for _ in range(12):
        near = collections.defaultdict(list)
        for k, w, l, g, ds in fets:
            a, b = h[ds[0]], h[ds[1]]
            near[g].append(mark(k, w, l, "g", min(a, b), max(a, b)))
            near[ds[0]].append(mark(k, w, l, "d", h[g], b))
            near[ds[1]].append(mark(k, w, l, "d", h[g], a))
        h = {n: mark(h[n], sorted(near[n])) for n in nets}
    return h, sorted((k, w, l, h[g], *sorted((h[ds[0]], h[ds[1]]))) for k, w, l, g, ds in fets)


def compare(lay: Layout, fets: list) -> tuple[bool, dict]:
    """版图里认出来的管子和网表比。返回（一样吗，版图里的线 → 网表里的名字）。"""
    mine = [(f["k"], round(f["w"], 3), round(f["l"], 3), f["g"], f["ds"]) for f in lay.fets]
    theirs = [(k.upper(), round(w, 3), round(l, 3), g, (d, s)) for k, w, l, d, g, s in fets]
    fa, fb = dict(lay.name), {n: n for _, _, _, g, ds in theirs for n in (g, *ds) if not re.fullmatch(r"a_n?\d+_n?\d+", n)}
    while True:
        ha, a = refine(mine, fa)
        hb, b = refine(theirs, fb)
        if a != b:
            return False, {}
        twice = sorted(n for n, c in collections.Counter(ha.values()).items() if c > 1)
        if not twice:
            back = {v: n for n, v in hb.items()}
            return True, {n: back[v] for n, v in ha.items()}
        # 有几根线地位完全一样（并联的两串管子，各自中间那一点）：先认定一对，再揉一遍，直到每根线都不同
        x, y = min(n for n, v in ha.items() if v == twice[0]), min(n for n, v in hb.items() if v == twice[0])
        fa[x] = fb[y] = f"={y}"


def shapes(lay: Layout, names: dict) -> dict:
    """给网页和画图用的写法：坐标以 5 nm 为一格，每块图形带着线号。"""
    order = sorted({*names.values(), *lay.name.values()})
    nid = {n: i for i, n in enumerate(order)}
    of = lambda i: nid.get(names.get(lay.net[i], lay.name.get(lay.net[i], "")), -1)
    g5 = lambda pts: [round(v / 5) for p in pts for v in p]
    out: dict = {"w": round(lay.width / 5), "nets": order, "nwell": [g5(p) for p in lay.poly["nwell"]]}
    well = rects(lay.poly["nwell"]) if lay.poly["nwell"] else []
    out["sd"] = [["P" if any(over(w, r) for w in well) else "N", of(i), *(round(v / 5) for v in r)] for i, (k, c) in enumerate(lay.pieces) if k == "sd" for r in c]
    out["tap"] = [["N" if any(over(w, r) for w in well) else "P", of(i), *(round(v / 5) for v in r)] for i, (k, c) in enumerate(lay.pieces) if k == "tap" for r in c]
    for layer in ("poly", "li1", "met1"):
        out[layer] = []
        for p in lay.poly[layer]:
            r = rects([p])[0]
            i = next(i for i, (k, c) in enumerate(lay.pieces) if k == layer and any(over(q, r) for q in c))
            out[layer].append([of(i), *g5(p)])
    for layer in ("licon", "mcon"):
        out[layer] = [[round(v / 5) for v in r] for r in rects(lay.poly[layer])] if lay.poly[layer] else []
    out["fets"] = [[f["k"], f["w"], nid[names[f["g"]]], *(nid[names[x]] for x in f["ds"]), *(round(v / 5) for v in f["r"])] + ([f["l"]] if f["l"] != 0.15 else []) for f in lay.fets]
    return out


def main(argv: list[str]) -> int:
    if not REF.is_dir():
        print("没有安装完整的 sky130 工艺包，跳过（python3 tools/setup.py --gds）。data/ 里的两份数据照样能用")
        return 0
    nets = netlists()
    gds = gds_read.read_gds(REF / f"gds/{P[:-2]}.gds")
    if "--lvs" in argv:
        good, bad = 0, []
        for name, (_, fets, _) in sorted(nets.items()):
            c = gds.cells.get(P + name)
            if c is None or c.refs or not fets:
                bad.append(f"{name}（{'版图里没有' if c is None else '由别的单元拼成' if c.refs else '没有晶体管'}）")
                continue
            ok, _ = compare(Layout(c), fets)
            good += ok
            if not ok:
                bad.append(name)
        print(f"{good} 个单元：从版图认出来的管子和网表完全一致")
        print("没有比的或者对不上的：" + "、".join(bad))
        return 0
    text = cells_text(nets)
    data = {}
    for name in SHOWN:
        lay = Layout(gds.cells[P + name])
        ok, names = compare(lay, nets[name][1])
        if not ok:
            sys.exit(f"FAIL  {name}：从版图认出来的管子和网表不一样")
        data[name] = shapes(lay, names)
    js = "{\n" + ",\n".join(f'"{k}":{json.dumps(v, separators=(",", ":"))}' for k, v in data.items()) + "\n}\n"
    todo = {HERE / "data/cells.txt": text, HERE / "data/shapes.json": js}
    if "--check" in argv:
        bad = [f.name for f, t in todo.items() if not f.exists() or f.read_text(encoding="utf-8") != t]
        print("FAIL  和重新提取的不一样：" + " ".join(bad) if bad else f"PASS  data/ 里的两份和重新提取的逐字相同（{len(nets)} 个网表，{len(data)} 个版图）")
        return 1 if bad else 0
    (HERE / "data").mkdir(exist_ok=True)
    for f, t in todo.items():
        f.write_text(t, encoding="utf-8")
        print(f"{f.relative_to(HERE)}：{len(t):,} 字节")
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))

"""SKY130 的竖直尺寸，以及把 GDS 里的平面图形拉成立体。别的场景 import 它；它自己不是场景。

每层的厚度和层与层的距离，下面两处逐个对过，全部一致：
  [1] PDK 里 libs.tech/magic/sky130A-extract.tech 第 42 – 71 行的 height 表（open_pdks 18519922fbe6）
  [2] SkyWater PDK 文档 Criteria & Assumptions 里的 Process Stack Diagram（docs/_static/metal_stack.svg）
硅面在哪里，以 [1] 为准：有源区的顶在 0.3262。旁证是同一份文件里的电容：局部互连对阱 36.888 aF/µm²，对有源区 56.321，去除 3.9 × 8.854 aF/µm，得到离阱 0.936、离有源区 0.613 µm。
（[2] 的画法不同：它把有源区的顶画在 0，场氧叠在硅的上面，照它画，接触孔会高出五成。）
画图时把硅面当 0 更方便，所以下面的数都比原文小 0.3262。整张表和 src/scenes/data/stack_sky130.csv 用脚本对过。

隔离沟画成 0.3262 深、顶面和硅面齐平，这是简化：0.3262 是场氧的厚度，其中约 0.07 高出硅面，沟大约只有 0.26 深（SkyWater 没有公布沟深）。

用法：
    g = sky.load();  sh = sky.shapes(g, "sky130_fd_sc_hd__inv_1")
    sky.build(s, sh, (x0, y0, x1, y1), upto="met1")          一次搭好
    sky.silicon(s, sh, frame);  s.step(…);  sky.gate(s, sh, frame);  sky.metal(s, sh, "li1", frame)        分步骤的场景一层一层搭
"""
from __future__ import annotations

import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
sys.path[:0] = [str(ROOT / "tools")]
import gds_read  # noqa: E402

PDK = ROOT / ".tools/librelane/pdk/ciel/sky130/versions/18519922fbe66f4bb44388c662ab9bb1daa19f53/sky130A"
CELLS = PDK / "libs.ref/sky130_fd_sc_hd/gds/sky130_fd_sc_hd.gds"
STI = 0.3262                     # 场氧的厚度 [1][2]，这里当作隔离沟的深度
JUNCTION = 0.10                  # 源极、漏极有多深：Criteria & Assumptions 的 Table 3b, Junction Depths
WELL = 1.1                       # N 阱有多深：同一张表
GATEOX = 0.0041                  # 栅氧：晶体管模型 sky130_fd_pr__nfet_01v8 里的 toxe = 4.148 nm（电学上的等效厚度，实物约 3.2 nm）


def _up(lo: float, thick: float) -> tuple[float, float]:
    """原文里的底和厚度 → 从硅面量起的底和顶。"""
    return round(lo - STI, 4), round(lo - STI + thick, 4)


# 名字: ((GDS 层, 类型), 底, 顶)。底和厚度照抄原文
STACK = {
    "poly": ((66, 20), GATEOX, GATEOX + 0.18), "licon": ((66, 44), *_up(0.3262, 0.6099)), "li1": ((67, 20), *_up(0.9361, 0.1)), "mcon": ((67, 44), *_up(1.0361, 0.34)),
    "met1": ((68, 20), *_up(1.3761, 0.36)), "via": ((68, 44), *_up(1.7361, 0.27)), "met2": ((69, 20), *_up(2.0061, 0.36)), "via2": ((69, 44), *_up(2.3661, 0.42)),
    "met3": ((70, 20), *_up(2.7861, 0.845)), "via3": ((70, 44), *_up(3.6311, 0.39)), "met4": ((71, 20), *_up(4.0211, 0.845)), "via4": ((71, 44), *_up(4.8661, 0.505)), "met5": ((72, 20), *_up(5.3711, 1.26)),
}
NWELL, DIFF, TAP = (64, 20), (65, 20), (65, 44)
MAT = {"licon": "licon", "mcon": "mcon", "via": "via", "via2": "via", "via3": "via", "via4": "via"}
BELOW = {"li1": "licon", "met1": "mcon", "met2": "via", "met3": "via2", "met4": "via3", "met5": "via4"}      # 每层导体靠哪种孔接到下面
TITLE = {"poly": "多晶硅", "li1": "局部互连", "met1": "第 1 层金属", "met2": "第 2 层金属", "met3": "第 3 层金属", "met4": "第 4 层金属", "met5": "第 5 层金属"}
ORDER = list(TITLE)
_CACHE: dict = {}


def load(path: Path = CELLS):
    path = Path(path)
    if path not in _CACHE:
        if not path.exists():
            raise SystemExit(f"没有 {path}：先运行 python3 tools/setup_gds.py")
        _CACHE[path] = gds_read.read_gds(path)
    return _CACHE[path]


def shapes(gds, cell: str, box=None) -> dict:
    """{(层, 类型): [多边形…]}，单位微米。box 是 (x0, y0, x1, y1)，只取和它相交的。"""
    k = gds.dbu if hasattr(gds, "dbu") else 0.001
    b = None if box is None else tuple(v / k for v in box)
    out: dict = {}
    for layer, dt, pts, _ in gds_read.flatten(gds, cell, None, b):
        out.setdefault((layer, dt), []).append([(x * k, y * k) for x, y in pts])
    return out


# ───────── 平面上的运算 ─────────
def straight(p) -> bool:
    """只有横边和竖边。"""
    return all(abs(xa - xb) < 1e-6 or abs(ya - yb) < 1e-6 for (xa, ya), (xb, yb) in zip(p, p[1:] + p[:1]))


def union(polys, clip=None) -> list[tuple[float, float, float, float]]:
    """直角多边形的并集，切成互不重叠的长方形 (x0, y0, x1, y1)。重叠的面放在一起渲染会发花，所以先并起来。"""
    segs = []                                        # 竖边：(x, 低 y, 高 y, 多边形号)
    for n, p in enumerate(polys):
        for (xa, ya), (xb, yb) in zip(p, p[1:] + p[:1]):
            if abs(xa - xb) < 1e-9 and abs(ya - yb) > 1e-9:
                segs.append((round(xa, 5), round(min(ya, yb), 5), round(max(ya, yb), 5), n))
    ys = sorted({v for s in segs for v in s[1:3]})
    if clip:
        ys = sorted({min(max(y, clip[1]), clip[3]) for y in ys})
    segs.sort(key=lambda s: s[1])
    out, live, i = [], {}, 0
    active: list = []
    for y0, y1 in zip(ys, ys[1:]):
        if y1 - y0 < 1e-7:
            continue
        m = (y0 + y1) / 2
        while i < len(segs) and segs[i][1] <= m:
            active.append(segs[i])
            i += 1
        active = [s for s in active if s[2] > m]
        by: dict = {}
        for s in active:
            by.setdefault(s[3], []).append(s[0])
        spans = []
        for xs in by.values():
            xs.sort()
            spans += list(zip(xs[::2], xs[1::2]))
        spans.sort()
        merged = []
        for a, b in spans:
            if merged and a <= merged[-1][1] + 1e-7:
                merged[-1][1] = max(merged[-1][1], b)
            else:
                merged.append([a, b])
        if clip:
            merged = [[max(a, clip[0]), min(b, clip[2])] for a, b in merged if b > clip[0] and a < clip[2]]
        now = {}
        for a, b in merged:                           # 和下面一条同样宽的，接着往上长
            now[(a, b)] = live.pop((a, b), y0)
        out += [(a, y, b, y0) for (a, b), y in live.items()]
        live = now
    out += [(a, y, b, ys[-1]) for (a, b), y in live.items()] if ys else []
    return out


def cut(rects, polys) -> tuple[list, list]:
    """把长方形分成落在 polys 里面的和外面的两堆（按中心点判断：标准单元里扩散区不会跨着阱的边界）。"""
    u = union(polys)
    inside, outside = [], []
    for r in rects:
        cx, cy = (r[0] + r[2]) / 2, (r[1] + r[3]) / 2
        (inside if any(a <= cx <= c and b <= cy <= d for a, b, c, d in u) else outside).append(r)
    return inside, outside


def minus(rects, holes) -> list:
    """一堆长方形减去另一堆，剩下的切成长方形。"""
    out = []
    for r in rects:
        near = [h for h in holes if h[0] < r[2] - 1e-7 and h[2] > r[0] + 1e-7 and h[1] < r[3] - 1e-7 and h[3] > r[1] + 1e-7]
        out += _minus(r, near) if near else [tuple(r)]
    return out


def _minus(big, holes) -> list:
    """一个长方形减去一些长方形，剩下的切成长方形。"""
    x0, y0, x1, y1 = big
    ys = sorted({y0, y1, *[min(max(v, y0), y1) for h in holes for v in (h[1], h[3])]})
    out, live = [], {}
    for a, b in zip(ys, ys[1:]):
        if b - a < 1e-7:
            continue
        m = (a + b) / 2
        cuts = sorted((h[0], h[2]) for h in holes if h[1] < m < h[3])
        x, free = x0, []
        for p, q in cuts:
            if p > x + 1e-7:
                free.append((x, min(p, x1)))
            x = max(x, q)
        if x < x1 - 1e-7:
            free.append((x, x1))
        now = {f: live.pop(f, a) for f in free}
        out += [(p, y, q, a) for (p, q), y in live.items()]
        live = now
    return out + [(p, y, q, y1) for (p, q), y in live.items()]


def outline(rects) -> list[tuple[list, list]]:
    """一堆互不重叠的长方形 → [(外圈, [洞…])]：连成一片的只描一圈边，拉起来就没有拼缝。"""
    xs, ys = sorted({round(v, 5) for r in rects for v in (r[0], r[2])}), sorted({round(v, 5) for r in rects for v in (r[1], r[3])})
    ix, iy = {v: i for i, v in enumerate(xs)}, {v: i for i, v in enumerate(ys)}
    full = {(i, j) for r in rects for i in range(ix[round(r[0], 5)], ix[round(r[2], 5)]) for j in range(iy[round(r[1], 5)], iy[round(r[3], 5)])}
    go: dict = {}                                    # 每个格点出发的边，实心的一侧总在左手边
    for i, j in full:
        for a, b, other in (((i, j), (i + 1, j), (i, j - 1)), ((i + 1, j), (i + 1, j + 1), (i + 1, j)), ((i + 1, j + 1), (i, j + 1), (i, j + 1)), ((i, j + 1), (i, j), (i - 1, j))):
            if other not in full:
                go.setdefault(a, []).append(b)
    loops = []
    while go:
        a = next(iter(go))
        loop, p, d = [a], a, None
        while True:
            outs = go[p]
            if d and len(outs) > 1:                   # 两块只碰着一个角：总是往左转，把它们分开
                outs.sort(key=lambda q: -(d[0] * (q[1] - p[1]) - d[1] * (q[0] - p[0])))
            q = outs.pop(0)
            if not outs:
                del go[p]
            d = (q[0] - p[0], q[1] - p[1])
            p = q
            if p == a:
                break
            loop.append(p)
        n = len(loop)
        pts = [loop[k] for k in range(n) if (loop[k][0] - loop[k - 1][0]) * (loop[(k + 1) % n][1] - loop[k][1]) != (loop[k][1] - loop[k - 1][1]) * (loop[(k + 1) % n][0] - loop[k][0])]
        loops.append([(xs[i], ys[j]) for i, j in pts])

    def area(p):
        return sum(x0 * y1 - x1 * y0 for (x0, y0), (x1, y1) in zip(p, p[1:] + p[:1])) / 2

    def inside(q, p):
        hit = False
        for (x0, y0), (x1, y1) in zip(p, p[1:] + p[:1]):
            if (y0 > q[1]) != (y1 > q[1]) and q[0] < x0 + (q[1] - y0) / (y1 - y0) * (x1 - x0):
                hit = not hit
        return hit
    outer = [(p, []) for p in loops if area(p) > 0]
    for h in (p for p in loops if area(p) < 0):
        home = [o for o in outer if inside((h[0][0] + 1e-6, h[0][1] + 1e-6), o[0]) or inside((h[0][0] - 1e-6, h[0][1] - 1e-6), o[0])]
        min(home, key=lambda o: area(o[0]))[1].append(h)
    return outer


def active(sh: dict, frame) -> dict[str, list]:
    """有源区分成几堆长方形。all：全部；nd pd：N、P 型的源极和漏极（栅极下面的那一段不算，那里没有打进杂质）；nt pt：接 N 阱、接衬底的有源区。"""
    gate = union([p for p in sh.get(STACK["poly"][0], []) if straight(p)], frame)
    d, t = union(sh.get(DIFF, []), frame), union(sh.get(TAP, []), frame)
    pd, nd = cut(minus(d, gate), sh.get(NWELL, []))
    nt, pt = cut(t, sh.get(NWELL, []))
    return {"all": union(sh.get(DIFF, []) + sh.get(TAP, []), frame), "nd": nd, "pd": pd, "nt": nt, "pt": pt}


# ───────── 一层一层搭 ─────────
def silicon(s, sh: dict, frame, *, base: float = 0.9, wells: bool = True, doped: bool = True, until: int | None = None) -> None:
    """硅片、N 阱、隔离沟、源极和漏极。base：画多厚（真的硅片有几百微米）；doped=False：源极和漏极还没有打进杂质。until：到第几步为止。"""
    x0, y0, x1, y1 = frame
    nw = union(sh.get(NWELL, []), frame) if wells else []
    act = active(sh, frame)
    bottom = -min(base, WELL)
    with s.group("sub", "硅片"):
        if base > WELL:
            s.box("psub", (x0, y0, -base), (x1, y1, bottom), bevel=0, until=until)
        s.boxes("psub", [(a, b, bottom, c, d, -STI) for a, b, c, d in minus([frame], nw)], bevel=0, until=until)
        s.boxes("nwell", [(a, b, bottom, c, d, -STI) for a, b, c, d in nw], bevel=0, until=until)
        top = -JUNCTION if doped else 0.0             # 有源区里：源极、漏极下面，和栅极下面整个，都还是原来的硅
        sd = act["nd"] + act["pd"] + act["nt"] + act["pt"]
        rest = minus(act["all"], sd)
        for rs, hi in ((sd, top), (rest, 0.0)):
            p, n = cut(rs, sh.get(NWELL, [])) if wells else ([], rs)
            s.boxes("nwell", [(a, b, -STI, c, d, hi) for a, b, c, d in p], bevel=0, until=until)
            s.boxes("psub", [(a, b, -STI, c, d, hi) for a, b, c, d in n], bevel=0, until=until)
    with s.group("sti", "隔离沟"):                      # 有源区以外的地方是氧化物
        s.boxes("sti", [(a, b, -STI, c, d, 0) for a, b, c, d in minus([frame], act["all"])], bevel=0, until=until)
    if doped:
        with s.group("diff", "源极和漏极"):
            for mat, rs in (("ndiff", act["nd"] + act["nt"]), ("pdiff", act["pd"] + act["pt"])):
                s.boxes(mat, [(a, b, -JUNCTION, c, d, 0.0) for a, b, c, d in rs], bevel=0, until=until)


def solid(s, mat: str, polys, frame, lo: float, hi: float, *, bevel: float | None = 0.012, until: int | None = None) -> None:
    """一层图形拉成立体。图形少的时候每一片描出外圈、整片拉高，棱是圆的，没有拼缝；图形多的时候切成长方体，一个只占六个数。带斜边的原样拉高。"""
    rs = union([p for p in polys if straight(p)], frame)
    if len(rs) < 200:
        plain = []
        for pts, holes in outline(rs):
            if len(pts) == 4 and not holes:
                plain.append((min(p[0] for p in pts), min(p[1] for p in pts), lo, max(p[0] for p in pts), max(p[1] for p in pts), hi))
            else:
                s.prism(mat, pts, lo, hi, holes=holes, bevel=bevel, until=until)
        s.boxes(mat, plain, bevel=bevel, until=until)
    else:
        s.boxes(mat, [(a, b, lo, c, d, hi) for a, b, c, d in rs], bevel=0, until=until)
    for p in polys:
        if not straight(p):
            s.prism(mat, p, lo, hi, bevel=bevel, until=until)


def gate(s, sh: dict, frame, *, lift: float = 1.0, bevel: float | None = 0.012, until: int | None = None) -> None:
    key, lo, hi = STACK["poly"]
    with s.group("poly", TITLE["poly"], lift=lift):
        solid(s, "poly", sh.get(key, []), frame, lo, hi, bevel=bevel, until=until)


def metal(s, sh: dict, name: str, frame, *, lift: float = 1.0, bevel: float | None = 0.012, until: int | None = None) -> None:
    """一层导体，连同把它接到下面一层的孔。lift：爆炸图里每层升多高（第 k 层升 k 倍）。"""
    hole = BELOW[name]
    with s.group(name, TITLE[name], lift=(ORDER.index(name) + 1) * lift):
        key, lo, hi = STACK[hole]
        rs = union(sh.get(key, []), frame)
        if name == "li1":                             # 打在多晶硅上的接触孔从多晶硅顶上开始
            on, off = cut(rs, [p for p in sh.get(STACK["poly"][0], []) if straight(p)])
            s.boxes("licon", [(a, b, STACK["poly"][2], c, d, hi) for a, b, c, d in on], bevel=bevel if len(on) < 400 else 0, until=until)
            rs = off
        s.boxes(MAT[hole], [(a, b, lo, c, d, hi) for a, b, c, d in rs], bevel=bevel if len(rs) < 400 else 0, until=until)
        key, lo, hi = STACK[name]
        solid(s, name, sh.get(key, []), frame, lo, hi, bevel=bevel, until=until)


def build(s, sh: dict, frame, *, upto: str = "met5", base: float = 0.9, bevel: float | None = 0.012, lift: float = 1.0, wells: bool = True) -> None:
    """按真实高度把一块版图一次搭起来。frame = (x0, y0, x1, y1) 是硅片的边；upto：搭到哪一层；lift：爆炸图里每层升多高。"""
    silicon(s, sh, frame, base=base, wells=wells)
    gate(s, sh, frame, lift=lift, bevel=bevel)
    for n in ORDER[1:ORDER.index(upto) + 1]:
        if sh.get(STACK[n][0]):
            metal(s, sh, n, frame, lift=lift, bevel=bevel)

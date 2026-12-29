#!/usr/bin/env python3
"""把布完线的版图画成书里的图（pics/*.svg）。坐标和连线都从 build/pnr/<名字>/out.def 里读，不是示意图。

    python3 pictures.py adder 版图 版图 …       加法器：每个单元一块，按它算第几位上色，最长的五根线描出来
    python3 pictures.py regs 版图 版图 … [scale=1.25]   寄存器堆：同一个比例并排放，按用途上色；scale 是一微米画几个像素
    python3 pictures.py line 版图 版图          寄存器堆：同一根选择线、同一位的单元，在两种摆法里各在哪里
    python3 pictures.py zoom 版图               寄存器堆里的两行、四位，连同布好的金属线
"""
from __future__ import annotations

import re
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[2]
sys.path[:0] = [str(HERE.parent / "lib"), str(ROOT / "tools"), str(HERE)]
import cellnet as C  # noqa: E402
import look  # noqa: E402
import place as P  # noqa: E402
from gds_draw import BG, LAYER_COLOR, Plane, Sheet, View, compose, png_bytes, ramp  # noqa: E402
from gds_pics import seg_rect  # noqa: E402
from gds_read import read_lef  # noqa: E402
from pnr import EDGE, EX, ROW, SITE, pdk  # noqa: E402

PICS = HERE / "pics"
INK, DIM = "#e6ebf2", "#9aa7b8"
BITS = ["#3d6fd6", "#2fa8a0", "#e0b13c", "#e0567a"]                    # 第 0 位 → 最高位


def save(s: Sheet, name: str) -> None:
    PICS.mkdir(exist_ok=True)
    print(f"pics/{name}.svg：{s.save(PICS / f'{name}.svg'):,} 字节")


def adder(names: list[str], title: list[str], out: str) -> None:
    ls = [look.Layout(n) for n in names]
    S = 900 / max(x.w for x in ls)
    H = sum(x.h * S + 62 for x in ls) + 34
    s, y = Sheet(960, H, title="同一份网表的几种摆法"), 44
    for x, t in zip(ls, title):
        m = C.read(x.dir / "out.v", re.search(r"^link_design (\S+)", (x.dir / "run.tcl").read_text(encoding="utf-8"), re.M)[1])
        b = P.Block(m | {"top": "x"}, x.rows, x.sites)
        hi, _, n = b.bits_levels()
        v = View((0, 0, x.w, x.h), x.w * S, ox=30, oy=y)
        k = x.summary()
        s.text(30, y - 12, t, 15, INK, bold=True)
        s.text(30 + x.w * S, y - 12, f"连线 {k['real']:,.0f} µm，最长的 5% 占 {100 * k['top5']:.0f}%", 14, DIM, "end")
        s.rect(*v.rect((0, 0, x.w, x.h)), fill="#1a222d")
        for i in x.cells.values():
            x0, y0, x1, y1 = v.rect(x.box(i))
            s.rect(x0 + 0.4, y0 + 0.5, x1 - 0.4, y1 - 0.5, fill=ramp(BITS, hi.get(i.name, 0) / max(1, n - 1)), op=0.92)
        for net in sorted(x.d.nets.values(), key=x.half, reverse=True)[:5]:      # 半周长最长的五根：从每只脚连到重心
            xy = x.ends(net)
            cx, cy = sum(a for a, _ in xy) / len(xy), sum(b for _, b in xy) / len(xy)
            s.path("".join(f"M{v.x(a):.1f} {v.y(b):.1f}L{v.x(cx):.1f} {v.y(cy):.1f}" for a, b in xy), "#ffffff", 1.1, 0.75)
        y += x.h * S + 62
    for k in range(32):
        s.rect(30 + 9 * k, H - 30, 39 + 9 * k, H - 18, fill=ramp(BITS, k / 31))
    s.text(330, H - 19, "第 0 位 → 第 31 位；白线：最长的五根线，连着它的每一只脚", 13.5, DIM)
    save(s, out)


# 用途 → 颜色。工具做的版图里，单元的名字没有意义，只能按它是哪一种来分
ROLES = [("bit", "#338ced", "存储"), ("read", "#e76624", "读口"), ("last", "#e0b13c", "读口的最后一级"), ("sel", "#9887ef", "读地址译码、选择线"), ("wr", "#e24d8b", "写地址译码、写脉冲"), ("data", "#00a888", "写数据的驱动、延迟"), ("other", "#77869a", "别的逻辑、缓冲"), ("tap", "#4a5869", "阱接触")]


def role(i) -> str:
    c, t = i.cell.split("__")[1], re.split(r"[_\[]", i.name)[0]
    if c.startswith(("df", "edf", "dl")) and not c.startswith("dly"):
        return "bit"
    own = {"q": "bit", "n": "bit", "r1": "read", "r2": "read", "r3": "last", "out": "last", "wl": "sel", "ran": "sel", "rat": "sel", "rhi": "sel", "rlo": "sel", "g": "wr", "grp": "wr", "whn": "wr", "wlo": "wr", "wan": "wr", "wat": "wr", "d": "data", "dn": "data", "din": "data"}
    if re.fullmatch(r"(q|n)_w\d+_b\d+|(r1|r2|r3|out|wl|g|grp|whn|wlo|rhi|rlo|ran|rat|wan|wat|d|dn|din)(_[wbpk]\d+)*", i.name):
        return own[t]
    if re.search(r"\.u_[nq]$|u_[nq]\b", i.name):
        return "bit"
    return "other"


def regs(names: list[str], title: list[str], out: str, scale: float = 9.0) -> None:
    """并排（或者上下）放，同一个比例。每个版图先画成光栅，免得一张图里有上万个方块。"""
    ls = [look.Layout(n) for n in names]
    S = min(900 / max(x.w for x in ls), 3.6, scale)
    rows, cur, wide = [], [], 0
    for x, t in zip(ls, title):                                        # 一行放得下几个就放几个
        if cur and wide + x.w * S + 30 > 910:
            rows.append(cur)
            cur, wide = [], 0
        cur.append((x, t))
        wide += x.w * S + 30
    rows.append(cur)
    H = sum(max(x.h for x, _ in r) * S + 58 for r in rows) + 84
    s, y = Sheet(960, H, title="几种寄存器堆，同一个比例"), 40
    for r in rows:
        ox = 30
        for x, t in r:
            k = 2.0                                                    # 光栅比显示细一倍
            v = View((0, 0, x.w, x.h), x.w * S * k)
            pl = {n: Plane(int(v.w) + 1, int(v.h) + 1) for n, _, _ in ROLES}
            for i in [*x.cells.values(), *x.taps]:
                x0, y0, x1, y1 = v.rect(x.box(i))
                pl["tap" if i in x.taps else role(i)].rect(x0 + 0.5, y0 + 0.5, x1 - 0.5, y1 - 0.5)
            idx, pal = compose([(pl[n], c, 0.95) for n, c, _ in ROLES], bg="#1a222d", levels=2)
            s.image(png_bytes(int(v.w) + 1, int(v.h) + 1, idx, pal), ox, y, x.w * S, x.h * S)
            s.text(ox, y - 11, t, 14, INK, bold=True)
            s.text(ox, y + x.h * S + 17, f"{x.w:.0f} × {x.h:.0f} µm = {x.w * x.h:,.0f} µm²", 13, DIM)
            ox += x.w * S + 30
        y += max(x.h for x, _ in r) * S + 58
    y -= 10
    for k, (_, c, zh) in enumerate(ROLES):
        x, yy = 30 + (k % 4) * 225, y + (k // 4) * 24
        s.rect(x, yy, x + 13, yy + 13, fill=c)
        s.text(x + 20, yy + 11.5, zh, 13.5)
    save(s, out)


def line(names: list[str], title: list[str], out: str, net="wl_w14_p0", bit=15) -> None:
    """一根选择线（布好的金属）、它接的每一只脚、一位的全部单元。网表要是 rf.py 的，名字才对得上。"""
    ls = [look.Layout(n) for n in names]
    S = 900 / max(x.w for x in ls)
    H = sum(x.h * S + 52 for x in ls) + 50
    s, y = Sheet(960, H, title="一根选择线，一位"), 40
    for x, t in zip(ls, title):
        n = next(n for n in x.d.nets.values() if any(i == net and q in ("X", "Y") for i, q in n.pins))
        xy, real = x.ends(n), x.real()[n.name]
        half = max(a for a, _ in xy) - min(a for a, _ in xy) + max(b for _, b in xy) - min(b for _, b in xy)
        v = View((0, 0, x.w, x.h), x.w * S, ox=30, oy=y)
        s.text(30, y - 12, t, 15, INK, bold=True)
        s.text(930, y - 12, f"这根选择线接 {len(xy) - 1} 个门：半周长 {half:.0f} µm，布完线 {real:.0f} µm", 14, DIM, "end")
        fine = View((0, 0, x.w, x.h), x.w * S * 2)
        pl = [Plane(int(fine.w) + 1, int(fine.h) + 1) for _ in range(2)]
        for i in x.cells.values():
            own = bool(re.fullmatch(rf"(q|n|r1|r2|r3|out)(_w\d+)?_b{bit}(_p\d)?(_k\d+)?", i.name))
            x0, y0, x1, y1 = fine.rect(x.box(i))
            pl[own].rect(x0 + 0.5, y0 + 0.5, x1 - 0.5, y1 - 0.5)
        idx, pal = compose([(pl[0], "#2f3b4a", 1.0), (pl[1], "#338ced", 1.0)], bg="#1a222d", levels=2)
        s.image(png_bytes(int(fine.w) + 1, int(fine.h) + 1, idx, pal), 30, y, x.w * S, x.h * S)
        lef = read_lef(next((pdk() / "libs.ref/sky130_fd_sc_hd/techlef").glob("*__nom.tlef")))
        for g in n.segs:
            if not g.via:
                a = seg_rect(x.d, lef, g)
                x0, y0, x1, y1 = v.rect((a[0] - EX, a[1] - EDGE, a[2] - EX, a[3] - EDGE))
                cx, cy = (x0 + x1) / 2, (y0 + y1) / 2
                w, h = max(x1 - x0, 2.2), max(y1 - y0, 2.2)
                s.rect(cx - w / 2, cy - h / 2, cx + w / 2, cy + h / 2, fill="#e76624")
        for a, b in xy:
            cx, cy = v.x(a), v.y(b)
            s.rect(cx - 2.4, cy - 2.4, cx + 2.4, cy + 2.4, fill="#ffffff")
        y += x.h * S + 52
    for k, (c, zh) in enumerate((("#338ced", f"第 {bit} 位的全部单元：31 个字的存储，两个读口"), ("#e76624", "x14 的一根选择线"), ("#ffffff", "它接的脚"))):
        a = 30 + (0, 390, 570)[k]
        s.rect(a, H - 30, a + 13, H - 17, fill=c)
        s.text(a + 20, H - 18.5, zh, 13.5)
    save(s, out)


def zoom(name: str, out: str, rows=(26, 28), bits=4) -> None:
    x = look.Layout(name)
    left = min(x.box(i)[0] for n, i in x.cells.items() if re.fullmatch(r"q_w\d+_b31", n))
    y0, y1 = rows[0] * ROW, rows[1] * ROW
    v = View((left - 0.6, y0 - 0.5, left + (13 * bits + 5) * SITE + 0.6, y1 + 0.5), 900, ox=30, oy=46)
    H = v.h + 46 + 74
    s = Sheet(960, H, title="两行、四位，连同金属线")
    s.text(30, 30, "从布完线的版图里剪出来的一小块：两个字，第 31 – 28 位", 15, INK, bold=True)
    s.add(f'<defs><clipPath id="z"><rect x="30" y="46" width="900" height="{v.h:.1f}"/></clipPath></defs><g clip-path="url(#z)">')
    words = []
    for i in x.cells.values():
        b = x.box(i)
        if b[2] > v.box[0] and b[0] < v.box[2] and b[3] > y0 - 1 and b[1] < y1 + 1:
            c = dict((n, c) for n, c, _ in ROLES)[role(i)]
            r = v.rect(b)
            s.rect(r[0] + 1, r[1] + 1, r[2] - 1, r[3] - 1, fill=c, op=0.20, stroke=c, sw=1.2)
            t = {"q": "q", "n": "n", "r1": "口", "r2": "合"}.get(i.name.split("_")[0], "")
            if t and y0 - 0.1 < b[1] < y1 - 0.1 and b[0] > v.box[0] and b[2] < v.box[2]:
                w, bit = (re.search(p, i.name) for p in (r"_w(\d+)", r"_b(\d+)"))
                words.append(((r[0] + r[2]) / 2, (r[1] + r[3]) / 2 + 4, f"{t} x{w[1]}[{bit[1]}]" if w else f"{t}{int(re.search(r'_p(.)', i.name)[1]) + 1} [{bit[1]}]"))
    lef = read_lef(next((pdk() / "libs.ref/sky130_fd_sc_hd/techlef").glob("*__nom.tlef")))
    for ly in ("met1", "met2", "met3", "met4"):
        for n in x.d.nets.values():
            for g in n.segs:
                if g.layer == ly and not g.via:
                    a = seg_rect(x.d, lef, g)
                    a = (a[0] - EX, a[1] - EDGE, a[2] - EX, a[3] - EDGE)
                    if a[2] > v.box[0] and a[0] < v.box[2] and a[3] > v.box[1] and a[1] < v.box[3]:
                        s.rect(*v.rect(a), fill=LAYER_COLOR[ly], op=0.62, tip=n.name)
    for a, b, t in words:                                              # 字写在金属上面，不然看不清
        s.text(a, b, t, 11.5, INK, "middle", halo=True)
    s.add("</g>")
    for k, (ly, zh) in enumerate((("met1", "第 1 层金属"), ("met2", "第 2 层"), ("met3", "第 3 层"), ("met4", "第 4 层"))):
        s.rect(30 + 130 * k, H - 58, 43 + 130 * k, H - 45, fill=LAYER_COLOR[ly])
        s.text(50 + 130 * k, H - 46.5, zh, 13.5)
    s.text(30, H - 18, "q、n：一位存储的两个门；口：读口的第一级，一个门管上下两行的两个字；合：把八个字的四个结果并起来", 13.5, DIM)
    s.scalebar(v, 2, x=850, y=H - 46)
    save(s, out)


if __name__ == "__main__":
    what, names = sys.argv[1], [a for a in sys.argv[2:] if "=" not in a]
    opt = dict(a.split("=", 1) for a in sys.argv[2:] if "=" in a)
    title = opt.get("title", ";".join(names)).split(";")
    if what == "zoom":
        zoom(names[0], opt.get("out", "zoom"))
    else:
        more = {"scale": float(opt["scale"])} if "scale" in opt else {}
        {"adder": adder, "regs": regs, "line": line}[what](names, title, opt.get("out", what), **more)

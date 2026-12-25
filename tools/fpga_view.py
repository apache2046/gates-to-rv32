#!/usr/bin/env python3
"""把 nextpnr 的布局结果画成一张平面图：每个用掉的格子一小块，按模块上色。

    python3 tools/fpga_view.py up5k build/placed.json -o build/floor.svg                    自动按最外层的实例名分组
    python3 tools/fpga_view.py up5k build/placed.json -o x.svg -g "串口=u_uart" -g "定时器=u_clint|mtime"
    python3 tools/fpga_view.py --sites up5k                                                 从 nextpnr 自己的数据库里取出芯片的平面图

placed.json 是 nextpnr 加 --write 写出来的网表，里面每个单元都带着它住在哪一格（NEXTPNR_BEL）。
芯片：hx1k  up5k（iCE40）· ecp5-25（ECP5 LFE5U-25F）· gw1n-9（Tang Nano 9K）· gw2a-18（Tang Nano 20K）。平面图存在 fpga/chips/。
"""
from __future__ import annotations

import argparse
import json
import os
import re
import subprocess
import sys
import tempfile
from collections import Counter
from html import escape
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from env import ROOT, tool_env  # noqa: E402

MAPS = ROOT / "fpga" / "chips"
# 每种芯片：怎样叫 nextpnr 用它，块 RAM、乘法块各占几格（宽, 高）
CHIPS = {
    "hx1k": (["nextpnr-ice40", "--hx1k", "--package", "tq144", "--pcf-allow-unconstrained"], (1, 2), (1, 4)),
    "up5k": (["nextpnr-ice40", "--up5k", "--package", "sg48", "--pcf-allow-unconstrained"], (1, 2), (1, 4)),
    "ecp5-25": (["nextpnr-ecp5", "--25k", "--package", "CABGA381", "--lpf-allow-unconstrained"], (2, 1), (8, 1)),
    "gw1n-9": (["nextpnr-himbaechel", "--device", "GW1NR-LV9QN88PC6/I5", "--vopt", "family=GW1N-9C"], (3, 1), (9, 1)),
    "gw2a-18": (["nextpnr-himbaechel", "--device", "GW2AR-LV18QN88C8/I7", "--vopt", "family=GW2A-18C"], (3, 1), (9, 1)),
}
KIND = [("R", ("ICESTORM_RAM", "DP16KD", "BSRAM")), ("S", ("ICESTORM_SPRAM",)), ("D", ("ICESTORM_DSP", "MULT18X18D", "ALU54B", "DSP")),
        ("L", ("ICESTORM_LC", "TRELLIS_COMB", "LUT4")), ("P", ("ICESTORM_PLL", "EHXPLLL", "rPLL")), ("I", ("SB_IO", "TRELLIS_IO", "IOB"))]
DUMP = '''
import os
with open(os.environ["SITES_OUT"], "w") as f:
    for b in ctx.getBels():
        p = ctx.getBelLocation(b)
        f.write(f"{ctx.getBelType(b)} {p.x} {p.y}\\n")
'''


def make_map(chip: str) -> dict:
    """让 nextpnr 列出这块芯片上的全部位置，归成一张字符图：一格一个字母。"""
    with tempfile.TemporaryDirectory() as d:
        t = Path(d)
        (t / "dump.py").write_text(DUMP, encoding="utf-8")
        (t / "empty.json").write_text('{"modules": {"top": {"attributes": {"top": "1"}, "ports": {}, "cells": {}, "netnames": {}}}}')
        p = subprocess.run([*CHIPS[chip][0], "--json", str(t / "empty.json"), "--run", str(t / "dump.py")],
                           env={**tool_env(), "SITES_OUT": str(t / "sites.txt")}, stdout=subprocess.PIPE, stderr=subprocess.STDOUT, text=True)
        if not (t / "sites.txt").exists():
            sys.exit(f"nextpnr 没有给出平面图：\n{p.stdout[-2000:]}")
        sites = [ln.split() for ln in (t / "sites.txt").read_text().splitlines()]
    count, at = Counter(), {}
    for kind, x, y in sites:
        count[kind] += 1
        at.setdefault((int(x), int(y)), set()).add(kind)
    w, h = max(x for x, _ in at) + 1, max(y for _, y in at) + 1
    rows = ["".join(next((c for c, ks in KIND if at.get((x, y), set()) & set(ks)), "o" if (x, y) in at else " ") for x in range(w)) for y in range(h)]
    return {"chip": chip, "w": w, "h": h, "rows": rows, "count": dict(sorted(count.items(), key=lambda kv: -kv[1]))}


def load_map(chip: str) -> dict:
    return json.loads((MAPS / f"{chip}.json").read_text(encoding="utf-8"))


# ───────────────────────── 布局结果 ─────────────────────────
def cells(placed: Path) -> list[dict]:
    """[{name, type, x, y, z, half}]：z 是格子里第几个，half 说明用的是查找表（l）、触发器（f）还是整格（*）。"""
    d = json.loads(Path(placed).read_text(encoding="utf-8"))
    top = max(d["modules"].values(), key=lambda m: len(m["cells"]))
    out = []
    for name, c in top["cells"].items():
        bel = c["attributes"].get("NEXTPNR_BEL", "")
        m = re.match(r"X(\d+)/?Y(\d+)/(.*)$", bel)
        if not m:
            continue
        x, y, rest, t = int(m[1]), int(m[2]), m[3], c["type"]
        rec = {"name": name.lstrip("\\"), "type": t, "x": x, "y": y, "z": 0, "half": "*"}
        if t == "ICESTORM_LC":
            rec["z"] = int(rest[2:])
            p = c["parameters"]
            ff = int(str(p.get("DFF_ENABLE", "0")), 2) != 0
            rec["half"] = "b" if ff else "l"                          # 有触发器的格子，查找表多半也用上了
        elif t in ("TRELLIS_COMB", "TRELLIS_FF"):
            k = re.match(r"SLICE([A-D])\.(?:K|FF|COMB)([01])", rest)
            rec["z"], rec["half"] = "ABCD".index(k[1]) * 2 + int(k[2]), "f" if t == "TRELLIS_FF" else "l"
        elif re.match(r"(LUT|DFF|ALU)\d$", rest):
            rec["z"], rec["half"] = int(rest[-1]), "f" if rest.startswith("DFF") else "l"
        elif rest.startswith("MUX") or t == "TRELLIS_RAMW":
            continue                                                  # 拼大函数用的选择器、小 RAM 的写口：不单独占地方
        out.append(rec)
    return out


def group_of(name: str, groups: list[tuple[str, str]]) -> int:
    for i, (_, rx) in enumerate(groups):
        if re.search(rx, name):
            return i
    return -1


def auto_groups(cs: list[dict], n: int = 5) -> list[tuple[str, str]]:
    """名字里第一个点之前是最外层的实例名；取格子最多的几个。"""
    c = Counter(m[1] for r in cs if (m := re.match(r"(\w+)[.]", r["name"])))
    return [(k, rf"^{k}\.") for k, _ in c.most_common(n)]


# ───────────────────────── 画图 ─────────────────────────
def draw(chip: str, cs: list[dict] | None = None, groups: list[tuple[str, str]] | None = None, *, px: float = 12, title: str = "", route=None,
         names: bool = False) -> str:
    """返回一段 SVG，颜色用网页样式里的类。route = [(x, y), …]：在图上画一条折线（关键路径）。names=True：把各种硬块的名字写在图上。"""
    mp = load_map(chip)
    w, h, rows = mp["w"], mp["h"], mp["rows"]
    _, (rw, rh), (dw, dh) = CHIPS[chip]
    top = 24 if title else 4
    W, H = w * px + 8, h * px + top + 6
    X = lambda x: 4 + x * px                                          # noqa: E731
    flip = chip in ("hx1k", "up5k")                                   # iCE40 的第 0 行在下面，另外两家在上面
    Y = lambda y: top + ((h - 1 - y) if flip else y) * px             # noqa: E731
    o = [f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 {W:g} {H:g}" width="{W:g}" height="{H:g}" role="img" aria-label="{escape(title or chip)}">']
    if title:
        o.append(f'<text class="c-title" x="4" y="15">{escape(title)}</text>')
    o.append(f'<rect x="4" y="{top}" width="{w * px:g}" height="{h * px:g}" rx="6" class="f-paper" stroke-width="1"/>')

    def block(x, y, bw, bh, cls):
        y0 = Y(y + bh - 1) if flip else Y(y)
        o.append(f'<rect x="{X(x) + .8:.1f}" y="{y0 + .8:.1f}" width="{bw * px - 1.6:.1f}" height="{bh * px - 1.6:.1f}" rx="{min(2.5, px / 5):.1f}" class="{cls}" stroke-width=".8"/>')
    # 底色：逻辑块连成片，用细网格表示；硬块一块一个框
    net, dsp_done = [], set()
    for y, row in enumerate(rows):
        for m in re.finditer(r"L+", row):
            a, b = m.span()
            net.append(f"M{X(a):.1f},{Y(y):.1f}h{(b - a) * px:.1f}v{px:g}h{-(b - a) * px:.1f}z")
        for x, c in enumerate(row):
            if c == "R":
                block(x, y, rw, rh, "f-mem")
            elif c == "D" and not any((x - k, y) in dsp_done for k in range(dw)):
                dsp_done.add((x, y))
                block(x, y, dw, dh, "f-ctl")
            elif c == "S":
                block(x, y, 1, 1, "f-seq")
            elif c == "P":
                block(x, y, 1, 1, "f-hot")
            elif c in "I":
                block(x, y, 1, 1, "f-io")
    o.append(f'<path d="{"".join(net)}" class="b-paper"/>')
    grid = "".join(f"M{X(x):.1f},{top}v{h * px:g}" for x in range(1, w)) + "".join(f"M4,{top + y * px:.1f}h{w * px:g}" for y in range(1, h))
    o.append(f'<path d="{grid}" class="s-line" fill="none" stroke-width=".4" opacity=".7"/>')
    # 用掉的格子：每组一条路径，同一格里上下相邻的几个合成一块
    cs = cs or []
    if cs:
        groups = groups if groups is not None else auto_groups(cs)
        path: dict[int, list[str]] = {}
        slot: dict[tuple, int] = {}
        for r in cs:
            g = group_of(r["name"], groups)
            if r["half"] == "*":
                continue
            for half in ("l", "f") if r["half"] == "b" else (r["half"],):
                slot[r["x"], r["y"], half, r["z"]] = g
        for (x, y, half, z), g in sorted(slot.items()):
            if slot.get((x, y, half, z - 1)) == g:
                continue
            n = 1
            while slot.get((x, y, half, z + n)) == g:
                n += 1
            sx, sy, sw = X(x) + (.4 if half == "l" else px / 2 + .1), Y(y) + px * z / 8, px / 2 - .5
            path.setdefault(g, []).append(f"M{sx:.1f},{sy:.1f}h{sw:.1f}v{px * n / 8:.1f}h{-sw:.1f}z")
        for g in sorted(path):
            o.append(f'<path d="{"".join(path[g])}" class="{"b-io" if g < 0 else f"c-f{g + 1}"}"{" opacity=" + chr(34) + ".75" + chr(34) if g < 0 else ""}/>')
        for r in cs:                                                   # 硬块：用掉的涂实
            if r["half"] == "*" and re.search(r"RAM|DP16K|PDPW|BSRAM|SDP|DPB|SP$|SPX|ROM|MAC|MULT|DSP|PLL", r["type"]) and rows[r["y"]][r["x"]] in "RDSP":
                k = rows[r["y"]][r["x"]]
                bw, bh = {"R": (rw, rh), "D": (1 if chip == "ecp5-25" else dw, dh)}.get(k, (1, 1))
                g = group_of(r["name"], groups)
                block(r["x"], r["y"], bw, bh, {"R": "b-mem", "D": "b-ctl", "S": "b-seq", "P": "b-hot"}[k] if g < 0 else f"c-f{g + 1}")
    if route:
        pts = [(X(x) + px / 2, Y(y) + px / 2) for x, y in route]
        o.append('<path d="M' + " L".join(f"{a:.1f},{b:.1f}" for a, b in pts) + '" class="s-hot" fill="none" stroke-width="2.2" stroke-linejoin="round" opacity=".9"/>')
        o += [f'<circle cx="{a:.1f}" cy="{b:.1f}" r="{3.4 if i not in (0, len(pts) - 1) else 5}" class="b-hot"/>' for i, (a, b) in enumerate(pts)]
    return "".join(o) + "</svg>"


def usage(cs: list[dict], groups: list[tuple[str, str]]) -> list[tuple[str, int, int, int]]:
    """每组用了几个查找表位置、几只触发器、几个硬块；最后一行是没有归到任何组的。"""
    t = {i: [0, 0, 0] for i in range(-1, len(groups))}
    for r in cs:
        g = group_of(r["name"], groups)
        t[g][0] += r["half"] in ("l", "b")
        t[g][1] += r["half"] in ("f", "b")
        t[g][2] += r["half"] == "*" and bool(re.search(r"RAM|DP16K|PDPW|BSRAM|SDP|DPB|SPX|ROM|MAC|MULT|DSP", r["type"]))
    return [(groups[i][0] if i >= 0 else "其余", *t[i]) for i in [*range(len(groups)), -1]]


STYLE = """<style>text{font:600 13px sans-serif;fill:#1d2733}.f-paper{fill:#fff;stroke:#c9d2dc}.b-paper{fill:#f7f9fb}.s-line{stroke:#c9d2dc}.f-mem{fill:#e0f5e6;stroke:#17803f}
.f-ctl{fill:#f0e8fd;stroke:#7438d8}.f-seq{fill:#fdefd8;stroke:#b25a06}.f-hot{fill:#fde6df;stroke:#c9341a}.f-io{fill:#eef1f5;stroke:#4a586b}.b-mem{fill:#17803f}.b-ctl{fill:#7438d8}
.b-seq{fill:#b25a06}.b-hot{fill:#c9341a}.b-io{fill:#4a586b}.s-hot{stroke:#c9341a}.c-f1{fill:#257de0}.c-f2{fill:#f47230}.c-f3{fill:#00b894}.c-f4{fill:#f2a600}.c-f5{fill:#ee7fac}.c-f6{fill:#008a17}</style>"""


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("chip", choices=CHIPS)
    ap.add_argument("placed", nargs="?")
    ap.add_argument("--sites", action="store_true", help="重新取一遍芯片的平面图，写进 fpga/chips/")
    ap.add_argument("-o", default="build/floor.svg")
    ap.add_argument("-g", action="append", default=[], metavar="名字=正则", help="一组模块；先写的先匹配，最多 6 组")
    ap.add_argument("--px", type=float, default=14)
    a = ap.parse_args()
    if a.sites:
        mp = make_map(a.chip)
        MAPS.mkdir(parents=True, exist_ok=True)
        (MAPS / f"{a.chip}.json").write_text(json.dumps(mp, indent=0) + "\n", encoding="utf-8")
        print(f"{a.chip}：{mp['w']} × {mp['h']} 格，" + "，".join(f"{k} {v}" for k, v in list(mp["count"].items())[:8]))
        return 0
    if not a.placed:
        ap.error("要给出 nextpnr --write 写的 JSON")
    cs = cells(Path(a.placed))
    groups = [tuple(g.split("=", 1)) for g in a.g][:6] or auto_groups(cs)
    svg = draw(a.chip, cs, groups, px=a.px)
    out = Path(a.o)
    out.parent.mkdir(parents=True, exist_ok=True)
    out.write_text(svg.replace(">", ">" + STYLE, 1), encoding="utf-8")
    for i, (name, lut, ff, hard) in enumerate(usage(cs, groups)):
        color = ["蓝", "橙", "青", "黄", "粉", "绿"][i] if i < len(groups) else "灰"
        print(f"{color}  {name:<12} 查找表 {lut:5d}  触发器 {ff:5d}  硬块 {hard:3d}")
    print(f"写到 {out}（用浏览器打开）")
    return 0


if __name__ == "__main__":
    if "SITES_OUT" in os.environ:
        sys.exit("内部错误")
    sys.exit(main())

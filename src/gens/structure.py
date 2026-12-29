"""“换一个结构”的数据图。面积和延迟来自 asic/hand/structure/data/ 和 nets/（compare.py、layout.py 写的，每次都从网表重新量），矩阵和门数当场算。"""
from __future__ import annotations

import json
import sys
from html import escape
from pathlib import Path

import runner
from genlib import chart_figure, gen, lab_module

ROOT = Path(__file__).resolve().parents[2]
HERE = "asic/hand/structure"
sys.path.insert(0, str(ROOT / "asic" / "spice"))
from xyplot import xy  # noqa: E402

sys.path.remove(str(ROOT / "asic" / "spice"))
SIDES = {"tool_old": "原来的写法，工具", "pol_old": "原来的写法，工具再打磨", "tool_new": "换了结构的 RTL，工具", "pol_new": "换了结构，再打磨"}
SHORT = {"tool_old": "原来，工具", "pol_old": "原来，打磨", "tool_new": "换过，工具", "pol_new": "换过，打磨"}          # 两张并排时图例放不下长的
TITLE = {"sbox": "S 盒", "crc8": "CRC-32，一次 8 位", "crc32": "CRC-32，一次 32 位", "mod3": "x % 3", "tick": "每 868 个周期响一次"}


def points(name: str) -> dict[str, list]:
    r = runner.run(f"python3 -B compare.py points {name}", HERE, scope=[f"{HERE}/compare.py", f"{HERE}/data/{name}.json", f"{HERE}/nets/{name}/*.v"])
    if r.rc:
        raise RuntimeError(r.out[-1500:])
    return json.loads(r.out.splitlines()[-1])


@gen("structure_front")
def front(pg, pos, kw, cap):
    """@gen structure_front sbox xmax=5000：面积对延迟，每一方只画没有被自己人比下去的点。"""
    svgs, rows = [], []
    for name in pos:
        d, say = points(name), SIDES if len(pos) == 1 else SHORT
        top = float(kw.get("xmax", 1e9))
        # 没有数据的一方也占一个位置，这样两张图里同一方是同一种颜色
        series = [(say[k], [p[0] for p in v if p[0] <= top], [p[1] for p in v if p[0] <= top], {"dots": True, "hide": not v}) for k, v in ((k, d.get(k, [])) for k in SIDES)]
        svgs.append(xy(series, title=TITLE[name], xlabel="延迟 ps", ylabel="面积 µm²", w=780 if len(pos) == 1 else 396, h=330, xname="{} ps", yname="{} µm²"))
        for k, v in d.items():
            rows += [[TITLE[name], SIDES[k], str(x), f"{y:.0f}"] for x, y in v]
    return chart_figure(pg, svgs, cap, ["电路", "哪一方", "延迟 ps", "面积 µm²"], rows, ident="structure_front_" + "_".join(pos))


def dots(rows: list[int], n: int, x0: float, y0: float, s: float, role: str) -> list[str]:
    o = [f'<rect x="{x0 - 1}" y="{y0 - 1}" width="{n * s + 2}" height="{len(rows) * s + 2}" class="f-box" rx="3"/>']
    for i, v in enumerate(rows):
        o += [f'<circle cx="{x0 + (n - 1 - k) * s + s / 2:.1f}" cy="{y0 + (len(rows) - 1 - i) * s + s / 2:.1f}" r="{s * 0.34:.1f}" class="b-{role}"/>' for k in range(n) if v >> k & 1]
    return o


@gen("structure_matrix")
def matrix(pg, pos, kw, cap):
    crc = lab_module(f"{HERE}/crc.py")
    M = crc.rows(crc.power(32))
    T, inv, tap = crc.basis(0)
    A = [(1 << i - 1 if i else 0) | (1 << 31 if tap >> i & 1 else 0) for i in range(32)]
    ones = lambda m: sum(bin(v).count("1") for v in m)                        # noqa: E731
    s, w = 9.2, 32 * 9.2
    o = ['<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 760 356" width="760" height="356" role="img" aria-label="两个 32 乘 32 的矩阵">']
    for x, m, t in ((40, M, f"原来的状态：{ones(M)} 个 1，最长的一行 {max(bin(v).count('1') for v in M)} 个"), (426, A, f"换过基的状态：{ones(A)} 个 1，最长的一行 {max(bin(v).count('1') for v in A)} 个")):
        o.append(f'<text class="c-title" x="{x}" y="18">{t}</text>')
        o += dots(m, 32, x, 30, s, "comb" if x == 40 else "mem")
        o.append(f'<text class="c-tick" x="{x + w / 2}" y="{30 + w + 20}" text-anchor="middle">现在的 32 位状态，左边是第 31 位</text>')
    o.append("</svg>")
    return chart_figure(pg, ["".join(o)], cap, ["矩阵", "1 的个数", "最长的一行"], [["M", str(ones(M)), str(max(bin(v).count("1") for v in M))], ["T⁻¹MT", str(ones(A)), str(max(bin(v).count("1") for v in A))]], ident="structure_matrix")


@gen("structure_gates")
def gates(pg, pos, kw, cap):
    """S 盒公式的样子：每个门画一格，横着是第几级，竖着堆起来；颜色分异或和与。"""
    box = lab_module(f"{HERE}/sbox.py")
    prog, _ = box.programs()[pos[0]]
    lev, kind = {f"x{i}": 0 for i in range(8)}, {}
    for op, y, *a in prog:
        lev[y] = max(lev[q] for q in a) + 1
        kind.setdefault(lev[y], []).append("and" if op == "AND" else "xor")
    depth = max(kind)
    s, x0, tall = 26, 52, max(len(v) for v in kind.values())
    w, h = x0 + depth * s + 24, 56 + tall * 13 + 44
    o = [f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 {w} {h}" width="{w}" height="{h}" role="img" aria-label="S 盒公式的每一级有几个门">',
         '<rect x="52" y="8" width="13" height="11" class="f-comb" rx="2"/><text class="c-leg" x="71" y="18">异或</text><rect x="122" y="8" width="13" height="11" class="f-ctl" rx="2"/><text class="c-leg" x="141" y="18">与</text>']
    base = h - 40
    for L in range(1, depth + 1):
        x = x0 + (L - 1) * s
        for i, k in enumerate(sorted(kind.get(L, []), reverse=True)):
            o.append(f'<rect x="{x + 2}" y="{base - (i + 1) * 13}" width="{s - 5}" height="11" class="{"f-ctl" if k == "and" else "f-comb"}" rx="2"/>')
        o.append(f'<text class="c-tick" x="{x + s / 2 - 1}" y="{base + 15}" text-anchor="middle">{L}</text>')
    o.append(f'<line class="c-axis" x1="{x0 - 4}" y1="{base + 1}" x2="{w - 14}" y2="{base + 1}"/><text class="c-tick" x="{x0 + depth * s / 2}" y="{h - 6}" text-anchor="middle">离输入第几级</text></svg>')
    n = {k: sum(v.count(k) for v in kind.values()) for k in ("xor", "and")}
    return chart_figure(pg, ["".join(o)], cap.replace("{xor}", str(n["xor"])).replace("{and}", str(n["and"])).replace("{all}", str(len(prog))).replace("{depth}", str(depth)), ["级", "异或", "与"], [[str(L), str(kind.get(L, []).count("xor")), str(kind.get(L, []).count("and"))] for L in range(1, depth + 1)], ident="structure_gates")


KIND = [("xor2 xnor2 xor3 xnor3", "comb", "异或、同或"), ("fa ha maj", "mem", "全加器"), ("dfxtp sdfxtp dfrtp", "seq", "触发器"), ("inv buf clkbuf clkinv", "io", "反相器和缓冲器"), ("fill tapvpwrvgnd decap", "none", "填充、阱接触"), ("", "ctl", "与非、或非、与或非一类")]


@gen("structure_pic")
def pic(pg, pos, kw, cap):
    """@gen structure_pic sbox：几方最好的版图，同一个比例，每个单元一个方块。"""
    f = ROOT / HERE / f"data/pic_{pos[0]}.json"
    d = json.loads(f.read_text(encoding="utf-8"))
    name = {"tool_old": "原来的写法，工具", "tool_new": "换了结构的 RTL，工具", "pol_new": "换了结构，再打磨"}
    d = {k: v for k, v in d.items() if v["rects"]}
    size = {k: (max(x + w for _, x, _, w in v["rects"]), max(y for _, _, y, _ in v["rects"]) + 2.72) for k, v in d.items()}
    z = min(9.0, (780 - 40 * (len(d) - 1)) / sum(w for w, _ in size.values()))
    H = max(h for _, h in size.values()) * z
    o, x0, used = [], 10.0, {}
    for k, v in d.items():
        o.append(f'<text class="c-title" x="{x0:.0f}" y="18">{escape(name[k])}</text><text class="c-tick" x="{x0:.0f}" y="36">{v["core"]:.0f} µm²　{v["delay"]:.0f} ps</text>')
        w, h = size[k]
        o.append(f'<rect x="{x0 - 2:.1f}" y="46" width="{w * z + 4:.1f}" height="{h * z + 4:.1f}" class="f-box" rx="2"/>')
        for c, x, y, cw in v["rects"]:
            base = c.rsplit("_", 1)[0]
            r, say = next((r, s) for names, r, s in KIND if not names or base in names.split())
            used[r] = say
            if r != "none":
                o.append(f'<rect x="{x0 + x * z + 0.4:.1f}" y="{48 + (h - y - 2.72) * z + 0.4:.1f}" width="{cw * z - 0.8:.1f}" height="{2.72 * z - 0.8:.1f}" class="f-{r}" rx="1"><title>{escape(c)}</title></rect>')
        x0 += w * z + 40
    y, x = 48 + H + 24, 10
    for r, say in used.items():
        o.append((f'<rect x="{x}" y="{y - 10}" width="13" height="11" class="f-{r}" rx="2"/>' if r != "none" else f'<rect x="{x}" y="{y - 10}" width="13" height="11" class="f-box" rx="2"/>') + f'<text class="c-leg" x="{x + 18}" y="{y}">{say}</text>')
        x += 34 + 13 * len(say)
    svg = f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 800 {y + 10:.0f}" width="800" height="{y + 10:.0f}" role="img" aria-label="几块版图，同一个比例">' + "".join(o) + "</svg>"
    return chart_figure(pg, [svg], cap, ["哪一方", "整块 µm²", "延迟 ps", "单元"], [[name[k], f"{v['core']:.0f}", f"{v['delay']:.0f}", str(v["cells"])] for k, v in d.items()], ident=f"structure_pic_{pos[0]}")

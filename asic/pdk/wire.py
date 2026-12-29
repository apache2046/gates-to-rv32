"""一根线的电阻、电容、延迟，用工艺文件里的数一步一步算出来。只用标准库，读 data/ 里的小样就够。

    python3 wire.py r 层 长 [宽]          一根线有几个方块、多少欧姆；按画的宽度算，再按实际的宽度算
    python3 wire.py c                     每一层的电容和它离地面多高：五层是不是同一种绝缘材料
    python3 wire.py layers                每一层最细的线，一毫米多少电阻、多少电容
    python3 wire.py via                   一个过孔的电阻等于多长的线
    python3 wire.py best [驱动电阻]       同一段路走哪一层最快，换几个长度
    python3 wire.py matter                两份文件的电阻不一样：线多长的时候要紧
"""
from __future__ import annotations

import sys

from kit import table
from readtech import METALS, VIAS, lef_layers, magic, rcx

EPS0 = 8.854                                                             # 真空的介电常数，aF/µm


def layer(name: str) -> tuple[float, float, float]:
    """（最细的宽度 µm，每方块欧姆，这一层的线比画的窄多少 µm）。最后一个数从 OpenRCX 的表里反推出来。"""
    q = lef_layers()[name]
    w, sq = q["WIDTH"][0], q["RESISTANCE"][0]
    return w, sq, w - sq / (2 * rcx(name)[1][0][3])                      # 表里是一半的电阻：2 r = sq ÷（w − 窄掉的）


def ohms(name: str, length: float, width: float | None = None, real: bool = True) -> float:
    w, sq, less = layer(name)
    return sq * length / ((width or w) - (less if real else 0))


def farads(name: str, length: float, space: float | None = None) -> float:
    """最细的线，两边都有邻居，离得最近（或者隔 space）。fF。"""
    _, rows = rcx(name)
    s, cc, cf, _ = rows[0] if space is None else min(rows, key=lambda r: abs(r[0] - space))
    return 2 * (cc + cf) * length


def stack(name: str) -> float:
    """从第 1 层金属上到这一层，一路的过孔，欧姆（每层一个孔）。"""
    q, out = lef_layers(), 0.0
    for v in VIAS[1:METALS.index(name) + 1]:
        out += q[v]["RESISTANCE"][0]
    return out


def delay(name: str, length: float, rd: float, load: float, real: bool = True) -> float:
    """输出电压走到一半要多久，ps。驱动门当成一个电阻 rd，线是分布的 RC（系数 0.38），其余的都是集中的（系数 0.69）。"""
    rw, cw, up = ohms(name, length, real=real), farads(name, length), stack(name)
    return (0.69 * (rd + up) * (cw + load) + 0.38 * rw * cw + 0.69 * (rw + up) * load) / 1000


# ───────────────────────── 命令 ─────────────────────────
def cmd_r(name: str, length: str, width: str = "") -> None:
    w0, sq, less = layer(name)
    w, n = float(width or w0), float(length)
    print(f"{name}，长 {n:g} µm，画的宽度 {w:g} µm，每方块 {sq:g} Ω")
    print(f"  按画的宽度：{n:g} ÷ {w:g} = {n / w:.0f} 个方块，{n / w:.0f} × {sq:g} = {ohms(name, n, w, False):.2f} Ω")
    print(f"  实际的线窄 {less:.3f} µm：{n:g} ÷ {w - less:.3f} = {n / (w - less):.0f} 个方块，{ohms(name, n, w):.2f} Ω，多 {100 * (ohms(name, n, w) / ohms(name, n, w, False) - 1):.0f}%")


def cmd_c() -> None:
    q, h = lef_layers(), magic()["height"]
    rows = []
    for m in METALS:
        c, z = q[m]["CAPACITANCE"][0] * 1e6, h[m][0]
        rows.append([m, f"{z:.3f}", f"{c:.2f}", f"{c * z / EPS0:.2f}"])
    print("平行板：每平方微米的电容 = 介电常数 × 8.854 ÷ 离硅面的高度。反过来算介电常数：")
    print(table(["层", "底面多高 µm", "每 µm² 多少 aF", "介电常数"], rows))


def cmd_layers() -> None:
    rows = []
    for m in METALS:
        w, _, less = layer(m)
        alone = 2 * rcx(m)[1][-1][2]
        rows.append([m, f"{w:g}", f"{less:.3f}", f"{ohms(m, 1000):.0f}", f"{farads(m, 1000):.0f}", f"{alone * 1000:.0f}", f"{0.38 * ohms(m, 1000) * farads(m, 1000) / 1000:.1f}"])
    print("最细的线，1 mm 长：")
    print(table(["层", "画的宽 µm", "实际窄 µm", "电阻 Ω", "电容 fF，邻居最近", "电容 fF，没有邻居", "线自己的延迟 ps"], rows))


def cmd_via() -> None:
    q, rows = lef_layers(), []
    for v, m in zip(VIAS[1:], METALS[1:]):
        r = q[v]["RESISTANCE"][0]
        rows.append([v, f"{r:g}", m, f"{ohms(m, 1):.3f}", f"{r / ohms(m, 1):.1f}"])
    print("一个过孔的电阻，等于上面那层最细的线走多长：")
    print(table(["过孔", "Ω", "上面那层", "每 µm 多少 Ω", "等于几 µm"], rows))
    print("\n从第 1 层上到这一层再下来，一路的过孔：" + "，".join(f"{m} {2 * stack(m):.1f} Ω" for m in METALS[1:]))


def cmd_best(rd: str = "1000") -> None:
    r, load = float(rd), 5.0
    rows = []
    for n in (10, 50, 100, 200, 500, 1000, 2000, 5000):
        t = [delay(m, n, r, load) for m in METALS]
        rows.append([f"{n}", *(f"{x:.1f}" for x in t), METALS[t.index(min(t))]])
    print(f"驱动门的电阻 {r:g} Ω，对面的负载 {load:g} fF；旁边两根线都贴着最小间距。延迟 ps：")
    print(table(["长 µm", *METALS, "最快"], rows, 0))


def cmd_matter() -> None:
    print("met1 最细的线，驱动门 1000 Ω 和 200 Ω，负载 5 fF。电阻照 LEF（按画的宽度）和照 OpenRCX 的表（按实际的宽度）：")
    rows = []
    for n in (10, 100, 300, 1000, 3000):
        row = [f"{n}", f"{ohms('met1', n, real=False):.0f}", f"{ohms('met1', n):.0f}"]
        for r in (1000, 200):
            a, b = delay("met1", n, r, 5, False), delay("met1", n, r, 5)
            row += [f"{a:.1f}", f"{b:.1f}", f"+{100 * (b / a - 1):.1f}%"]
        rows.append(row)
    print(table(["长 µm", "LEF Ω", "表 Ω", "1000 Ω：LEF ps", "表 ps", "多", "200 Ω：LEF ps", "表 ps", "多"], rows, 0))


if __name__ == "__main__":
    a = sys.argv[1:]
    cmds = {"r": cmd_r, "c": cmd_c, "layers": cmd_layers, "via": cmd_via, "best": cmd_best, "matter": cmd_matter}
    if not a or a[0] not in cmds:
        sys.exit(__doc__)
    cmds[a[0]](*a[1:])

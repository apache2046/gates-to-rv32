"""天线规则查了两遍，一份说有错，一份说没有。信谁？画三块小版图去问。要用版图虚拟环境里的 Python 跑：make ant；录下来的一份：make rec W=ant。

三块版图里都是同一只栅极（0.13 × 0.5 µm），拖着将近 100 µm 长的一根 Metal2。别的都一样，只有线的另一头不同：
    悬空                    什么也没有接
    在 Metal2 上接到漏极    刻 Metal2 的时候，电荷已经有地方去
    到 Metal3 才接到漏极    线在快到头的地方断开，从上面一层跳过去。刻 Metal2 的时候，上面那一层还不存在

两份检查：一份是 IHP 的规则文件 antenna.drc，借 drc.py 跑；一份是下面的 by_layer，刻到哪一层，就只连到哪一层。
"""
from __future__ import annotations

import sys
from pathlib import Path

import klayout.db as kdb

import drc

OUT = Path(__file__).resolve().parent / "build" / "ant"
LAYERS = {"Activ": (1, 0), "GatPoly": (5, 0), "Cont": (6, 0), "Metal1": (8, 0), "Via1": (19, 0), "Metal2": (10, 0), "Via2": (29, 0), "Metal3": (30, 0)}
CHAIN = ["GatPoly", "Cont", "Metal1", "Via1", "Metal2", "Via2", "Metal3"]           # 从栅极往上，一层接一层
LIMIT = 200                                                                         # Ant.b：没有出路的栅极，最多带多少倍的金属
KINDS = ("悬空", "在 Metal2 上接到漏极", "到 Metal3 才接到漏极")


def draw(kind: str) -> tuple[kdb.Layout, kdb.Cell]:
    ly = kdb.Layout()
    ly.dbu = 0.001
    top = ly.create_cell("top")

    def box(layer: str, x0: float, y0: float, x1: float, y1: float) -> None:
        top.shapes(ly.layer(*LAYERS[layer])).insert(kdb.DBox(x0, y0, x1, y1))

    def tower(x: float, *names: str) -> None:
        """摞在一起的一根柱子，中心在 (x, 0.9)：孔小一点，金属大一点。"""
        for n in names:
            r = {"Cont": 0.08, "Via1": 0.095, "Via2": 0.095}.get(n, 0.2)
            box(n, x - r, 0.9 - r, x + r, 0.9 + r)

    box("Activ", 0, 0, 1.0, 0.5)                                                    # 晶体管：竖着的多晶硅压过横着的扩散区
    box("GatPoly", 0.435, -0.2, 0.565, 0.7)
    tower(0.5, "GatPoly", "Cont", "Metal1", "Via1", "Metal2")
    box("Metal2", 0.5, 0.8, 100.5 if kind == KINDS[1] else 98.5, 1.0)               # 那根长线
    if kind != KINDS[0]:
        box("Activ", 100.0, 0.4, 101.0, 1.4)                                        # 驱动它的那只晶体管的漏极
        tower(100.5, "Cont", "Metal1", "Via1", "Metal2")
    if kind == KINDS[2]:
        tower(98.5, "Metal2", "Via2", "Metal3")
        tower(100.5, "Via2", "Metal3")
        box("Metal3", 98.5, 0.8, 100.5, 1.0)
    return ly, top


def by_layer(ly: kdb.Layout, top: kdb.Cell) -> tuple[list[str], float]:
    """从栅极出发，只沿着刻这一层时已经有的几层走。连上的金属太多，又没有碰到漏极，就记下这一层。"""
    at = {n: kdb.Region(top.begin_shapes_rec(ly.layer(*k))).merged() for n, k in LAYERS.items()}
    gate, drain = at["GatPoly"] & at["Activ"], at["Activ"] - at["GatPoly"]
    said, most = [], 0.0
    for metal in ("Metal1", "Metal2", "Metal3"):
        done = CHAIN[:CHAIN.index(metal) + 1]
        net = {n: kdb.Region() for n in done}
        net["GatPoly"] = at["GatPoly"].interacting(gate)
        for _ in done:                                                              # 先往上再往下，多走几遍，连着的就都找到了
            for a, b in [*zip(done, done[1:]), *reversed(list(zip(done[1:], done)))]:
                net[b] = (net[b] + at[b].interacting(net[a])).merged()
        ratio = sum(net[n].area() for n in done if n.startswith("Metal")) / gate.area()
        if ratio > LIMIT and net["Cont"].interacting(drain).is_empty():
            said.append(metal)
        most = max(most, ratio) if metal == "Metal2" else most
    return said, most


def deck(gds: Path) -> list[str]:
    """IHP 的规则文件报了哪几条。"""
    run = drc.Run(gds, "", "antenna")
    run.antenna_deck()
    return [rule for rule, (_, d) in run.found.items() if d.count()]


def main() -> int:
    OUT.mkdir(parents=True, exist_ok=True)
    rows = []
    for k, kind in enumerate(KINDS):
        ly, top = draw(kind)
        f = OUT / f"{k + 1}.gds"
        ly.write(str(f))
        said, ratio = by_layer(ly, top)
        rows.append((kind, "报错" if said else "没报", "报错" if deck(f) else "没报", ratio))
    print(f"栅极 0.13 × 0.5 µm，线的面积是它的 {min(r[3] for r in rows):.0f} 倍。没有出路的，最多许 {LIMIT} 倍")
    print("线的另一头               刻到哪层查到哪层     IHP 的规则文件")
    for kind, mine, theirs, _ in rows:
        print(f"{kind}{' ' * (25 - sum(1 + (c > '⺀') for c in kind))}{mine}                 {theirs}{'      ← 说法不一样' if mine != theirs else ''}")
    if [r[1:3] for r in rows] != [("报错", "报错"), ("没报", "没报"), ("报错", "没报")]:
        print("FAIL  和书里写的不一样了：规则文件改过，或者这里的版图画错了")
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main())

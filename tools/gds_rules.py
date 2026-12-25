"""自己写的五条设计规则检查：每条规则都是对多边形做一次几何运算。用 KLayout 的 Python 模块（klayout.db）。

    python3 tools/gds_rules.py 文件.gds [文件.gds …]
    python3 tools/gds_rules.py --density 文件.gds          每层金属铺了多满

只是教学用的一小把规则，不能代替签核：sky130 的规则有几百条，签核用的是 Magic 的那一整套。
数值出自 SkyWater SKY130 的公开手册 https://skywater-pdk.readthedocs.io/en/main/rules/periphery.html
（2026-12-25 读取），括号里是手册里的编号。
"""
import os
import sys
from pathlib import Path

try:
    import klayout.db as kdb
except ImportError:                                        # 不在虚拟环境里：换成装了 klayout 的那个 Python 再来一遍
    venv = Path(__file__).resolve().parents[1] / ".tools" / "librelane" / "venv" / "bin" / "python"
    if not venv.exists():
        sys.exit("先运行 python3 tools/setup_gds.py")
    os.execv(venv, [str(venv), "-B", *sys.argv])

UM = 1000                                                  # 坐标的单位是 1 nm：0.140 µm 就是 140
RULES = [
    ("m1.1", "第 1 层金属最细 0.140 µm",
     lambda m1, via, m2: m1.width_check(140).polygons()),
    ("m1.2", "两块第 1 层金属至少相隔 0.140 µm",
     lambda m1, via, m2: m1.space_check(140).polygons()),
    ("m1.6", "一块第 1 层金属至少 0.083 µm²",
     lambda m1, via, m2: m1.with_area(0, 83000, False)),
    # 包住通孔：把通孔往外胀 0.055 µm，胀大的方块要整个落在金属里，露在外面的就是错
    ("via.4a", "第 1 层金属每边至少包住通孔 0.055 µm",
     lambda m1, via, m2: via.sized(55) - m1),
    ("m2.4", "第 2 层金属每边至少包住通孔 0.055 µm",
     lambda m1, via, m2: via.sized(55) - m2),
]


def check(path: str) -> dict[str, list[tuple[float, float, float, float]]]:
    """返回 {规则编号: [出错位置的外框（微米）, …]}。"""
    ly = kdb.Layout()
    ly.read(path)
    assert abs(ly.dbu * UM - 1) < 1e-9, "这份 GDS 的单位不是 1 nm"
    shapes = lambda n, d: kdb.Region(ly.top_cell().begin_shapes_rec(ly.layer(n, d))).merged()       # noqa: E731  展平，再把相连的合成一块
    met1, via, met2 = shapes(68, 20), shapes(68, 44), shapes(69, 20)
    return {name: [(b.left / UM, b.bottom / UM, b.right / UM, b.top / UM) for b in (p.bbox() for p in rule(met1, via, met2).merged().each())]
            for name, _, rule in RULES}


WINDOW, STEP, LIMIT = 700 * UM, 70 * UM, 0.70               # 工艺库的技术 LEF：MAXIMUMDENSITY 70，DENSITYCHECKWINDOW 700 700，DENSITYCHECKSTEP 70


def density(path: str) -> list[tuple[str, float, int]]:
    """第 1 到第 4 层金属在每个 700 µm 见方的窗口里占几成，取最满的那个窗口。芯片比窗口小时，窗口就是整颗芯片。"""
    ly = kdb.Layout()
    ly.read(path)
    top = ly.top_cell()
    box = kdb.Region(top.begin_shapes_rec(ly.layer(235, 4))).bbox()              # 芯片的外框
    out = []
    for name, num in (("met1", 68), ("met2", 69), ("met3", 70), ("met4", 71)):
        metal = kdb.Region(top.begin_shapes_rec(ly.layer(num, 20))).merged()
        worst, n = 0.0, 0
        for x in range(box.left, max(box.left + 1, box.right - WINDOW + STEP), STEP):
            for y in range(box.bottom, max(box.bottom + 1, box.top - WINDOW + STEP), STEP):
                w = kdb.Box(x, y, min(x + WINDOW, box.right), min(y + WINDOW, box.top))
                worst, n = max(worst, (metal & kdb.Region(w)).area() / w.area()), n + 1
        out.append((name, worst, n))
    return out


if __name__ == "__main__":
    if len(sys.argv) < 2:
        sys.exit(__doc__)
    for f in sys.argv[1:]:
        if f != "--density" and not Path(f).is_file():
            from gds import no_file
            no_file(f)
    if sys.argv[1] == "--density":
        over = 0
        for f in sys.argv[2:]:
            print(f)
            for name, d, n in density(f):
                over += d > LIMIT
                print(f"  {name}  {d * 100:5.1f}%  {'█' * round(d * 40)}{'  ★ 超过' if d > LIMIT else ''}")
            print(f"  上限 {LIMIT * 100:.0f}%，窗口 {WINDOW // UM} µm 见方，看了 {n} 个窗口")
        sys.exit(1 if over else 0)
    bad = 0
    for f in sys.argv[1:]:
        print(f)
        res = check(f)
        for name, text, _ in RULES:
            hits = res[name]
            bad += len(hits)
            print(f"  {name:7}{text}：{'没有错' if not hits else f'{len(hits)} 处'}")
            for x0, y0, x1, y1 in hits[:4]:
                print(f"           x {x0:.3f}–{x1:.3f}  y {y0:.3f}–{y1:.3f}")
    sys.exit(1 if bad else 0)

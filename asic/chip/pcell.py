"""用工艺库自己的参数化单元（PCell）画两样东西：打线焊盘和封口环。要用版图虚拟环境里的 Python 跑。

    python pcell.py bondpad 输出目录 [边长 µm，默认 70]        得到 bondpad_70x70 的 .gds .lef .v
    python pcell.py sealring 芯片.gds 输出.gds 宽 高            在芯片外面套一圈封口环

PDK 里的 PCell 是 Python 写的，说明书上的用法是让 KLayout 程序去调。程序没有装，但是 PCell 只用到了 KLayout 的数据库，
也就是 klayout 这个 Python 包里有的那一半，所以把 PDK 的 python 目录加进搜索路径，直接调用就行。
"""
from __future__ import annotations

import contextlib
import io
import os
import re
import sys
from pathlib import Path


def library():
    """登记并返回 PDK 的 PCell 库 SG13_dev。它一边装一边往屏幕上打印很多行无关的提醒，先收起来，出错了才拿出来。"""
    pdk = Path(os.environ["PDK_ROOT"]) / os.environ.get("PDK", "ihp-sg13g2") / "libs.tech" / "klayout" / "python"
    if not pdk.is_dir():
        sys.exit(f"没有找到工艺库的 PCell：{pdk}")
    for p in (pdk, pdk / "pycell4klayout-api" / "source" / "python"):
        sys.path.append(str(p))
    noise = io.StringIO()
    try:
        with contextlib.redirect_stdout(noise), contextlib.redirect_stderr(noise):
            import pya
            import sg13g2_pycell_lib  # noqa: F401  导入的时候自己登记
    except Exception:
        print(noise.getvalue())
        raise
    return pya.Library.library_by_name("SG13_dev", "sg13g2")


def add(layout, lib, name: str, params: dict):
    """在 layout 里生成一个 PCell 实例用的单元，返回它的编号。"""
    noise = io.StringIO()
    with contextlib.redirect_stdout(noise):
        return layout.add_pcell_variant(lib, lib.layout().pcell_declaration(name).id(), params)


def write(layout, path: Path) -> None:
    import pya
    opt = pya.SaveLayoutOptions()
    opt.write_context_info = False              # 不要把“这是哪个 PCell、参数是几”写进 GDS，别的工具读到会多出一个顶层单元
    path.parent.mkdir(parents=True, exist_ok=True)
    layout.write(str(path), opt)


# 打线焊盘的金属从第 2 层一直叠到最上面一层，和 IO 单元 pad 脚的那几层对齐
METALS = ["Metal2", "Metal3", "Metal4", "Metal5", "TopMetal1", "TopMetal2"]


def bondpad(out: Path, size: float) -> None:
    import klayout.db as kdb
    lib = library()
    name = f"bondpad_{size:g}x{size:g}"
    ly = kdb.Layout(True)
    ly.dbu = 0.001
    top = ly.create_cell(name)
    pc = add(ly, lib, "bondpad", {"diameter": f"{size}u", "shape": "square", "bottomMetal": "2", "stack": "t", "fill": "nil", "addFillerEx": "nil", "padType": "bondpad"})
    half = round(size * 500)
    top.insert(kdb.CellInstArray(pc, kdb.Trans(kdb.Vector(half, half))))      # PCell 以中心为原点，LEF 要左下角
    top.flatten(True)
    write(ly, out / f"{name}.gds")
    hole = kdb.Region(top.begin_shapes_rec(ly.layer(9, 0))).bbox().to_dtype(ly.dbu)
    rect = f"        RECT 0 0 {size:g} {size:g} ;\n"
    lef = f"VERSION 5.8 ;\n\nMACRO {name}\n  CLASS COVER ;\n  ORIGIN 0 0 ;\n  FOREIGN {name} 0 0 ;\n  SIZE {size:g} BY {size:g} ;\n  SYMMETRY X Y R90 ;\n"
    lef += "  PIN pad\n    USE SIGNAL ;\n    PORT\n" + "".join(f"      LAYER {m} ;\n{rect}" for m in METALS) + "    END\n  END pad\n"
    lef += "  OBS\n" + "".join(f"      LAYER {m} ;\n{rect}" for m in ["Metal1", *METALS]) + f"  END\nEND {name}\n\nEND LIBRARY\n"
    (out / f"{name}.lef").write_text(lef, encoding="utf-8")
    (out / f"{name}.v").write_text(f"module {name} (\n    inout pad\n);\nendmodule\n", encoding="utf-8")
    print(f"{name}：开窗 {hole.width():g} × {hole.height():g} µm → {out.name}/")


def sealring(src: Path, out: Path, w: float, h: float) -> None:
    import klayout.db as kdb
    lib = library()
    ly = kdb.Layout(True)
    ly.read(str(src))
    top = ly.top_cell()
    edge = next(p.default for p in lib.layout().pcell_declaration("sealring").get_parameters() if p.name == "edgeBox")
    edge = float(re.sub("[a-zA-Z]+", "", edge))     # 封口环到芯片边留的空，PCell 的宽和高不把它算在内
    pc = add(ly, lib, "sealring", {"l": f"{w - 2 * edge}u", "w": f"{h - 2 * edge}u"})
    ly.cell(pc).name = "sealring"
    top.insert(kdb.CellInstArray(pc, kdb.Trans()))
    box = ly.cell(pc).dbbox()
    if abs(box.width() - w) > 1e-6 or abs(box.height() - h) > 1e-6:
        sys.exit(f"封口环是 {box.width():g} × {box.height():g}，芯片是 {w:g} × {h:g}")
    write(ly, out)
    metal = kdb.Region(ly.cell(pc).begin_shapes_rec(ly.layer(134, 0))).merged()
    ring = metal.bbox().to_dtype(ly.dbu)
    print(f"封口环 {w:g} × {h:g} µm：金属环外沿离芯片边 {ring.left:g} µm，宽 {(metal[0].holes() and (metal[0].bbox().width() - kdb.Polygon([p for p in metal[0].each_point_hole(0)]).bbox().width()) / 2 * ly.dbu):g} µm")


if __name__ == "__main__":
    a = sys.argv[1:]
    if len(a) >= 2 and a[0] == "bondpad":
        bondpad(Path(a[1]), float(a[2]) if len(a) > 2 else 70.0)
    elif len(a) == 5 and a[0] == "sealring":
        sealring(Path(a[1]), Path(a[2]), float(a[3]), float(a[4]))
    else:
        sys.exit(__doc__)

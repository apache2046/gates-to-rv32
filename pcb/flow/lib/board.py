"""找到一块板的描述，补上没有写的项，定好结果放在哪里。

描述就是一个 Python 文件，写着名字、原理图、尺寸、摆放和规则。boards/count4.py 是最短的例子。
    load("count4")          boards/count4.py：中间结果在 build/count4/，留下来的结果在 out/count4/
    load("../g1/g1.py")     别的目录里的描述：结果放在它自己的目录里，../g1/build/ 和 ../g1/out/
"""
from __future__ import annotations

import argparse
import importlib.util
import sys
from pathlib import Path

from . import kicad

DEFAULTS = {
    "DATE": "2026-12-26",                              # 写进图纸和生产文件的日期
    "CORNER": 2.0,                                     # 板角的圆角半径，毫米
    "GRID": 0.1,                                       # 布线的格子，毫米
    "HURRY": 1,                                        # 布线有多急，见 search.py：大板用 1.3
    "PLANES": {},                                      # 内层有整片铜皮的网络，见 walls.py
    "VIAS": [], "WIRES": [],                           # 事先打好的过孔、画好的线，见 walls.py
    "TEXTS": [],                                       # 丝印上的字：(文字, x, y, 字高[, 层])
    "REF_SIZE": 0.8,                                   # 位号的字高
    "IGNORE": {},                                      # DRC 不查的规则：{KiCad 里的名字: 为什么}
    "TRACE": {},                                       # 要量到每只引脚有多远的网络：{网络: 从哪只引脚量起}
    "MODELS": {},                                      # 位号 -> 换用哪个 3D 模型
    "PARTS": None,                                     # 每一种器件买哪个型号的表，见 bom.py
    "SIM": {},                                         # 位号或者值 -> 仿真用哪个模块
    "TOP": "",                                         # 仿真的顶层模块叫什么，不写就是 NAME
}


def load(name: str):
    """返回描述（一个模块）；多出两项：BUILD 是工作目录，OUT 是留下来的结果。"""
    if name.endswith(".py"):
        f = Path(name).resolve()
        home = f.parent
    else:
        f = kicad.FLOW / "boards" / f"{name}.py"
        home = kicad.FLOW
    if not f.exists():
        have = " ".join(sorted(p.stem for p in (kicad.FLOW / "boards").glob("*.py")))
        sys.exit(f"没有 {f.name} 这块板；boards/ 里有：{have}")
    spec = importlib.util.spec_from_file_location(f.stem, f)
    b = importlib.util.module_from_spec(spec)
    sys.path.insert(0, str(home))                      # 描述可以 import 旁边的文件
    spec.loader.exec_module(b)
    for k, v in DEFAULTS.items():
        if not hasattr(b, k):
            setattr(b, k, v)
    b.TOP = b.TOP or b.NAME
    own = home == kicad.FLOW                           # boards/ 里不止一块板，各占一个子目录
    b.BUILD = home / "build" / b.NAME if own else home / "build"
    b.OUT = home / "out" / b.NAME if own else home / "out"
    kicad.home = home / "build" / "kicad_home"
    return b


def rules(b) -> dict[str, dict]:
    """布线器要的四个数：{类别: {"track", "clearance", "via", "drill"}}，毫米。"""
    return {c["name"]: {"track": c["track_width"], "clearance": c["clearance"],
                        "via": c["via_diameter"], "drill": c["via_drill"]} for c in b.CLASSES}


def parser(doc: str) -> argparse.ArgumentParser:
    """命令行参数。--help 原样打印脚本开头的说明。"""
    return argparse.ArgumentParser(description=doc,
                                   formatter_class=argparse.RawDescriptionHelpFormatter)


def show(f: Path) -> str:
    """打印路径时从 pcb/ 写起，短一点。"""
    f = Path(f).resolve()
    top = kicad.FLOW.parent
    return str(f.relative_to(top)) if top in f.parents else f.name

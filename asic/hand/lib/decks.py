#!/usr/bin/env python3
"""签核的第二双眼睛：KLayout。signoff.py 用它做三件事，都在 KLayout 自己的 Python 里算，不经过 Magic。

plain    Magic 写整块的 GDS 时，会在顶层自己补一些注入、npc、阈值调整的小块（它把这些层当成推出来的，跨过单元的边再推一次）。有的补在别的图形里面，不碍事；
         有的在阱接触旁边留下 5 nm 的台阶，或者离栅极太近。一整块电路的顶层只该有连线，所以把顶层自己在局部互连以下的图形删掉。
witness  凭什么说删得对？让 KLayout 从布好线的 DEF 和单元库的 GDS 另拼一份，每一层掩膜都和 Magic 写的那份比。删对了，一处也不差。
errors   工艺库给 KLayout 写的两份规则文件（由 ../../pdk/deck.py 翻成 Python）。Magic 读 GDS 时不看 npc 这一层，这里看。

随便哪一份 sky130 的版图都能拿来查，两份规则文件都跑，不改你的文件：

    python3 decks.py 版图.gds
    python3 decks.py --hollow sky130_sram_1kbyte_1rw1r_32x256_8 版图.gds        先把这个宏掏空：存储阵列守的是另一套更紧的规则，通用的这份管不了它
"""
from __future__ import annotations

import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[3]
DECKS = {"flow": "sky130A_mr.drc", "menu-all": "sky130A.lydrc"}
MASKS = [(64, 20), (65, 20), (65, 44), (66, 20), (66, 44), (67, 20), (67, 44), (68, 20), (68, 44), (69, 20), (69, 44), (70, 20), (70, 44), (71, 20), (71, 44), (72, 20), (75, 20), (78, 44), (93, 44), (94, 20),
         (95, 20), (125, 20), (125, 44)]                                            # 阱、有源区、多晶硅、接触孔、每一层金属和通孔、注入、npc


def kit():
    if str(ROOT / "asic/pdk") not in sys.path:
        sys.path.append(str(ROOT / "asic/pdk"))
    import kit as k
    return k


def inside(d: Path, *args) -> dict:
    t = kit().tool(["python", "-B", str(Path(__file__).resolve()), *map(str, args)], cwd=d, timeout=7200)
    return json.loads(t[t.rindex("RESULT ") + 7:])


def plain(gds: Path) -> int:
    """→ 删掉了几个图形。"""
    return inside(gds.parent, "--plain", gds)["n"]


def witness(gds: Path, routed: Path, lefs, cells, layers: Path) -> dict:
    """→ {层: [不一样的地方有几处, 面积 µm²]}，空的就是完全一样。"""
    f = gds.with_suffix(".xor.json")
    f.write_text(json.dumps({"gds": str(gds), "def": str(routed), "lef": [*map(str, lefs)], "cells": [*map(str, cells)], "map": str(layers)}), encoding="utf-8")
    return inside(gds.parent, "--xor", f)


def errors(gds: Path, hollow=()) -> list[str]:
    """两份规则文件说的错，每条规则一行。有一句翻不了，就不能说查过了。hollow：先掏空的宏（SRAM）；自己画的单元不许放进来。"""
    out = []
    if hollow:
        gds = Path(inside(gds.parent, "--empty", gds, ",".join(hollow))["file"])
    for which, name in DECKS.items():
        t = kit().tool(["python", "-B", str(ROOT / "asic/pdk/deck.py"), "--run", str(gds), which], cwd=gds.parent, timeout=7200)
        r = json.loads(t[t.rindex("RESULT ") + 7:])
        if r["lost"]:
            raise RuntimeError(f"{name} 有 {len(r['lost'])} 句翻不了：{r['lost'][0]}")
        out += [f"KLayout {name}  {why.strip()[:100]}，第一处 ({b[0]:.3f}, {b[1]:.3f})" for _, why, b in r["found"]]
    return out


def main(argv: list[str]) -> int:
    import shutil
    import tempfile
    hollow = argv[1].split(",") if argv[:1] == ["--hollow"] else []
    files = argv[2:] if hollow else argv
    if not files:
        sys.exit(__doc__)
    bad = 0
    for f in files:
        with tempfile.TemporaryDirectory() as d:
            e = errors(Path(shutil.copy(f, d)), hollow)
        bad += bool(e)
        print(f"{'FAIL' if e else 'PASS'}  {f}：两份 KLayout 规则文件，{len(e)} 条规则有错" + "".join(f"\n      {x}" for x in e), flush=True)
    return int(bool(bad))


if __name__ == "__main__":
    if sys.argv[1:2] not in (["--plain"], ["--xor"], ["--empty"]):
        sys.exit(main(sys.argv[1:]))
    import klayout.db as kdb                                          # 从这里起，在版图环境的 Python 里跑
    if sys.argv[1] == "--empty":
        ly = kdb.Layout()
        ly.read(sys.argv[2])
        top, names = max(ly.top_cells(), key=lambda x: x.bbox().area()), sys.argv[3].split(",")
        if lost := [n for n in names if ly.cell(n) is None]:
            sys.exit(f"版图里没有 {lost[0]}")
        for n in names:
            ly.cell(n).clear()
        for i in [x.cell_index() for x in ly.top_cells() if x.name != top.name]:
            ly.prune_cell(i, -1)
        out = Path(sys.argv[2]).with_suffix(".hollow.gds")
        ly.write(str(out))
        print("RESULT " + json.dumps({"file": str(out)}))
    if sys.argv[1] == "--plain":
        ly, n = kdb.Layout(), 0
        ly.read(sys.argv[2])
        top = max(ly.top_cells(), key=lambda x: x.bbox().area())              # 宏带来的、没有用到的单元也是顶层；规则文件只认一个，所以别的去掉
        for i in [x.cell_index() for x in ly.top_cells() if x.name != top.name]:
            ly.prune_cell(i, -1)
        for li in ly.layer_indexes():
            if ly.get_info(li).layer < 67 or ly.get_info(li).layer in (78, 93, 94, 95):
                n += top.shapes(li).size()
                top.shapes(li).clear()
        ly.write(sys.argv[2])
        print("RESULT " + json.dumps({"n": n}))
    if sys.argv[1] == "--xor":
        job = json.loads(Path(sys.argv[2]).read_text(encoding="utf-8"))
        a, b, o, real = kdb.Layout(), kdb.Layout(), kdb.LoadLayoutOptions(), set()
        a.read(job["gds"])
        c = o.lefdef_config
        c.read_lef_with_def, c.lef_files, c.map_file, c.dbu = False, job["lef"], job["map"], 0.001
        o.lefdef_config = c
        b.read(job["def"], o)
        name = max(a.top_cells(), key=lambda x: x.bbox().area()).name
        for g in job["cells"]:
            x = kdb.Layout()
            x.read(g)
            real |= {y.name for y in x.each_cell()}
        for x in b.each_cell():                                       # LEF 只有外形：腾空，再把真的图形读进来
            if x.name in real:
                x.clear()
        for g in job["cells"]:
            b.read(g)
        top, out = {x.name: x for x in b.top_cells()}[name], {}
        for l, d in MASKS:
            p, q = kdb.Region(a.cell(name).begin_shapes_rec(a.layer(l, d))).merged(), kdb.Region(top.begin_shapes_rec(b.layer(l, d))).merged()
            r = p ^ q
            if not r.is_empty():
                out[f"{l}/{d}"] = [r.count(), round(r.area() * a.dbu ** 2, 4)]
        print("RESULT " + json.dumps(out))

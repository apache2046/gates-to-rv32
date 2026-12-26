#!/usr/bin/env python3
"""原理图这一步：描述 -> KiCad 的原理图 -> ERC、网表、插图。要用 KiCad 10。

    sch.py count4            画图，做全部检查，结果在 build/count4/
    sch.py ../g1/g1.py       别的目录里的描述

三道检查都过了才算过：ERC（电气规则）；图和描述逐只引脚对照；没有压在一起的线和字。
"""
import sys

from lib import board, check, figure, kicad, netlist, project

NAMES = (("erc", "ERC"), ("diff", "图和描述不一致"), ("ugly", "画得不干净"))


def main() -> int:
    ap = board.parser(__doc__)
    ap.add_argument("board")
    b = board.load(ap.parse_args().board)
    kicad.need("画原理图")
    s = b.schematic()
    project.write(b.BUILD, s.name, b.CLASSES, b.PATTERNS, b.IGNORE)
    f = s.save(b.BUILD)
    n = len({p.ref for p in s.parts if not p.is_power})
    print(f"{board.show(f)}：{n} 个器件，{len(s.wires)} 段线，{len(s.labels)} 个网络名")
    r = check.schematic(s, f)
    for kind, name in NAMES:
        for t in r[kind]:
            print(f"  {name}：{t}")
    for kind in (s.frames, s.views):                           # 一个框一张插图；大框还可以剪成几块
        for name, (*box, title) in kind.items():
            page = b.BUILD / "page" / f"{name}.svg"
            figure.make(b.BUILD / "svg" / f"{s.name}.svg", page, tuple(box), title,
                        cut=kind is s.views, hide=s.hidden.get(name, ()))
    comps, nets = netlist.read(b.BUILD / f"{s.name}.net")
    bad = sum(map(len, r.values()))
    counts = "，".join(f"{name} {len(r[kind])} 处" for kind, name in NAMES)
    print(f"{'FAIL' if bad else 'PASS'}  {s.name} 的原理图：{counts}；{len(comps)} 个器件，{len(nets)} 个网络")
    return 1 if bad else 0


if __name__ == "__main__":
    sys.exit(main())

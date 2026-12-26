#!/usr/bin/env python3
"""旋转和镜像的换算（lib/symbols.py 的 place）对不对。要用 KiCad 10。

同一个符号摆出 12 种朝向，每只引脚写上自己的网络名，由 KiCad 导出网表来核对。
    orient.py            应当全对
    orient.py --break    故意把一种朝向换算错，核对必须发现
"""
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
from lib import kicad, netlist, symbols  # noqa: E402
from lib.draw import Sheet  # noqa: E402

kicad.need("核对旋转和镜像")
if "--break" in sys.argv:
    right = symbols.place

    def wrong(x, y, rot=0, mirror=""):
        return right(x, y, 270 if (rot, mirror) == (90, "x") else rot, mirror)

    symbols.place = wrong

out = kicad.FLOW / "build" / "orient"
s = Sheet("orient", "Orientation test", paper="A3")
for m, mirror in enumerate(("", "x", "y")):
    for r, rot in enumerate((0, 90, 180, 270)):
        for k, lib in enumerate(("Transistor_FET:BSS138", "Regulator_Linear:AP2112K-3.3")):
            ref = f"{'QU'[k]}{len(s.parts) + 1}"
            nets = {p.num: "NC" if p.kind == "no_connect" else f"{ref}_{p.num}"
                    for p in symbols.pins(lib)}
            s.part(ref, lib, 16 + 36 * r + 18 * k, 18 + 34 * m, rot=rot, mirror=mirror,
                   nets=nets, fp="")
f = s.save(out)
_, nets = netlist.read(netlist.export(f, out / "orient.net"))
bad = netlist.compare(s.intent(), nets)
for t in bad[:8]:
    print("  " + t)
print(f"{'FAIL' if bad else 'PASS'}  orient：{len(s.parts)} 个符号，"
      f"{sum(map(len, s.intent().values()))} 只引脚，{len(bad)} 处不对")
sys.exit(1 if bad else 0)

"""三份工艺库的技术 LEF，用同一个小程序读，同样的几个问题：几层金属，最细多宽，电阻多大。没装就打印录下来的。

    python3 others.py
装法：sky130 和 IHP 是 python3 tools/setup.py --gds 和 --ihp，ICsprout55 是 --ics55。ASAP7 只装了时序库，没有技术 LEF，这里没有它。
"""
from __future__ import annotations

import re
import sys

from kit import ROOT, TLEF, path, recorded, table
from readtech import lef_layers

P = ROOT / ".tools" / "pdk"
KITS = [("SkyWater sky130", path(TLEF)), ("IHP SG13G2", P / "ihp_sg13g2/lef/sg13g2_tech.lef"), ("ICsprout55", P / "icsprout55/prtech/techLEF/N551P6M.lef")]


def main() -> int:
    if not all(f.exists() for _, f in KITS):
        recorded("others", "没有装全三份工艺库")
    for name, f in KITS:
        d = lef_layers(f.read_text(encoding="utf-8", errors="replace"))
        rows = []
        for n, q in d.items():
            if q.get("TYPE") != "ROUTING":
                continue
            w, sq = q["WIDTH"][0], q.get("RESISTANCE", [0])[0]
            pitch = min(q["PITCH"])
            rows.append([n, f"{w:g}", f"{pitch:g}", f"{q['THICKNESS'][0]:g}" if "THICKNESS" in q else "没有写", f"{sq:g}" if sq else "没有写", f"{sq / w:.3g}" if sq else "没有写"])
        print(f"{name}：{len(rows)} 层走线，{f.name}")
        print(table(["层", "最细 µm", "线加间隔 µm", "厚 µm", "每方块 Ω", "最细的线，每 µm Ω"], rows))
    return 0


if __name__ == "__main__":
    sys.exit(main())

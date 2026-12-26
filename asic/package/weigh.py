#!/usr/bin/env python3
"""称一颗封装：厂家的材料申报表给了每种材料多少毫克，除以密度就是体积，再除以面积就是厚度、长度。

    python3 -B weigh.py             iCE40UP5K-SG48（我们的板子上要焊的那一颗）里有什么
    python3 -B weigh.py gold        键合线用铜和用金，材料钱差多少
"""
from __future__ import annotations

import json
import math
import sys

import bond
import shapes
from shapes import QFN48, WIRE

DECLARED = 143.0                    # 申报表上的总重，mg
DIE = (2.09, 2.51, 0.254)           # 申报表上裸片的长、宽、厚，mm
GOLD, COPPER = 3603.10 / 31.1035, 11843 / 1e6                # 美元 / 克；伦敦，2026 年 12 月 23 日


def parts() -> list[dict]:
    return [dict(part=r["part"], mg=float(r["mg"]), material=r["material"], mm3=float(r["mg"]) / float(r["density"])) for r in shapes.data("sg48_mass.csv")]


def facts() -> dict:
    """从六个质量和一张外形图推出来的数。"""
    p = {r["part"]: r for r in parts()}
    total = sum(r["mg"] for r in p.values())
    drawn = QFN48.pad ** 2 * shapes.FRAME + QFN48.leads * QFN48.lead_w * QFN48.lead_l * shapes.FRAME       # 图纸上看得见的铜
    return dict(total=total, share={k: 100 * r["mg"] / total for k, r in p.items()}, height=sum(r["mm3"] for r in p.values()) / QFN48.body ** 2,
                copper=p["引线框架"]["mm3"], drawn=drawn, wire=p["键合线"]["mm3"] / (math.pi / 4 * WIRE ** 2), die=p["裸片"]["mm3"] / DIE[2], die_said=DIE[0] * DIE[1])


def main(argv: list[str]) -> int:
    if argv[:1] == ["gold"]:
        dia = bond.ours()
        mm3 = sum(w.length for w in dia.bonded) * math.pi / 4 * dia.d ** 2
        cu, au = mm3 * 8.96, mm3 * 19.32
        print(f"我们这颗 {len(dia.bonded)} 根线，{mm3:.4f} mm³：铜 {cu:.2f} mg，{cu / 1000 * COPPER * 100:.4f} 美分；换成金 {au:.2f} mg，{au / 1000 * GOLD * 100:.1f} 美分（只算金属本身）")
        print(f"同样重的金比铜贵 {GOLD / COPPER:,.0f} 倍；同样粗细、同样长的线贵 {GOLD * 19.32 / COPPER / 8.96:,.0f} 倍")
        return 0
    f = facts()
    if "--json" in argv:
        print(json.dumps(dict(parts=parts(), **f), ensure_ascii=False))
        return 0
    for r in parts():
        print(f"{r['mg']:7.2f} mg　{f['share'][r['part']]:5.1f}%　{r['mm3']:6.2f} mm³　{r['part']}（{r['material']}）")
    print(f"{f['total']:7.2f} mg　申报表上写的总重是 {DECLARED:.0f} mg")
    print(f"体积加起来除以 7 × 7 mm：厚 {f['height']:.2f} mm。图纸上是 0.80 – 1.00")
    print(f"裸片：{f['die']:.2f} mm²。表上写的 2.09 × 2.51 是 {f['die_said']:.2f}")
    print(f"键合线：{f['wire']:.0f} mm 长")
    print(f"铜：{f['copper']:.2f} mm³，图纸上看得见的焊盘和脚只有 {f['drawn']:.2f}：还有 {f['copper'] - f['drawn']:.2f} mm³ 藏在塑封里")
    good = abs(f["total"] / DECLARED - 1) < 0.01 and abs(f["die"] / f["die_said"] - 1) < 0.05 and 0.75 < f["height"] < 1.0
    print("PASS  总重、裸片、厚度都对得上" if good else "FAIL  有一项对不上")
    return 0 if good else 1


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))

#!/usr/bin/env python3
"""叠层：一块板由哪几张片压成，每张多厚，加起来多厚。数据来自生产文件里的 .gbrjob。

    python3 stackup.py                      四层板 core
    python3 stackup.py count4               两层的小板
    python3 stackup.py core --set 7628=0.0994   换一种半固化片（这里是 3313 的厚度）
"""
from __future__ import annotations

import argparse

from files import Files

NAMES = {"SolderMask": "阻焊", "Copper": "铜箔", "Dielectric": "板材"}


def sheets(art: Files, change: dict[str, float] | None = None) -> list[tuple[str, str, float]]:
    """[(种类, 名字, 厚度 mm), …]，从正面到背面。丝印和锡膏没有写厚度，不算。"""
    out = []
    for s in art.stack:
        if s.get("Thickness"):
            kind, what = s["Type"], s.get("Material", s["Name"]) if s["Type"] == "Dielectric" else s["Name"].split(".")[0] if s["Type"] == "Copper" else ""
            out.append((NAMES[kind], what, (change or {}).get(what, s["Thickness"])))
    return out


def main() -> None:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("board", nargs="?", default="core")
    ap.add_argument("--set", dest="change", action="append", default=[], metavar="名字=厚度")
    a = ap.parse_args()
    art = Files(a.board, 10)
    stack = sheets(art, {k: float(v) for k, v in (t.split("=") for t in a.change)})
    print(f"{art.name}：{sum(k == '铜箔' for k, _, _ in stack)} 层板，从正面往下")
    for kind, what, mm in stack:
        bar = "█" * round(mm * 40) or "▏"
        print(f"  {kind} {what:<5} {mm:.4f} mm  {bar}")
    total = sum(mm for *_, mm in stack)
    print(f"合计 {total:.3f} mm。标称 1.6 mm，±10 % 是 1.44 – 1.76：{'合格' if 1.44 <= total <= 1.76 else '不合格'}")
    copper = sum(mm for k, _, mm in stack if k == "铜箔")
    print(f"其中铜一共 {copper:.4f} mm，占 {copper / total * 100:.0f} %")


if __name__ == "__main__":
    main()

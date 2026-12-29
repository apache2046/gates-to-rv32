"""在公共的布局布线脚本（../lib/pnr.py）外面多包一层，多认识几样写在 case 里的东西。别的都照旧。

    taps      [(行, 格)]      阱接触自己摆，不用工具的
    gpl, dpl, imp, drt       加在 global_placement、detailed_placement、improve_placement、detailed_route 后面的选项：给工具多试几种本事时用
    calm      [线名, …]      这几根线要两倍的间距：手工照顾最慢的路
    polish    True           坐标全给了以后，再让工具自己的 improve_placement 接着改一遍
    snap      True           摆完、布线之前存一份 placed.def（画图和数线长用）
工具的 improve_placement 在很挤的地方会留下没有对齐格子的单元。检查不过时，再合法化一次，还不过才算没有摆成。
引脚名单里可以留空位，写成 "-1"、"-2" ……
"""
from __future__ import annotations

import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parent / "lib"))
import pnr  # noqa: E402
from pnr import EDGE, EX, ROW, SITE  # noqa: E402

TAP = "sky130_fd_sc_hd__tapvpwrvgnd_1"
_script, _pin_xy = pnr.script, pnr.pin_xy


def script(case: dict, m: dict) -> list[str]:
    out = []
    for x in _script(case, m):
        if x.startswith("tapcell ") and "taps" in case:
            out.append(f"set tapm [[ord::get_db] findMaster {TAP}]")
            for k, (r, s) in enumerate(case["taps"]):
                out.append(f"set i [odb::dbInst_create [ord::get_db_block] $tapm tap_{k}]; $i setOrient {'MX' if r % 2 else 'R0'}; $i setLocation {round((EX + s * SITE) * 1000)} {round((EDGE + r * ROW) * 1000)}; $i setPlacementStatus FIRM")
            continue
        if x == "check_placement -verbose" and not case.get("place"):
            x = f"if {{[catch {{check_placement -verbose}}]}} {{ puts AGAIN; detailed_placement {case.get('dpl', '')}; check_placement -verbose }}"
        for word, key in (("global_placement", "gpl"), ("detailed_placement", "dpl"), ("improve_placement", "imp"), ("detailed_route", "drt")):
            if x.split()[0] == word and case.get(key):
                x += " " + case[key]
        if x.startswith("global_route -guide_file"):
            if case.get("calm"):
                out += ["create_ndr -name calm -spacing {met1 0.28 met2 0.28 met3 0.6}", *(f"assign_ndr -ndr calm -net {{{n}}}" for n in case["calm"])]
            if case.get("polish"):
                out += ["improve_placement " + case.get("imp", ""), "optimize_mirroring", "check_placement -verbose"]
            if case.get("snap"):
                out.append("write_def placed.def")
        out.append(x)
    return out


pnr.script = script
pnr.pin_xy = lambda pins, w, h: {n: v for n, v in _pin_xy(pins, w, h).items() if not n.startswith("-")}


def slots(n: int, wish: dict[str, float]) -> list[str]:
    """一条边上 n 个等距的位置，把每个引脚放到离愿望最近的空位上。"""
    out = [f"-{k}" for k in range(n)]
    for name, x in sorted(wish.items(), key=lambda a: a[1]):
        k = min((k for k in range(n) if out[k].startswith("-")), key=lambda k: abs(k + 0.5 - x))
        out[k] = name
    return out

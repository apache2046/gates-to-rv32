"""KiCad 的两道关：原理图的 ERC，电路板的 DRC。

sch.py、pcb.py 和 tests/breaks.py 用的是同一份检查：测试里故意弄坏的板子，走的是同一条路。
"""
from __future__ import annotations

import json
from pathlib import Path

from . import neat, netlist, svg
from .kicad import cli, must

ORIGIN = (100.0, 60.0)                                 # 板子左上角在 KiCad 的图纸上放在这里，毫米


def schematic(sheet, sch: Path) -> dict[str, list[str]]:
    """{"erc": […], "diff": […], "ugly": […]}：电气规则、和描述不一致、画得不干净。都空才算过。"""
    out = sch.parent
    must(cli("sch", "erc", "--format", "json", "--severity-all",
             "-o", out / "erc.json", sch), "ERC")
    rep = json.loads((out / "erc.json").read_text(encoding="utf-8"))
    erc = [f"{v['severity']} {v['type']}：{v['description']}｜"
           + "；".join(i["description"] for i in v["items"])
           for s in rep["sheets"] for v in s["violations"]]
    _, nets = netlist.read(netlist.export(sch, out / f"{sch.stem}.net"))
    picture = svg.export(sch, out / "svg")
    return {"erc": erc, "diff": netlist.compare(sheet.intent(), nets),
            "ugly": neat.ugly(sheet, picture)}


def board(pcb: Path) -> dict[str, list[tuple[str, str, str]]]:
    """DRC 的三张清单：违反规则、没有连上、和原理图不一致。每条是 (严重程度, 种类, 说明)。"""
    f = pcb.parent / "drc.json"
    f.unlink(missing_ok=True)
    _, text = cli("pcb", "drc", "--format", "json", "--severity-all", "--schematic-parity",
                  "-o", f, pcb)
    if not f.exists():
        raise SystemExit(f"DRC 没有运行起来：{text}")
    rep = json.loads(f.read_text(encoding="utf-8"))

    def item(i):                                       # 坐标换成从板子左上角算起
        x, y = i["pos"]["x"] - ORIGIN[0], i["pos"]["y"] - ORIGIN[1]
        return f"{i['description']} @({x:.2f}, {y:.2f})"

    return {g: [(v["severity"], v["type"], f"{v['description']}｜" + "；".join(map(item, v["items"])))
                for v in rep[g]] for g in ("violations", "unconnected_items", "schematic_parity")}

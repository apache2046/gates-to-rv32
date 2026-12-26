"""一块板的数字：多少器件、网络、焊盘、过孔，每个网络的线多长。写成 stats.json，书里的数从这里读。"""
from __future__ import annotations

import json
import re
from collections import Counter
from pathlib import Path

from . import bom, netlist, paths, router, stack


def collect(b, folder: Path) -> dict:
    """folder 里要有网表、board.json 和 routes.json。不需要 KiCad。"""
    comps, nets = netlist.read(folder / f"{b.NAME}.net")
    board = json.loads((folder / "board.json").read_text(encoding="utf-8"))
    routes = json.loads((folder / "routes.json").read_text(encoding="utf-8"))
    real = {n: p for n, p in nets.items() if len(p) > 1}
    mm = router.lengths(routes)
    vias = Counter(v["net"] for v in routes["vias"])
    pads = {(p["ref"], p["pad"], tuple(p["at"])) for p in board["pads"]}
    kinds = Counter(re.match(r"[A-Z]+", ref)[0] for ref in comps)
    drills = Counter(str(q["drill"]) for q in board["holes"] + routes["vias"])
    buy = bom.collect(b.PARTS, folder / f"{b.NAME}.net") if b.PARTS else []
    money = {"kinds_to_buy": len(buy), "cost_usd": bom.cost(buy)} if buy else {}
    far = {"paths": paths.table(board, routes, b.TRACE)} if b.TRACE else {}
    return {
        "name": b.NAME, "size_mm": list(b.SIZE), "layers": b.LAYERS, "stack": b.STACK,
        "thickness_mm": stack.thickness(b.STACK),
        "parts": len(comps), "parts_by_kind": dict(sorted(kinds.items())),
        "pads": len(pads), "nets": len(real),
        "connections": sum(len(p) - 1 for p in real.values()),             # 每个网络要连的次数
        **money,
        "tracks": len(routes["tracks"]), "track_mm": round(sum(mm.values()), 1),
        "vias": len(routes["vias"]), "drills_mm": dict(sorted(drills.items())),
        "rounds": routes["log"],                                           # 布线器每一轮的情况
        "per_net": {netlist.plain(n): {"pins": len(p), "mm": round(mm.get(n, 0.0), 2),
                                       "vias": vias.get(n, 0)} for n, p in sorted(real.items())},
        **far,
    }

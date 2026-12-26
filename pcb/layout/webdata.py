#!/usr/bin/env python3
"""给网页准备的数据，一行 JSON。读者用不着它。

    webdata.py board core      一块布好的板：外形、焊盘、外框、线、过孔、电源层里的岛
    webdata.py facts core      板上有多少东西
    webdata.py place           部件 pcblayout_place 的器件和网表
    webdata.py mini            部件 pcblayout_route 的三块小板
    webdata.py control         十五块板，老规矩和新规矩
"""
from __future__ import annotations

import json
import math
import sys

import control
import cut
import mini
from parts import Desk, router
from place import web


def load(name: str):
    desk = Desk(name)
    return desk, json.loads((desk.b.OUT / "routes.json").read_text(encoding="utf-8"))


def board(name: str) -> dict:
    desk, res = load(name)
    pads = []
    for p in desk.board["pads"]:
        if p["through"] and p["side"] == "B":
            continue
        shape = {"ring": p["ring"]} if "ring" in p else {"at": p["at"], "size": p["size"], "r": p["radius"], "a": p["angle"]}
        pads.append({**shape, "ref": p["ref"], "pad": p["pad"], "net": p["net"], "side": "FB" if p["through"] else p["side"]})
    lines: dict = {}
    for t in res["tracks"]:
        lines.setdefault((t["net"], t["side"], t["width"]), []).append([*t["a"], *t["b"]])
    hits = cut.crossings(res["tracks"], cut.islands(desk.b.PLANES))
    return {"name": name, "size": desk.board["size"], "corner": desk.board["corner"], "pads": pads,
            "courts": {r: [round(v, 3) for v in p.frame(desk.hand[r])] for r, p in desk.parts.items()},
            "holes": [[*q["at"], q["drill"]] for q in desk.board["holes"]],
            "tracks": [{"net": n, "side": s, "width": w, "at": q} for (n, s, w), q in lines.items()],
            "vias": [[v["net"], *v["at"], v["size"], v["drill"]] for v in res["vias"]],
            "islands": [[n, ring] for n, (ring, _) in desk.b.PLANES.items() if ring], "planes": list(desk.b.PLANES),
            "cuts": [[n, *at, cut.fast(n)] for n, at in hits if n not in desk.b.PLANES]}


def facts(name: str) -> dict:
    desk, res = load(name)
    kinds: dict = {}
    for ref in desk.parts:
        k = ref.rstrip("0123456789")
        kinds[k] = kinds.get(k, 0) + 1
    chip = max(desk.parts, key=lambda r: len(desk.parts[r].pads) if r[0] == "U" else 0)
    w, h = desk.board["size"]
    drawn = sum(math.dist(p, q) for _, _, _, pts in desk.b.WIRES for p, q in zip(pts, pts[1:]))      # 事先手画好的线
    return {"name": name, "w": w, "h": h, "layers": desk.b.LAYERS, "parts": len(desk.parts), "kinds": kinds, "chip": chip,
            "nets": sum(1 for n in desk.board["nets"]), "pads": len({(p["ref"], p["pad"], *p["at"]) for p in desk.board["pads"]}),
            "mm": round(sum(router.lengths(res).values())), "vias": len(res["vias"]), "tracks": len(res["tracks"]),
            "hand_mm": round(drawn), "hand_vias": len(desk.b.VIAS), "rounds": len(res["log"]), "looked": sum(q["looked"] for q in res["log"]),
            "area": round(100 * sum((p.box[2] - p.box[0]) * (p.box[3] - p.box[1]) for p in desk.parts.values()) / (w * h)),
            "back": round(100 * sum(math.dist(t["a"], t["b"]) for t in res["tracks"] if t["side"] == "B")
                          / sum(math.dist(t["a"], t["b"]) for t in res["tracks"]))}


def main() -> int:
    what, name = sys.argv[1], (sys.argv[2:] or ["count4"])[0]
    out = {"board": lambda: board(name), "facts": lambda: facts(name), "place": lambda: web(Desk("count4")),
           "mini": lambda: [mini.web(m) for m in mini.boards()], "control": lambda: control.pairs(control.read())}[what]()
    print(json.dumps(out, ensure_ascii=False, separators=(",", ":")))
    return 0


if __name__ == "__main__":
    sys.exit(main())

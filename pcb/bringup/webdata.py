"""网页上两个部件要的数据，写成 JSON。部件里没有一个自己的数，都从这里来。

    python3 webdata.py board count4      一块板：器件、焊盘、全部毛病、板子的图
    python3 webdata.py models            芯片、二极管、电源、万用表的数
    python3 webdata.py oven              炉子：格子、零件、曲线、限度
"""
import json
import sys

import atlas
import bench
import board
import chips
import circuit
import faults
import oven
import pick

NUMBERED = 40                                     # 有编号的板子到几号


def one(name):
    b = board.load(name)
    every = faults.everything(b)
    pads = [[p["ref"], p["pad"], *p["at"], *(p["size"] if p["angle"] % 180 == 0 else p["size"][::-1]), int(p["through"])] for p in b.pads if p["side"] == "F"]
    return {"name": name, "size": b.size, "parts": [[p.ref, p.value, p.kind, p.size, p.pins] for p in b.parts.values()], "nets": b.nets,
            "pads": pads, "faults": every, "numbered": [pick.which(b, every, n) for n in range(1, NUMBERED + 1)], "leds": atlas.LEDS[name],
            "svg": (board.OUT[name] / "front.svg").read_text(encoding="utf-8")}


def models():
    return {"vt": circuit.VT, "diodes": circuit.DIODES, "chips": chips.CHIPS, "power": chips.POWER, "lamps": chips.LAMPS, "counter": chips.COUNTER, "weak": chips.WEAK,
            "feed": bench.FEED, "ranges": bench.RANGES, "open": bench.OPEN, "fuse": bench.FUSE}


def furnace():
    nx, ny, parts, shade = oven.grid(board.load("g1"))
    copper = oven.COPPER
    return {"nx": nx, "ny": ny, "cell": oven.CELL, "step": oven.STEP, "room": oven.ROOM, "gap": oven.GAP, "ways": oven.WAYS, "paste": oven.PASTE,
            "recipes": [[w, lead, r] for (w, lead), r in oven.RECIPES.items()], "parts": parts, "shade": shade, "copper": copper,
            "bare": [1.6 * 2.0, 1.6e-3 * 0.8], "watch": oven.WATCH}


if __name__ == "__main__":
    what = sys.argv[1]
    print(json.dumps(one(sys.argv[2]) if what == "board" else models() if what == "models" else furnace(), ensure_ascii=False, separators=(",", ":")))

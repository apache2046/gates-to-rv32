#!/usr/bin/env python3
"""用 pcb/flow 的布线器当场布一块板，每谈判一轮印一行。

    route.py count4                 十几秒；core 要一两分钟
    route.py count4 --no-history    不记账：抢过的地方不会从此变贵
    route.py core --no-planes       把中间两层铜拿掉，地和电源也得用线去连
    route.py count4 --grid 0.2      格子粗一倍，快四倍

结果画成 build/route_<板名>.svg，用浏览器打开。
"""
from __future__ import annotations

import argparse
import json
import math
import sys
import time

from parts import HERE, Desk, router, walls


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("board", nargs="?", default="count4")
    ap.add_argument("--no-history", action="store_true")
    ap.add_argument("--no-planes", action="store_true")
    ap.add_argument("--grid", type=float)
    ap.add_argument("--rounds", type=int, default=150)
    ap.add_argument("--json", help="把结果也存成一个文件")
    a = ap.parse_args()
    desk = Desk(a.board)
    b = desk.b
    planes, vias = b.PLANES, b.VIAS
    if a.no_planes:                                    # 芯片肚子底下的散热孔改当插件的焊盘：线可以从反面接上去
        desk.board["pads"] += [{"ref": f"孔{k}", "pad": "1", "net": n, "side": s, "through": True, "at": [x, y],
                                "size": [d, d], "radius": d / 2, "angle": 0.0}
                               for k, (n, x, y, d, _) in enumerate(vias) for s in "FB"]
        planes, vias = {}, []
    t0 = time.time()
    w = walls.Walls(desk.board, desk.rules, b.PATTERNS, planes, vias, b.WIRES, a.grid or b.GRID)
    r = router.Router(w, b.HURRY)
    print(f"  {a.board}：{w.W} x {w.H} x 2 个格点，{len(r.nets)} 个网络", flush=True)
    if a.no_history:
        r.learn = 0.0
    ok = r.run(a.rounds)
    res = r.result()
    if a.no_planes:
        res["vias"] += [{"net": n, "at": [x, y], "size": d, "drill": h} for n, x, y, d, h in b.VIAS]
    import view                                        # pcb/flow/view.py
    (HERE / "build").mkdir(exist_ok=True)
    f = HERE / "build" / f"route_{a.board}.svg"
    f.write_text(view.draw(desk.board, res), encoding="utf-8")
    if a.json:
        (HERE / a.json).write_text(json.dumps({**res, "ok": ok}), encoding="utf-8")
    mm = sum(math.dist(t["a"], t["b"]) for t in res["tracks"])
    print(f"{'PASS' if ok else 'FAIL'}  {'全部布通' if ok else '没有布通'}：{mm:.0f} mm 线，{len(res['vias'])} 个过孔，"
          f"谈了 {len(r.log)} 轮，{time.time() - t0:.0f} s；图在 build/{f.name}")
    return 0 if ok else 1


if __name__ == "__main__":
    sys.exit(main())

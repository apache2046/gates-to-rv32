#!/usr/bin/env python3
"""布线以后还赢不赢：四道题，不限时间那一档，四方的网表用同一份脚本布局布线，从松到紧填，取最小的一块布得通的。要装 LibreLane。

    python3 layout.py run [几个一起跑]      跑一遍，写 data/layout.json 和 data/pic.json（十来分钟）
    python3 layout.py show                  只打印成绩

四方：照题目写的 RTL、换过的写法里最好的一份 RTL、书上网表的结构写成的式子（都由工具综合 604 次取最小），书上的网表。每一方都试两种摆法（有没有 improve_placement）、九种填充率。
布得通的从小到大排，一块一块过签核（Magic 和 KLayout 的规则、Netgen 的比对），取第一块通过的。太小的块会放不下阱接触，签核不放行。
bcd8 的 o[0] 就是 x[0]：一根线连着两只引脚，版图比对分不开。照流程的规矩，在中间插一只 buf_1，各方都插。
"""
from __future__ import annotations

import concurrent.futures as cf
import json
import os
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path[:0] = [str(HERE), str(HERE.parent / "lib"), str(HERE.parent / "structure")]
import arena as A  # noqa: E402
import cellnet as C  # noqa: E402

DATA, PIC = HERE / "data" / "layout.json", HERE / "data" / "pic.json"
FILL = (0.55, 0.62, 0.69, 0.75, 0.80, 0.85, 0.89, 0.92, 0.95)
SIDES = {"plain": "照题目写", "idea": "换种写法", "given": "给它书的结构", "book": "书上的网表"}


def through(m: dict) -> dict:
    """输出脚直接连着输入脚的，中间插一只缓冲器。"""
    ins = {b for p in m["ports"].values() if p["direction"] == "input" for b in p["bits"]}
    w = max(b for c in m["cells"].values() for bs in c["connections"].values() for b in bs if isinstance(b, int)) + 1
    m = {**m, "cells": dict(m["cells"]), "ports": {k: {**p, "bits": list(p["bits"])} for k, p in m["ports"].items()}}
    for k, p in m["ports"].items():
        for i, b in enumerate(p["bits"]):
            if p["direction"] == "output" and b in ins:
                m["cells"][f"through_{k}{i}"] = {"type": "sky130_fd_sc_hd__buf_1", "connections": {"A": [b], "X": [w]}}
                p["bits"][i] = w
                w += 1
    return m


def netlists(top: str) -> dict[str, dict]:
    import toolside
    out = {"book": C.read(A.NETS / f"{top}_0.v", top)}
    for side, plain in (("plain", True), ("idea", False)):
        stem = A.tool_best(top, 0, plain)[2]
        rows = toolside.sweep(f"arena_{stem}", [f"asic/hand/llm/rtl/{stem}.sv"], top)
        out[side] = min(rows, key=lambda r: (r["area"], r["delay"]))["net"]
    rows = [r for t in A.PROBLEMS[top][1] for r in toolside.sweep(f"given_{top}_{t}", [str((A.J.WORK / "llm" / "given" / f"{top}_{t}.sv").relative_to(C.ROOT))], top)]
    out["given"] = min(rows, key=lambda r: (r["area"], r["delay"]))["net"]
    return {k: through(m) for k, m in out.items()}


def one(job: tuple) -> dict:
    import pnr
    top, side, net, fill, improve = job
    os.nice(5)
    tag = f"llm_{top}_{side}_{round(fill * 100)}{'' if improve else '_even'}"
    try:
        r = pnr.run({"name": tag, "net": {**net, "top": top}, "util": fill, "period": 100000, "repair": False, "improve": improve, "tight": fill > 0.84, "pins": "free", "rc": "real", "iters": 30, "limit": 900})
    except Exception as e:                              # noqa: BLE001
        return {"top": top, "side": side, "fill": fill, "improve": improve, "error": str(e)[-200:]}
    keep = {k: r.get(k) for k in ("core", "util", "delay", "power", "wire", "drc", "cell_area", "error")}
    return {"top": top, "side": side, "fill": fill, "improve": improve, "tag": tag, **keep}


def run(jobs: int) -> int:
    import gds_read
    import pnr
    import signoff
    todo = [(top, side, net, f, i) for top in A.PROBLEMS for side, net in netlists(top).items() for f in FILL for i in (True, False)]
    with cf.ProcessPoolExecutor(jobs) as ex:
        rows = list(ex.map(one, todo))
    best, pics = [], {}
    for top in A.PROBLEMS:
        for side in SIDES:
            fit = sorted((r for r in rows if r["top"] == top and r["side"] == side and r.get("drc") == 0 and not r.get("error")), key=lambda r: (round(r["core"], 1), r["delay"]))
            for skipped, r in enumerate(fit):
                s = signoff.check(r["tag"])
                if s["drc"] == 0 and s["lvs"]:
                    break
                print(f"  {r['tag']}：{r['core']:.0f} µm²，签核没有通过（{'；'.join(s['why'][:1]) or '版图比对'}），换下一块", flush=True)
            r |= {"skipped": skipped, "magic": s["magic"], "klayout": len(s["klayout"]), "lvs": s["lvs"], "tried": sum(x["top"] == top and x["side"] == side for x in rows)}
            best.append(r)
            print(f"{top:<6}{side:<6} {r['core']:7.0f} µm²  {r['util'] * 100:.0f}%  {r['delay']:.0f} ps  线 {r['wire']:.0f} µm  规则 {s['drc']}，LVS {s['lvs']}", flush=True)
            pics.setdefault(top, {})[side] = {"core": r["core"], "delay": r["delay"], "rects": cells(pnr.OUT / r["tag"] / "out.def")}
    DATA.write_text(json.dumps(best, ensure_ascii=False, indent=1) + "\n", encoding="utf-8")
    PIC.write_text(json.dumps(pics, ensure_ascii=False) + "\n", encoding="utf-8")
    return show()


def cells(f: Path) -> list:
    """→ [[单元, x, y, 宽]]，µm。"""
    import re

    import pnr
    out, wide = [], pnr.widths()
    for _, kind, x, y in re.findall(r"^\s*- (\S+) (sky130_fd_sc_hd__\w+) .*?(?:PLACED|FIXED) \( (\d+) (\d+) \)", f.read_text(encoding="utf-8"), re.M):
        out.append([kind.split("__")[1], int(x) / 1000, int(y) / 1000, wide.get(kind, 1) * pnr.SITE])
    x0, y0 = min(r[1] for r in out), min(r[2] for r in out)
    return [[k, round(x - x0, 2), round(y - y0, 2), round(w, 2)] for k, x, y, w in out]


def show() -> int:
    rows = json.loads(DATA.read_text(encoding="utf-8"))
    print(A.pad("", 8) + A.pad("哪一方", 14) + A.pad("占地 µm²", 12) + A.pad("填充", 8) + A.pad("延迟 ps", 10) + A.pad("线长 µm", 10) + "签核")
    ok = True
    for i, r in enumerate(rows):
        good = r["magic"] == 0 and r["klayout"] == 0 and r["lvs"]
        ok &= good
        first = next(x for x in rows if x["top"] == r["top"])
        print(A.pad(r["top"] if r is first else "", 8) + A.pad(SIDES[r["side"]], 14) + A.pad(f"{r['core']:.0f}", 12) + A.pad(f"{100 * r['util']:.0f}%", 8) + A.pad(f"{r['delay']:.0f}", 10) + A.pad(f"{r['wire']:.0f}", 10) + ("通过" if good else "没有通过")
              + ("" if r is first else f"  {100 * (r['core'] / first['core'] - 1):+.0f}%") + (f"  （更小的 {r['skipped']} 块签核没有通过）" if r["skipped"] else ""))
    print(f"{'PASS' if ok else 'FAIL'}  每一方试 {rows[0]['tried']} 块，取签核通过的里面最小的：布线冲突 0，两套设计规则 0 处，版图和网表一致")
    return int(not ok)


if __name__ == "__main__":
    a = sys.argv[1:]
    sys.exit(run(int(a[1]) if len(a) > 1 else 3) if a[:1] == ["run"] else show())

"""译码器：把“没有人在乎”告诉工具，告诉打磨程序。

    python3 decoder.py show          四方的成绩：原来的 RTL、省着写的 RTL，各自综合；再各自打磨；每份网表重新证明一遍
    python3 decoder.py tool          两份 RTL 各综合几百次，存进 data/decoder.json
    python3 decoder.py polish [J]    从头打磨出 nets/decoder/ 里的网表，J 个进程

“没有人在乎”是用电路说的，不是用文字：在译码器后面接上 rtl/decoder_view.sv 里的 view，它把没有人用的位抹成 0。
打磨程序只要求 view 的输出不变，译码器自己的输出可以变。view 不算面积，也不算时间。
证明时也一样：两个译码器后面各接一个 view，对所有 2 的 32 次方条指令，view 的 51 个输出都相等。
"""
from __future__ import annotations

import concurrent.futures as cf
import copy
import json
import os
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path[:0] = [str(HERE), str(HERE.parent / "lib")]
import cellnet as C  # noqa: E402
import judge as J  # noqa: E402
import netcmp  # noqa: E402
import polish as Q  # noqa: E402
import toolside as T  # noqa: E402

PKG = ["cpu/common/alu_pkg.sv", "cpu/common/rv_pkg.sv"]
R = "asic/hand/structure/rtl/"
GOLD = "cpu/common/decoder.sv"
AIMS = (600, 700, 800, 1000, 1300, 100000)
SIDES = {"old": ("原来的 RTL", GOLD), "new": ("省着写的 RTL", R + "decoder__hand.sv")}


def join(a: dict, b: dict, wires: dict[str, list], prefix: str) -> tuple[dict, dict]:
    """把网表 b 接到 a 的几根线上。wires：{b 的输入端口: 线}。返回（改了线号的 b 的单元，它的输出端口）。"""
    top = max([x for c in a["cells"].values() for (x,) in c["connections"].values() if isinstance(x, int)] + [x for p in a["ports"].values() for x in p["bits"] if isinstance(x, int)] + [1])
    at: dict = {}
    for k, bits in wires.items():
        at.update(zip(b["ports"][k]["bits"], bits))

    def new(x):
        nonlocal top
        if not isinstance(x, int):
            return x
        if x not in at:
            top += 1
            at[x] = top
        return at[x]

    cells = {prefix + n: {"type": c["type"], "connections": {q: [new(x)] for q, (x,) in c["connections"].items()}} for n, c in b["cells"].items()}
    return cells, {k: [new(x) for x in p["bits"]] for k, p in b["ports"].items() if p["direction"] == "output"}


def watched(m: dict, view: dict, wires: dict[str, str]) -> tuple[dict, dict]:
    """给 m 接上看它的人。wires：{view 的输入端口: m 的输出端口}。返回可以交给 polish 的 (网表, ghost 单元)。"""
    m = copy.deepcopy(m)
    ghost, outs = join(m, view, {k: m["ports"][v]["bits"] for k, v in wires.items()}, "view_")
    m["ghost_out"] = [b for bits in outs.values() for b in bits]
    m["ghost_real"] = {b for v in wires.values() for b in m["ports"][v]["bits"]}
    return m, ghost


def clean(m: dict) -> dict:
    return {k: v for k, v in m.items() if not k.startswith("ghost")}


def same_view(m: dict) -> tuple[bool, str]:
    """网表后面接上 view，和原来的译码器后面接上 view，在 2^32 条指令上全都一样吗。"""
    w = Q.WORK / f"view_net_{os.getpid()}"
    v = C.write({**m, "top": "decoder"}, w.with_suffix(".v"))
    text = v.read_text(encoding="utf-8")
    shell = w.with_name(w.name + "_shell.sv")
    shell.write_text((HERE / "rtl/decoder_view.sv").read_text(encoding="utf-8").replace("decoder u_dec  (.insn, .ctrl, .imm);", "decoder u_dec (.insn (insn), .ctrl (ctrl), .imm (imm));"), encoding="utf-8")
    pkg = " ".join(str(C.ROOT / p) for p in PKG)
    a = netcmp.prepare(C.ROOT, f"{pkg} {C.ROOT / GOLD} {C.ROOT / (R + 'decoder_view.sv')}", w.with_suffix(".a.json"), None, "decoder_view")
    b = netcmp.prepare(C.ROOT, f"{pkg} {v} {shell}", w.with_suffix(".b.json"), str(C.LIB["tt"]), "decoder_view", mapped=True)
    ok, msg = netcmp.compare(C.ROOT, w, a, b)
    return ok, "；".join(msg)


def sweep(side: str) -> list[dict]:
    return T.sweep("decoder" if side == "old" else "decoder_hand", [*PKG, SIDES[side][1]], "decoder")


def tool() -> None:
    out = {"runs": 0, "sides": {}}
    for side, (say, _) in SIDES.items():
        rows = sweep(side)
        out["runs"] += rows[0]["runs"]
        out["sides"][side] = [{"how": r["how"], "area": round(r["area"], 2), "delay": round(r["delay"], 1), "cells": r["cells"]} for r in J.front(rows)]
        a, b = min(rows, key=lambda r: r["area"]), min(rows, key=lambda r: r["delay"])
        print(f"{say}：{rows[0]['runs']} 次综合，最小 {a['area']:.0f} µm²（{a['delay']:.0f} ps），最快 {b['delay']:.0f} ps（{b['area']:.0f} µm²）", flush=True)
    (HERE / "data").mkdir(exist_ok=True)
    (HERE / "data/decoder.json").write_text(json.dumps(out, ensure_ascii=False, indent=0) + "\n", encoding="utf-8")


def one(job: tuple) -> tuple:
    os.nice(5)
    side, m, view, t, care, seed = job
    if care:
        return side, t, Q.blocks(m, t, 0.4 if t else 0.0, 1500, 3000, seed, leaves=10, nodes=32, proof=False)
    g, ghost = watched(m, view, {"ctrl": "ctrl", "imm": "imm"})
    return side, t, clean(Q.blocks(g, t, 0.4 if t else 0.0, 1500, 3000, seed, leaves=11, nodes=36, ghost=ghost))


def polish(jobs: int) -> None:
    Q.binary(), Q.lib_file()
    view = min(T.sweep("dec_view", [*PKG, R + "decoder_view.sv"], "view", targets=(5000,), scripts=["map_a"]), key=lambda r: r["area"])["net"]
    todo = []
    for side in SIDES:
        rows = J.front(sweep(side))
        for t in [x if x < 100000 else 0 for x in AIMS]:
            fit = sorted((r for r in rows if not t or r["delay"] <= 1.3 * t), key=lambda r: r["area"])[:2] or rows[-1:]
            for r in fit:
                for seed in (1, 2):
                    todo += [(side, r["net"], view, t, False, seed)] + ([("care", r["net"], view, t, True, seed)] if side == "old" else [])
    print(len(todo), "次打磨", flush=True)
    with cf.ProcessPoolExecutor(jobs) as ex:
        rows = [{"side": s, "area": C.area(m), "delay": J.timing(m), "net": m} for s, _, m in ex.map(one, todo)]
    out = HERE / "nets/decoder"
    out.mkdir(parents=True, exist_ok=True)
    for f in out.glob("*.v"):
        f.unlink()
    for name, who in (("care", ("care",)), ("dontcare", ("old", "new"))):                  # 全都在乎的一方；告诉它哪些没有人在乎的一方
        keep = {}
        for t in AIMS:
            fit = [r for r in rows if r["side"] in who and r["delay"] <= t]
            if fit:
                r = min(fit, key=lambda r: (r["area"], r["delay"]))
                keep[id(r)] = r
        for r in keep.values():
            ok, say = same_view(r["net"])
            if not ok:
                sys.exit(say)
            C.write({**r["net"], "top": "decoder"}, out / f"{name}_{r['delay']:.0f}.v")
            print(f"  {name}_{r['delay']:.0f}（从{r['side']}出发）  {r['area']:.0f} µm²", flush=True)


def show() -> int:
    d = json.loads((HERE / "data/decoder.json").read_text(encoding="utf-8"))
    cols = {"原来的 RTL，工具": d["sides"]["old"], "省着写的 RTL，工具": d["sides"]["new"], "打磨，什么都不许变": [], "打磨，只管有人用的": []}
    good = True
    for f in sorted((HERE / "nets/decoder").glob("*.v")):
        m = C.read(f, "decoder")
        ok, say = same_view(m) if f.name.startswith("dont") else J.prove(m, [*PKG, GOLD], "decoder")
        good &= ok
        if not ok:
            print(f"{f.name}：{say}")
        cols["打磨，只管有人用的" if f.name.startswith("dont") else "打磨，什么都不许变"].append({"area": C.area(m), "delay": J.timing(m)})
    print("面积 µm² @ 延迟 ps，没有算连线（— 做不到）")
    print("  时间以内   原来的 RTL→工具  省着写的 RTL→工具  打磨，都不许变  打磨，只管有人用的")
    for t in AIMS:
        fit = [min((r for r in v if r["delay"] <= t), key=lambda r: r["area"], default=None) for v in cols.values()]
        print((f"  {'∞' if t == 100000 else t:>7}   " + "  ".join(f"{r['area']:>5.0f} @{r['delay']:<6.0f}  " if r else "    —         " for r in fit)).rstrip())
    print(f"{'PASS' if good else 'FAIL'}  {len(cols['打磨，什么都不许变'])} 份和原来的译码器完全相同，{len(cols['打磨，只管有人用的'])} 份接上 view 以后相同，对所有 2 的 32 次方条指令")
    return 0 if good else 1


if __name__ == "__main__":
    a = sys.argv[1:] or ["show"]
    if a[0] == "tool":
        tool()
    elif a[0] == "polish":
        polish(int(a[1]) if len(a) > 1 else 2)
    elif a[0] == "show":
        sys.exit(show())
    else:
        sys.exit(__doc__)

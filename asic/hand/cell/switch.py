"""开关模型：把晶体管当成开关，算一个单元在每种输入下输出什么。用来查“画的是不是想要的那个电路”。

版图对网表（LVS）只说明画出来的和写下来的一样。写下来的那一行本身错了，LVS 照样通过，设计规则也不会响。
"""
from __future__ import annotations

import itertools


def truth(devices: list[dict], ins: list[str], outs: list[str]) -> list[tuple[tuple, dict]]:
    """devices：[{"side": "N"|"P", "g", "d", "s"}]。→ [(输入, {输出: 0、1、"z" 没人驱动、"x" 短路})]。中间节点一起算，算到不变为止。"""
    rows = []
    for bits in itertools.product((0, 1), repeat=len(ins)):
        src = {"VPWR": 1, "VGND": 0, **dict(zip(ins, bits))}
        v: dict = dict(src)
        for _ in range(60):
            hot: dict[str, set] = {}
            for s, val in src.items():
                todo, seen = [s], {s}
                while todo:
                    at = todo.pop()
                    for d in devices:
                        if v.get(d["g"]) == (1 if d["side"] == "N" else 0) and at in (d["d"], d["s"]):
                            o = d["s"] if d["d"] == at else d["d"]
                            if o not in seen and o not in src:
                                seen.add(o)
                                todo.append(o)
                                hot.setdefault(o, set()).add(val)
            new = {**src, **{n: next(iter(h)) if len(h) == 1 else "x" for n, h in hot.items()}}
            if new == v:
                break
            v = new
        rows.append((bits, {o: v.get(o, "z") for o in outs}))
    return rows


def wrong(devices: list[dict], ins: list[str], func: dict[str, str]) -> list[str]:
    """func：{输出: Liberty 或 Python 的式子}。返回不对的地方，一行一处。"""
    bad = []
    for bits, got in truth(devices, ins, list(func)):
        for o, f in func.items():
            want = eval(f.replace("!", "~"), {}, dict(zip(ins, bits))) & 1
            if got[o] != want:
                bad.append(f"{' '.join(f'{p}={b}' for p, b in zip(ins, bits))}：{o} 应当是 {want}，画出来的" + {"z": "没有人驱动", "x": "电源和地短路"}.get(got[o], f"是 {got[o]}"))
    return bad

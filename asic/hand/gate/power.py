"""功耗，毛刺也算：带延迟仿真一串真实的输入，数每根线翻了几次，再交给 OpenSTA 按库里的功耗表算。

    p = power(m, vectors, order=["a", "b", "op"])        vectors：每个周期一个 {端口: 整数}
    {"power": µW, "calm": µW, "toggles": 每周期翻几次, "extra": 其中有几成是毛刺}

calm 是假想没有毛刺的功耗：每根线在一个周期里最多翻一次，只看稳定下来的值变没变。两个数一比，就知道毛刺占多少。
“每个周期”是 100 MHz 下的 10 ns；动态功耗和频率成正比，漏电几乎可以不计，所以换算成每次运算的能量就是 power / 100，单位 pJ。
"""
from __future__ import annotations

import hashlib
import json
import re
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path[:0] = [str(HERE), str(HERE.parent / "lib")]
import cellnet as C  # noqa: E402
import judge as J  # noqa: E402
import tune as T  # noqa: E402

PERIOD = 10.0


def truth(short: str) -> list[int]:
    """一个单元每个输出的真值表：第 v 位是输入组合 v 下的输出，v 的第 i 位是第 i 只输入脚。"""
    c, ins = C.SHORT[short], C.INS[short]
    out = []
    for q in C.OUTS[short]:
        f = next(p["function"] for p in c["pins"] if p["name"] == q)
        code = compile(re.sub(r"\b([A-Z]\w*)\b", r"v['\1']", f.replace("!", "~").replace("+", "|").replace("'", "")), f, "eval")
        out.append(sum((eval(code, {"v": {p: v >> i & 1 for i, p in enumerate(ins)}}) & 1) << v for v in range(1 << len(ins))))
    return out


def simulate(m: dict, vectors: list[dict], arrive: dict | None = None, wire=(0.0, 0.0)) -> tuple[dict, dict, dict]:
    """返回 ({线: 翻了几次}, {线: 高了多少 ns}, 总计)。arrive：{线: ps}，这根输入每个周期晚到多少。"""
    p = T.Problem(m, bufs=False, wire=wire, spare=0, arrive=arrive)
    ins = [(k, i, b) for k, q in m["ports"].items() if q["direction"] == "input" for i, b in enumerate(q["bits"]) if b in p.num]
    tables = "\n".join(" ".join(map(str, truth(C.INFO[t]["short"]))) for t, _ in sorted(p.index.items(), key=lambda x: x[1]))
    rows = "\n".join("".join(str(v[k] >> i & 1) for k, i, _ in ins) for v in vectors)
    out = p.run("glitch", f"{tables}\n{len(ins)} {len(vectors)} {PERIOD}\n" + "\n".join(f"{p.num[b]} {(arrive or {}).get(b, 0.0) / 1000}" for _, _, b in ins) + f"\n{rows}\n")
    w = out[0].split()
    if int(w[4]):
        raise RuntimeError(f"仿真结束时有 {w[4]} 个单元的输出和输入对不上")
    back = {v: k for k, v in p.num.items()}
    rows = [x.split() for x in out[1:] if x]
    still = calm(m, vectors)
    for a, _, _, s in rows:                                             # 稳定下来的值，和 judge.value 不带延迟算出来的必须处处一样
        if back[int(a)] in still and still[back[int(a)]] != int(s):
            raise RuntimeError(f"线 {back[int(a)]}：带延迟的仿真和不带延迟的对不上")
    return {back[int(a)]: int(b) for a, b, _, _ in rows}, {back[int(a)]: float(c) for a, _, c, _ in rows}, {"ns": float(w[1]), "settle_ps": 1000 * float(w[2]), "eaten": int(w[3])}


def calm(m: dict, vectors: list[dict]) -> dict:
    """假如没有延迟：每根线只看相邻两个周期稳定下来的值变没变。"""
    ports = {k: len(p["bits"]) for k, p in m["ports"].items() if p["direction"] == "input"}
    n = len(vectors)
    val = {"0": 0, "1": (1 << n) - 1}
    for k, w in ports.items():
        for i in range(w):
            val[m["ports"][k]["bits"][i]] = sum((v[k] >> i & 1) << j for j, v in enumerate(vectors))
    full = {**m, "ports": {**{k: p for k, p in m["ports"].items() if p["direction"] == "input"},
                           "all": {"direction": "output", "bits": sorted({b for c in m["cells"].values() for q, (b,) in c["connections"].items() if q in C.OUTS[C.INFO[c["type"]]["short"]]}, key=str)}}}
    out = J.value(full, {k: [val[b] for b in m["ports"][k]["bits"]] for k in ports}, (1 << n) - 1)["all"]
    val.update(zip(full["ports"]["all"]["bits"], out))
    mask = (1 << (n - 1)) - 1
    return {b: bin((v ^ (v >> 1)) & mask).count("1") for b, v in val.items() if isinstance(b, int)}


def sta_power(m: dict, toggles: dict, high: dict | None, ns: float, tag: str) -> float:
    """每根线的翻转次数写成 set_power_activity，让 OpenSTA 查库里的内部功耗表和负载。"""
    m = {**m, "cells": {f"u{k}": c for k, c in enumerate(m["cells"].values())}}      # 工具起的名字里有 $ 和方括号，Tcl 认不得，换成简单的
    d = J.WORK / "sta" / ("p" + hashlib.sha256(json.dumps(m["cells"], sort_keys=True).encode()).hexdigest()[:12])
    d.mkdir(parents=True, exist_ok=True)
    C.write(m, d / "net.v")
    act = []
    port = {b: (f"{k}[{i}]" if len(p["bits"]) > 1 else k) for k, p in m["ports"].items() if p["direction"] == "input" for i, b in enumerate(p["bits"])}
    for b, name in port.items():
        act.append(f"set_power_activity -input_ports [get_ports {{{name}}}] -density {toggles.get(b, 0) / ns:.6g} -duty {(high or {}).get(b, ns / 2) / ns:.4f}")
    for i, c in m["cells"].items():
        for q in C.OUTS[C.INFO[c["type"]]["short"]]:
            b = c["connections"].get(q, [None])[0]
            if isinstance(b, int):
                act.append(f"set_power_activity -pins [get_pins {{{i}/{q}}}] -density {toggles.get(b, 0) / ns:.6g} -duty {(high or {}).get(b, ns / 2) / ns:.4f}")
    return J.sta_run(d, "net.v", m.get("top", "top"), extra="\n".join(act), activity=0.0, tag=tag)["power"]


def power(m: dict, vectors: list[dict], arrive: dict | None = None, wire=(0.0, 0.0)) -> dict:
    tog, high, info = simulate(m, vectors, arrive, wire)
    still = calm(m, vectors)
    n = len(vectors) - 1
    a, b = sum(tog.values()), sum(still.get(k, 0) for k in tog)
    return {"power": sta_power(m, tog, high, info["ns"], "glitch"), "calm": sta_power(m, still, None, info["ns"], "calm"), "toggles": a / n, "still": b / n, "extra": 1 - b / a if a else 0.0, **info}


def main(block: str) -> None:
    """每一方在同一个目标延迟下的赢家，喂同一串操作数。--sides：工具的几方也算（要先在这台机器上跑过 compare.py）。

    ALU：操作数从处理器里录，到达时间也照处理器里量的。乘法器：课程的程序很少做乘法，录不到多少，用 400 对随机的 32 位数，有符号、无符号随机，所有输入同时到。
    """
    if block == "alu_core":
        import context
        import trace
        v, late, top, points = trace.vectors(), context.load("core_trap")["arrive"], "alu", (1600, 2500, 4000)
    else:
        import random
        r = random.Random(7)
        v, late, top, points = [{"a": r.getrandbits(32), "b": r.getrandbits(32), "sa": r.getrandbits(1), "sb": r.getrandbits(1)} for _ in range(400)], None, "mul32", (5000, 8000)
    sides = list(dict.fromkeys(r["side"] for r in json.loads((HERE / f"data/{block}.json").read_text(encoding="utf-8"))["rows"]))
    pad = lambda x, n: x + " " * (n - sum(2 if ord(c) > 0x2e80 else 1 for c in x))
    print(f"{len(v)} 个周期，100 MHz，单位 µW\n{pad('', 24)}  目标 ps  面积 µm²    功耗  没有毛刺时  毛刺占翻转的")
    for at in points:
        for k, s in enumerate(sides):
            f = HERE / "nets" / f"{block}_hand_{at}.v" if s == "手工" else HERE / "build/best" / f"{block}_tool{k}_{at}.v"
            if not f.exists() or s != "手工" and "--sides" not in sys.argv:
                continue
            m = C.read(f, top)
            p = power(m, v, arrive={b: late[f"{q}[{i}]"] for q in ("a", "b", "op") for i, b in enumerate(m["ports"][q]["bits"])} if late else None)
            print(f"{pad(s, 24)}{at:>9}{C.area(m):>10.0f}{p['power']:>8.0f}{p['calm']:>12.0f}{100 * p['extra']:>12.0f}%", flush=True)


if __name__ == "__main__":
    main({"alu": "alu_core", "mul": "mul"}[sys.argv[1]]) if sys.argv[1:2] in (["alu"], ["mul"]) else sys.exit(__doc__)

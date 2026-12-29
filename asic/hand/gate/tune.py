"""调大小号：把 cellnet 的网表交给 tune.cpp，在一串目标延迟下各拿回一份尽量小的网表。手工的网表和工具综合的网表都用它调，谁也不吃亏。

    rows = tune(m, [900, 1000, 1200, 1500, 2000])      目标延迟，ps；从松到紧自动排好
    rows[0] → {"target": 900, "delay": 898.7, "area": 2101.3, "net": 网表, "cells": 312}

改动只有四种：换大小号、对调等价的输入脚、插或拆缓冲器、让一个负载改接同一个信号的另一根线。功能不会变；调完照样要用 judge.check、judge.prove 查一遍。
"""
from __future__ import annotations

import copy
import hashlib
import itertools
import os
import subprocess
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parent / "lib"))
import cellnet as C  # noqa: E402
import judge as J  # noqa: E402
import libview  # noqa: E402

BUILD = HERE / "build"
FAMILY: dict[str, list[dict]] = {}
for _c in sorted(C.library()["cells"], key=lambda c: (c["drive"] or 0, c["name"])):
    if _c["kind"] == "comb" and _c["drive"] is not None and _c["arcs"] and not _c["short"].startswith(("lpflow", "clk", "dly", "probe", "bufbuf", "bufinv")):
        FAMILY.setdefault(_c["base"], []).append(_c)
_same: dict[str, list[tuple[int, int]]] = {}


_exe: dict[str, str] = {}


def binary(name: str = "tune") -> str:
    """需要时编译。文件名里带着源文件的指纹：有长任务在跑的时候改源文件，跑着的那个照旧用它自己的一份。"""
    if name not in _exe:
        src = HERE / f"{name}.cpp"
        exe = BUILD / f"{name}_{hashlib.sha256(src.read_bytes() + (HERE / 'core.hpp').read_bytes()).hexdigest()[:10]}"
        if not exe.exists():
            BUILD.mkdir(parents=True, exist_ok=True)
            tmp = exe.with_name(f"{exe.name}.{os.getpid()}")
            subprocess.run(["c++", "-O3", "-std=c++17", "-o", str(tmp), str(src)], check=True)
            tmp.replace(exe)
        _exe[name] = str(exe)
    return _exe[name]


def same_pins(base: str) -> list[tuple[int, int]]:
    """哪些输入脚两两可以对调：在真值表上试出来的。"""
    if base not in _same:
        ins, outs = C.INS[FAMILY[base][0]["short"]], C.OUTS[FAMILY[base][0]["short"]]
        n = 1 << len(ins)

        def table(order):
            m = {"ports": {**{q: {"direction": "input", "bits": [i]} for i, q in enumerate(ins)}, **{"o" + q: {"direction": "output", "bits": [90 + i]} for i, q in enumerate(outs)}},
                 "cells": {"u": {"type": FAMILY[base][0]["name"], "connections": {**{q: [order[i]] for i, q in enumerate(ins)}, **{q: [90 + i] for i, q in enumerate(outs)}}}}}
            return J.value(m, {q: [sum(((v >> i) & 1) << v for v in range(n))] for i, q in enumerate(ins)}, (1 << n) - 1)
        ref, _same[base] = table(range(len(ins))), []
        for i, j in itertools.combinations(range(len(ins)), 2):
            o = list(range(len(ins)))
            o[i], o[j] = j, i
            if table(o) == ref:
                _same[base].append((i, j))
    return _same[base]


_text: dict = {}


def library_text(bases: tuple[str, ...], corner: str = "tt") -> tuple[str, dict[str, int]]:
    """用到的几族单元写成 core.hpp 读的样子。返回文本，和每种单元的编号。"""
    if (bases, corner) in _text:
        return _text[(bases, corner)]
    lib = {c["name"]: c for c in C.library(corner)["cells"]}
    tabs, num, types, index = [], {}, [], {}

    def tab(t) -> int:
        k = str((t["idx1"], t["idx2"], t["rows"]))
        if k not in num:
            num[k] = len(tabs)
            tabs.append(f"{len(t['idx1'])} {len(t['idx2'])} " + " ".join(f"{x:.9g}" for x in [*t["idx1"], *t["idx2"], *(v for r in t["rows"] for v in r)]))
        return num[k]
    for f, base in enumerate(bases):
        ins, outs = C.INS[FAMILY[base][0]["short"]], C.OUTS[FAMILY[base][0]["short"]]
        for c in (lib[x["name"]] for x in FAMILY[base]):
            pin, arcs = {p["name"]: p for p in c["pins"]}, []
            for a in c["arcs"]:
                if a["type"] in libview.DELAY_TYPES and a["type"] not in ("clear", "preset", "three_state_disable", "three_state_enable") and "cell_rise" in a["tables"]:
                    t = a["tables"]
                    arcs.append(f"{ins.index(a['related_pin'])} {outs.index(a['pin'])} {dict(positive_unate=0, negative_unate=1).get(a['sense'], 2)} "
                                f"{tab(t['cell_rise'])} {tab(t['rise_transition'])} {tab(t['cell_fall'])} {tab(t['fall_transition'])}")
            index[c["name"]] = len(types)
            types.append(f"{c['short']} {c['area']} {c['drive']} {f} {len(ins)} {len(outs)} {len(arcs)} " + " ".join(str(pin[q]["capacitance"]) for q in ins) + " "
                         + " ".join(str(pin[q]["max_capacitance"] or 9) for q in outs) + "\n" + "\n".join(arcs))
    out = [f"lib {len(types)} {len(tabs)}", *tabs, *types, str(len(bases))]
    for base in bases:
        s = same_pins(base)
        out.append(f"{len(FAMILY[base])} {len(s)} " + " ".join(str(index[c["name"]]) for c in FAMILY[base]) + " " + " ".join(f"{i} {j}" for i, j in s))
    _text[(bases, corner)] = "\n".join(out), index
    return _text[(bases, corner)]


def plain(m: dict) -> dict:
    """延迟门、bufbuf、bufinv、时钟缓冲器没有一整套大小号，这里调不了。它们的功能就是缓冲器或反相器，换成同样大小的 buf、inv 再调。

    别的不认识的组合单元报错。不能悄悄跳过：它的输出会被当成 0 时刻就到，整份网表看上去比实际快。"""
    out = {}
    for i, c in m["cells"].items():
        x = C.INFO.get(c["type"])
        if x and x["kind"] == "comb" and x["base"] not in FAMILY and x["base"] != "conb":
            to = "buf" if x["base"].startswith(("dly", "bufbuf", "clkbuf", "clkdlybuf")) else "inv" if x["base"].startswith(("bufinv", "clkinv")) else ""
            if not to:
                raise ValueError(f"调大小号的程序不认识 {x['short']}")
            size = min((s for s in FAMILY[to]), key=lambda s: abs((s["drive"] or 1) - (x["drive"] or 1)))
            c = {"type": next(k for k, v in C.INFO.items() if v is size or v["short"] == size["short"]), "connections": c["connections"]}
        out[i] = c
    return {**m, "cells": out}


class Problem:
    """一份网表写成文本，再把 C++ 程序给的结果装回网表。

    arrive：{线: ps}，这根输入线晚到多少；late：{线: ps}，这个输出后面还要用掉多少时间；load：{线: fF}，输出的负载（默认 5 fF）；slew：{线: ns}；
    wire：(每根线 fF, 每个负载再加 fF)，连线的粗略估计；keep：不许动的实例；more：另外要用到的几族单元。"""

    def __init__(self, m: dict, arrive=None, late=None, load=None, slew=None, wire=(0.0, 0.0), keep=(), corner: str = "tt", bufs: bool = True, seed: int = 1, more=(), spare: int | None = None):
        m = plain(m)
        P, self.m = C.PDK, m
        self.cells = {i: c for i, c in m["cells"].items() if c["type"] in C.INFO and C.INFO[c["type"]]["kind"] == "comb" and C.INFO[c["type"]]["base"] in FAMILY}
        self.bases = tuple(dict.fromkeys([C.INFO[c["type"]]["base"] for c in self.cells.values()] + ["buf", *more]))
        text, self.index = library_text(self.bases, corner)
        self.back = {v: k for k, v in self.index.items()}
        self.names, self.num = list(self.cells), {}
        lines, driven = [], set()
        for i in self.names:
            c = self.cells[i]
            s, k = FAMILY[C.INFO[c["type"]]["base"]][0]["short"], c["connections"]
            outs = [self.wid(k[q][0]) if k.get(q) else self.wid(-1 - len(self.num)) for q in C.OUTS[s]]
            driven |= set(outs)
            lines.append(f"{self.index[c['type']]} {int(i in keep)} " + " ".join(str(self.wid(k[q][0])) for q in C.INS[s]) + " " + " ".join(map(str, outs)))
        self.ports = [(k, j, b) for k, p in m["ports"].items() if p["direction"] == "output" for j, b in enumerate(p["bits"])]
        ends = [self.wid(b) for _, _, b in self.ports]
        nets = ["-1e9 0 0"] * len(self.num)
        for b, k in self.num.items():
            if k not in driven:
                nets[k] = f"{(arrive or {}).get(b, 0.0) / 1000:.6f} {(slew or {}).get(b, P['slew'])} 0"
        spare = spare if spare is not None else max(60, len(self.cells) // 4) if bufs else 1
        self.text = text + f"\n{self.bases.index('buf')} {len(self.num)} {len(self.cells)} {len(self.ports)} {spare} {wire[0] / 1000} {wire[1] / 1000} {seed}\n" \
            + "\n".join(nets) + "\n" + "\n".join(lines) + "\n" + "\n".join(f"{e} {(load or {}).get(b, P['load_ff']) / 1000} {(late or {}).get(b, 0.0) / 1000}" for e, (_, _, b) in zip(ends, self.ports)) + "\n"
        self.top = max([b for b in self.num if isinstance(b, int)] + [2])

    def wid(self, b) -> int:
        return self.num.setdefault(b, len(self.num)) if isinstance(b, int) else -1

    def run(self, exe: str, more: str) -> list[str]:
        r = subprocess.run([binary(exe)], input=self.text + more, capture_output=True, text=True)
        if r.returncode:
            raise RuntimeError(f"{exe}：{r.returncode} {r.stderr[-500:]}")
        return r.stdout.split("\n")

    def rebuild(self, lines: list[str], ports: str) -> dict:
        """lines：每个单元一行“编号 型号 输入线… 输出线…”。编号超出原来个数的是新插进来的。"""
        wires = {k: b for b, k in self.num.items()}
        new = lambda k: wires.setdefault(k, self.top + 1 + k)
        res = {**self.m, "ports": copy.deepcopy(self.m["ports"]), "netnames": copy.deepcopy(self.m["netnames"]), "cells": {i: c for i, c in self.m["cells"].items() if i not in self.cells}}
        for x in lines:
            q = list(map(int, x.split()))
            t = self.back[q[1]]
            inst = self.names[q[0]] if q[0] < len(self.names) else f"tb{q[0]}"
            old, s = self.m["cells"].get(inst, {}).get("connections", {}), C.INFO[t]["short"]
            res["cells"][inst] = {"type": t, "connections": {p: [new(k)] if k >= 0 else list(old[p]) for p, k in zip([*C.INS[s], *C.OUTS[s]], q[2:]) if k >= 0 or p in old}}
        for (k, j, b), e in zip(self.ports, map(int, ports.split()[1:])):
            res["ports"][k]["bits"][j] = new(e) if e >= 0 else b
            if k in res["netnames"]:
                res["netnames"][k]["bits"] = res["ports"][k]["bits"]
        return res


def tune(m: dict, targets: list[float], moves: float = 400_000, bufs: bool = True, t0: float = 6.0, t1: float = 0.25, laps: int = 2, **k) -> list[dict]:
    p, targets = Problem(m, bufs=bufs, **k), sorted(targets, reverse=True)
    src, at, out = p.run("tune", f"{moves} {t0} {t1} {laps} {int(bufs)} {len(targets)} " + " ".join(f"{t / 1000:.6f}" for t in targets) + "\n"), 1, []
    while at < len(src) and src[at].startswith("point"):
        w = src[at].split()
        at += 1
        if w[2] == "none":
            continue
        n = int(w[4])
        res = p.rebuild(src[at:at + n], src[at + n])
        at += n + 1
        out.append({"target": 1000 * float(w[1]), "delay": 1000 * float(w[2]), "area": C.area(res), "net": res, "cells": len(res["cells"])})
    return out[::-1]


def start(m: dict, **k) -> tuple[float, float]:
    """tune.cpp 自己算的初始延迟和面积，拿来和 judge.timing 对账。"""
    w = Problem(m, **k).run("tune", "0 1 1 1 0 1 1000000\n")[0].split()
    return 1000 * float(w[1]), float(w[2])

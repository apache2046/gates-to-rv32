"""一个单元一个单元地搭网表。

    from cellnet import Net
    n = Net("add4", a=("input", 4), b=("input", 4), s=("output", 5))      顶层名字和端口：方向、位宽
    c = "0"                                                                常数写成 "0"、"1"
    for i in range(4):
        n.s[i], c = n.fa_1(n.a[i], n.b[i], c)                              单元名当函数用；输入按库里的次序给，输出按次序返回
    n.s[4] = c
    n.write("build/add4.v")

单元的短名就是去掉 sky130_fd_sc_hd__ 以后的那一截。输入也可以写名字：n.a21oi_1(A1=x, A2=y, B1=z)。
想给单元起个看得懂的名字，加 name="carry3"；不写就是 u 加编号加单元名。
同一份网表在内存里是 Yosys 的 JSON 那种样子（module()），时序、摆放、布线几个程序都认它。
"""
from __future__ import annotations

import json
import subprocess
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[2]
sys.path.insert(0, str(ROOT / "tools"))
import libview  # noqa: E402
import pdks  # noqa: E402
from env import tool_env  # noqa: E402

PDK = pdks.get("sky130")
libview.P = PDK
LIB = {c: pdks.corner_file(PDK, c) for c in ("tt", "ss", "ff")}
if not LIB["tt"].exists():
    sys.exit(f"没有找到 sky130 的标准单元库，请先在课程根目录运行：{PDK['setup']}")
_lib = {}


def library(corner: str = "tt") -> dict:
    if corner not in _lib:
        _lib[corner] = libview.load(LIB[corner])
    return _lib[corner]


INFO = {c["name"]: c for c in library()["cells"]}
SHORT = {c["short"]: c for c in library()["cells"]}
INS = {c["short"]: [p["name"] for p in c["pins"] if p["direction"] == "input"] for c in library()["cells"]}
OUTS = {c["short"]: [p["name"] for p in c["pins"] if p["direction"] == "output"] for c in library()["cells"]}


class Net:
    def __init__(self, top: str, **ports):
        self._top, self._n, self.cells, self.ports = top, 1, {}, {}
        for name, (way, width) in ports.items():
            bits = [self.wire() for _ in range(width)] if way == "input" else [None] * width
            self.ports[name] = {"direction": way, "bits": bits}
            setattr(self, name, bits)

    def wire(self) -> int:
        self._n += 1
        return self._n

    def wires(self, n: int) -> list[int]:
        return [self.wire() for _ in range(n)]

    def __getattr__(self, cell: str):
        if cell.startswith("__") or cell not in SHORT:
            raise AttributeError(f"库里没有单元 {cell}")
        return lambda *a, **k: self.cell(cell, *a, **k)

    def cell(self, short: str, *ins, name: str | None = None, out=None, **pins):
        """放一个单元，返回它的输出（只有一个就直接返回，几个就返回一串）。out= 可以指定输出接到哪根已有的线上，做反馈时要用。"""
        want, have = INS[short], dict(pins)
        for p, b in zip([q for q in want if q not in pins], ins):
            have[p] = b
        if set(have) != set(want) or len(ins) + len(pins) != len(want):
            raise ValueError(f"{short} 的输入是 {want}，给的是 {list(pins) or ''} {len(ins)} 个")
        if any(b is None for b in have.values()):
            raise ValueError(f"{short}（{name}）有一个输入还没有值")
        given = list(out) if isinstance(out, (list, tuple)) else [out] if out is not None else []
        new = {p: given[i] if i < len(given) and given[i] is not None else self.wire() for i, p in enumerate(OUTS[short])}
        inst = name or f"u{len(self.cells)}_{short}"
        if inst in self.cells:
            raise ValueError(f"有两个单元都叫 {inst}")
        self.cells[inst] = {"type": pdks.full_of(PDK, short), "connections": {p: [b] for p, b in {**have, **new}.items()}}
        r = list(new.values())
        return r[0] if len(r) == 1 else r

    def drop_unused(self) -> int:
        """去掉没有人用它输出的单元，一直到去不动为止。返回去掉了几个。"""
        n = 0
        while True:
            used = {b for p in self.ports.values() if p["direction"] == "output" for b in p["bits"]}
            for c in self.cells.values():
                s = pdks.short_of(PDK, c["type"])
                used |= {c["connections"][p][0] for p in INS[s]}
            dead = [i for i, c in self.cells.items() if OUTS[pdks.short_of(PDK, c["type"])] and not any(c["connections"][p][0] in used for p in OUTS[pdks.short_of(PDK, c["type"])])]
            if not dead:
                return n
            n += len(dead)
            for i in dead:
                del self.cells[i]

    def tie(self) -> None:
        """常数在版图里要由 conb_1 接出来，不能直接接电源轨。整个网表共用一个，每个常数一只脚。"""
        used = {b for c in self.cells.values() for b, in c["connections"].values()} | {b for p in self.ports.values() for b in p["bits"]}
        if not used & {"0", "1"}:
            return
        lo, hi = self.wire(), self.wire()
        new = {"0": lo, "1": hi}
        for c in self.cells.values():
            for p, (b,) in c["connections"].items():
                c["connections"][p] = [new.get(b, b)]
        for p in self.ports.values():
            p["bits"][:] = [new.get(b, b) for b in p["bits"]]
        self.cells["tie"] = {"type": pdks.full_of(PDK, "conb_1"), "connections": {k: [new[v]] for k, v in (("HI", "1"), ("LO", "0")) if new[v] in {b for c in self.cells.values() for b, in c["connections"].values()} | {b for p in self.ports.values() for b in p["bits"]}}}

    def module(self) -> dict:
        for name, p in self.ports.items():
            if None in p["bits"]:
                raise ValueError(f"输出 {name}[{p['bits'].index(None)}] 没有接")
        self.tie()
        names = {k: {"bits": v["bits"], "hide_name": 0} for k, v in self.ports.items()}
        return {"attributes": {"top": "1"}, "top": self._top, "ports": self.ports, "cells": self.cells, "netnames": names}

    def area(self) -> float:
        return area(self.module())

    def write(self, path) -> Path:
        return write(self.module(), path)


# ───────────────────────── 读、写、统计 ─────────────────────────
def area(m: dict) -> float:
    return sum(INFO[c["type"]]["area"] or 0 for c in m["cells"].values() if c["type"] in INFO)


def count(m: dict) -> dict[str, int]:
    out: dict[str, int] = {}
    for c in m["cells"].values():
        s = pdks.short_of(PDK, c["type"])
        out[s] = out.get(s, 0) + 1
    return dict(sorted(out.items(), key=lambda x: -x[1]))


def _yosys(script: str) -> None:
    r = subprocess.run(["yosys", "-q", "-p", script], env=tool_env(), stdin=subprocess.DEVNULL, capture_output=True, text=True, errors="replace")
    if r.returncode:
        raise RuntimeError((r.stdout + r.stderr)[-1200:])


def faults(m: dict) -> list[str]:
    """每根线恰好要有一个驱动。等价检查和 LVS 都看不见这种错：两个门推同一根线，Yosys 挑其中一个来算，照样说“相等”；版图和网表错得一样，LVS 也说一致。"""
    src: dict = {}
    loose = set()                                    # 三态门的输出：同一根线上可以有好几个，只要都是三态门
    for i, c in m["cells"].items():
        outs = OUTS.get(pdks.short_of(PDK, c["type"]))
        if pdks.short_of(PDK, c["type"]).startswith(("ebuf", "einv", "hand__rf4r2")):          # 最后一个是 ../cell 自己画的存储单元，两个读口都是三态的
            loose |= {f"{i}.{p}" for p in outs or ()}
        for p, bits in c["connections"].items():
            if outs is not None and p in outs:
                for b in bits:
                    src.setdefault(b, []).append(f"{i}.{p}")
    for k, p in m["ports"].items():
        if p["direction"] == "input":
            for b in p["bits"]:
                src.setdefault(b, []).append(f"输入 {k}")
    known = all(pdks.short_of(PDK, c["type"]) in OUTS for c in m["cells"].values())          # 有库外的单元（宏、自己画的）时，不知道它推哪些线，只查重复的
    out = [f"{'、'.join(v[:3])} 推的是同一根线" for b, v in src.items() if len(v) > 1 and isinstance(b, int) and not loose.issuperset(v)]
    if known:
        out += [f"输出 {k} 没有东西推" for k, p in m["ports"].items() if p["direction"] == "output" for b in p["bits"] if isinstance(b, int) and b not in src]
    return out


def own_names(m: dict) -> dict:
    """线的名字跟着引脚走：引脚换接到别的线上以后，旧线不能还叫引脚的名字，不然读网表的工具会把两根线并成一根。"""
    names = {}
    for k, w in m["netnames"].items():
        p = m["ports"].get(k)
        names[k if p is None or p["bits"] == w["bits"] else f"{k}_old"] = w
    return {**names, **{k: {"bits": p["bits"], "hide_name": 0} for k, p in m["ports"].items()}}


def write(m: dict, path) -> Path:
    """写成 Verilog 网表。实例名、端口都保留。一根线有两个驱动的，不写。"""
    if bad := faults(m):
        raise ValueError(f"网表有错，{len(bad)} 处：" + "；".join(bad[:4]))
    m = {**m, "netnames": own_names(m)}
    path = Path(path).resolve()
    path.parent.mkdir(parents=True, exist_ok=True)
    js, top = path.with_suffix(".net.json"), m.get("top", "top")
    js.write_text(json.dumps({"modules": {top: {k: m[k] for k in ("attributes", "ports", "cells", "netnames")}}}), encoding="utf-8")
    _yosys(f"read_liberty -lib -ignore_miss_func {LIB['tt']}; read_json {js}; hierarchy -top {top}; write_verilog -noattr -noexpr -nohex -nodec {path}")
    js.unlink()
    return path


def read(path, top: str, extra_lib: list | None = None) -> dict:
    """读一份门级网表（.v）。里面例化的子模块会先打平。"""
    path = Path(path).resolve()
    js = path.with_suffix(f".{top}.read.json")
    libs = "".join(f"read_liberty -lib -ignore_miss_func {x}; " for x in [LIB["tt"], *(extra_lib or [])])
    _yosys(f"{libs}read_verilog {path}; hierarchy -top {top}; flatten; write_json {js}")
    mods = json.loads(js.read_text(encoding="utf-8"))["modules"]
    js.unlink()
    m = next(x for x in mods.values() if int(str(x["attributes"].get("top", "0")), 2))
    return {"attributes": {"top": "1"}, "top": top, "ports": m["ports"], "netnames": m["netnames"],
            "cells": {n.replace("\\", ""): {"type": c["type"], "connections": c["connections"]} for n, c in m["cells"].items() if not c["type"].startswith("$")}}

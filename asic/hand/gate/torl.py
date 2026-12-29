"""第三方：把手工网表的结构原样写成 RTL，一个单元一行 assign，再交给工具综合。

这样能分清赢在哪里：工具拿到同样的结构以后追上来的那部分，是结构的功劳；还差的那部分，是选单元、调大小的功劳。
"""
from __future__ import annotations

import re
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parent / "lib"))
from cellnet import INFO  # noqa: E402

EXPR = {"fa_1": {"COUT": "A & B | CIN & (A ^ B)", "SUM": "A ^ B ^ CIN"}, "ha_1": {"COUT": "A & B", "SUM": "A ^ B"}}


def func(cell: dict, pin: dict) -> str:
    """单元的功能，写成人会写的样子：库里给的是展开的乘积之和，这里改成反相一次的形式。"""
    base = cell["base"]
    if base in ("fa", "ha"):
        return EXPR[base + "_1"][pin["name"]]
    if base in ("xor2", "xnor2"):
        return ("~" if base == "xnor2" else "") + "(A ^ B)"
    if base in ("inv", "buf"):
        return "~A" if base == "inv" else "A"
    m = re.match(r"^(a|o)([1-4]+)(o|a)(i?)$", base)
    if m:                                                              # a21oi：两个相与，再和一个相或，取反
        inner, outer = ("&", "|") if m[1] == "a" else ("|", "&")
        groups = ["(" + f" {inner} ".join(f"{'ABCD'[g]}{k + 1}" for k in range(int(n))) + ")" for g, n in enumerate(m[2])]
        return ("~" if m[4] else "") + "(" + f" {outer} ".join(groups) + ")"
    m = re.match(r"^(nand|nor|and|or)(\d)$", base)
    if m:
        return ("~" if m[1][0] == "n" else "") + "(" + (" & " if "and" in m[1] else " | ").join("ABCD"[:int(m[2])]) + ")"
    return pin["function"].replace("!", "~")


def split(m: dict, top: str, part) -> list[dict]:
    """按 part(实例名) 把网表拆成几块，每一块一个模块；块和块之间的线各自成为端口。返回 [每一块…]，端口都是一根线一个。"""
    outs = lambda c: [b[0] for p in INFO[c["type"]]["pins"] if p["direction"] == "output" and (b := c["connections"].get(p["name"]))]
    ins = lambda c: [b[0] for p in INFO[c["type"]]["pins"] if p["direction"] == "input" and (b := c["connections"].get(p["name"])) and isinstance(b[0], int)]
    group: dict[str, dict] = {}
    for i, c in m["cells"].items():
        group.setdefault(part(i), {})[i] = c
    need = {k: {b for c in g.values() for b in ins(c)} for k, g in group.items()}
    have = {k: {b for c in g.values() for b in outs(c)} for k, g in group.items()}
    top_out = {b for p in m["ports"].values() if p["direction"] == "output" for b in p["bits"]}
    out = []
    for k, g in group.items():
        i = sorted(need[k] - have[k])
        o = sorted(have[k] & (top_out | set().union(*(need[x] for x in group if x != k))))
        out.append({"attributes": {}, "top": f"{top}_{k}", "ports": {"i": {"direction": "input", "bits": i}, "o": {"direction": "output", "bits": o}}, "cells": g, "netnames": {}})
    return out


def blocks(m: dict, top: str, part, pick: str = "") -> tuple[str, tuple]:
    """几个子模块加一个只有连线的顶层。返回（RTL，子模块的名字）。"""
    parts = split(m, top, part)
    name = {"0": "1'b0", "1": "1'b1", "x": "1'b0"}
    for k, p in m["ports"].items():
        if p["direction"] == "input":
            name.update({b: f"{k}[{i}]" for i, b in enumerate(p["bits"])})
    say = lambda b: name.setdefault(b, f"w{b}")
    bus = lambda bits: "{" + ", ".join(say(b) for b in reversed(bits)) + "}"
    ports = ",\n".join(f"    {p['direction']} logic [{len(p['bits']) - 1}:0] {k}" for k, p in m["ports"].items())
    wires = "\n".join(f"    wire {say(b)};" for x in parts for b in x["ports"]["o"]["bits"])
    use = "\n".join(f"    {x['top']} u_{x['top']} (.i({bus(x['ports']['i']['bits'])}), .o({bus(x['ports']['o']['bits'])}));" for x in parts)
    out = "\n".join(f"    assign {k} = {bus(p['bits'])};" for k, p in m["ports"].items() if p["direction"] == "output")
    text = "\n".join(rtl(x, x["top"], pick=pick) for x in parts) + f"\nmodule {top} (\n{ports}\n);\n{wires}\n{use}\n{out}\nendmodule\n"
    return text, tuple(x["top"] for x in parts)


def rtl(m: dict, top: str, keep: tuple = (), pick: str = "") -> str:
    """keep：这几种单元照样点名，例如 ("fa", "ha")；pick：实例名从头对得上这个正则表达式的，照样点名；别的写成式子。"""
    name, ports, out = {"0": "1'b0", "1": "1'b1", "x": "1'b0"}, [], []
    for k, p in m["ports"].items():
        n = len(p["bits"])
        ports.append(f"    {p['direction']} logic [{n - 1}:0] {k}")
        if p["direction"] == "input":
            name.update({b: f"{k}[{i}]" for i, b in enumerate(p["bits"])})
    say = lambda b: name.setdefault(b, f"w{b}")
    body = []
    for c in m["cells"].values():
        info = INFO[c["type"]]
        if info["base"] == "conb":
            for q, v in (("HI", "1'b1"), ("LO", "1'b0")):
                if c["connections"].get(q):
                    name[c["connections"][q][0]] = v
    for inst, c in m["cells"].items():
        info, k = INFO[c["type"]], c["connections"]
        if info["base"] in keep or pick and re.match(pick, inst):
            pins = [(q["name"], say(k[q["name"]][0])) for q in info["pins"] if k.get(q["name"])]
            body += [f"    wire {w};" for q, w in pins if any(p["name"] == q and p["direction"] == "output" for p in info["pins"])]
            body.append(f"    {c['type']} u{len(body)} (" + ", ".join(f".{q}({w})" for q, w in pins) + ");")
            continue
        for q in info["pins"]:
            if q["direction"] == "output" and k.get(q["name"]) and info["base"] != "conb":
                body.append(f"    wire {say(k[q['name']][0])} = " + re.sub(r"\b([A-Z][A-Z0-9_]*)\b", lambda x: say(k[x[1]][0]), func(info, q)) + ";")
    for k, p in m["ports"].items():
        if p["direction"] == "output":
            out.append(f"    assign {k} = {{" + ", ".join(say(b) for b in reversed(p["bits"])) + "};")
    return f"// 由 torl.py 从手工网表写出：同样的结构，{'只点名 ' + '、'.join(keep) if keep else '少数几个门照样点名' if pick else '没有指定单元'}\nmodule {top} (\n" + ",\n".join(ports) + "\n);\n" + "\n".join(body + out) + "\nendmodule\n"


def write(m: dict, top: str, path: Path, keep: tuple = (), pick: str = "") -> str:
    return save(rtl(m, top, keep, pick), path)


def save(text: str, path: Path) -> str:
    path.parent.mkdir(parents=True, exist_ok=True)
    if not path.exists() or path.read_text(encoding="utf-8") != text:
        path.write_text(text, encoding="utf-8")
    return str(path)

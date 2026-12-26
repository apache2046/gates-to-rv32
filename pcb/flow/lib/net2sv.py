"""KiCad 的网表 -> 结构级的 SystemVerilog 顶层：每个器件一个模块实例，每只引脚接在它的网络上。

    插座（位号以 J 开头）  不生成实例，每只脚变成顶层的端口 J1_1、J1_2 …，外面接什么由测试台决定。
                           端口写成 .J1_1(P3V3)：J1_1 只是 P3V3 这根线在外面的名字，中间没有别的东西
    电阻                   两头都是信号 -> resistor，串在线里；一头是电源或地 -> pull，上拉、下拉
    电容                   一头是电源或地 -> capacitor，什么也不做；两头都是信号 -> coupling，变化过得去
    磁珠、电感、保险丝     一根线
    灯、按键               led、led_rgb、button
    测试点、安装孔         不要
    其余的                 按“值”找模型：74HC163 -> ic_74HC163，use 可以另外指定
电源和地也是普通的线：从插座进来，经过稳压器的模型出去。漏接一根电源线，芯片的模型就不工作。
"""
from __future__ import annotations

import re
from dataclasses import dataclass, field
from pathlib import Path

from . import kicad
from .netlist import plain, read


# ---- 名字和数值 ------------------------------------------------------------------------------
def ident(name: str) -> str:
    """网络名 -> 合法的标识符：+3V3 -> P3V3，Net-(D1-A) -> n_D1_A。"""
    t = re.sub(r"^Net-\((.*)\)$", r"n_\1", plain(name)).replace("+", "P")
    t = re.sub(r"[^A-Za-z0-9_]", "_", re.sub(r"[~{}]", "", t))
    return t if re.match(r"[A-Za-z_]", t) else "n" + t


def ohms(value: str) -> float:
    """10k、330、4k7、22R、1M -> 欧姆"""
    m = re.match(r"^\s*(\d+(?:\.\d+)?)\s*([RkKM]?)(\d*)", value)
    if not m:
        raise ValueError(f"看不懂的阻值：{value}")
    n = float(m[1] + ("." + m[3] if m[3] else ""))     # 4k7 的 7 是小数
    return n * {"": 1.0, "R": 1.0, "k": 1e3, "K": 1e3, "M": 1e6}[m[2]]


def is_rail(net: str) -> bool:
    """电源或者地：名字以 + 开头，或者就叫 GND。"""
    return plain(net).startswith("+") or plain(net) == "GND"


# ---- 每个器件用哪个模型 ----------------------------------------------------------------------
def model(c, ends: list[str], use: dict) -> str:
    """ends 是它接着的网络。空字符串：不参加仿真。"""
    if c.ref in use or c.value in use:
        return use.get(c.ref, use.get(c.value))
    kind, rails = re.match(r"[A-Z]+", c.ref)[0], [is_rail(n) for n in ends]
    if kind == "R" and sum(rails) == 1:
        return f"pull #(.OHMS({ohms(c.value):g}), .RAIL({rails.index(True) + 1}))"
    if kind == "R":                                    # 两头都是电源（滤波用的），也当串联电阻
        return f"resistor #(.OHMS({ohms(c.value):g}))"
    if kind == "C":
        return "capacitor" if any(rails) else "coupling"
    if kind in ("FB", "L", "F"):
        return "resistor #(.OHMS(0))"
    if kind == "D" and "LED" in c.lib_id:
        return "led_rgb" if len(c.pins) > 2 else "led"
    if kind == "SW":
        return "button"
    if kind in ("TP", "H"):
        return ""
    return "ic_" + re.sub(r"[^A-Za-z0-9]", "_", c.value)


def ports_in(files) -> dict[str, dict[str, str]]:
    """模型的源文件里每个模块有哪些引脚：{"flash": {"6": "p6_clk", …}}。

    端口都叫 p<引脚号>，后面可以带上功能。引脚号是网表和模型之间唯一的约定。
    """
    out = {}
    for f in files:
        text = re.sub(r"//.*", "", Path(f).read_text(encoding="utf-8"))
        for m in re.finditer(r"\bmodule\s+(\w+)(.*?)\);", text, re.S):
            out[m[1]] = {n: name for name, n in re.findall(r"\b(p(\d+)(?:_\w+)?)\b", m[2])}
    return out


def spoil(nets: dict[str, set[str]], swap=(), without=(), cut=()) -> dict[str, set[str]]:
    """故意弄坏：swap 里每一对引脚的线接反，without 里的器件没有焊，cut 里的引脚没有焊上（虚焊）。
    看仿真抓不抓得住。"""
    where = {pin: n for n, pins in nets.items() for pin in pins}
    unknown = [p for pair in [*swap, cut] for p in pair if p not in where]
    unknown += [r for r in without if not any(p.startswith(r + ".") for p in where)]
    if unknown:
        raise SystemExit(f"网表里没有 {' '.join(unknown)}")
    for a, b in swap:
        where[a], where[b] = where[b], where[a]
    out: dict[str, set[str]] = {n: set() for n in nets}
    for pin, n in where.items():
        if pin.split(".")[0] not in without and pin not in cut:
            out[n].add(pin)
    return out


# ---- 写出来 ----------------------------------------------------------------------------------
@dataclass
class Special:
    """一块板自己处理的部分：哪些器件不用再写，哪些端口是别的类型，另外要写的几行。"""
    skip: set = field(default_factory=set)
    ports: dict = field(default_factory=dict)
    lines: list = field(default_factory=list)


def convert(b, net: Path, swap=(), without=(), cut=()) -> str:
    """一块板的顶层。描述里有 to_sv() 就用它（有特别的地方要处理），没有就按一般的办法。"""
    if hasattr(b, "to_sv"):
        return b.to_sv(net, swap, without, cut)
    return generate(net, b.TOP, sorted((kicad.FLOW / "models").glob("*.sv")), b.SIM, swap, without,
                    cut=cut)


def generate(net: Path, top: str, files=(), use=None, swap=(), without=(), labels=None,
             special=None, cut=()) -> str:
    """files 是模型的源文件，端口名从里面读；没有给的模型，端口就叫 p1、p2 …。

    labels = {位号: {引脚: 名字}}：插座的几只脚并成一个端口。
    special(comps, nets, names) 返回一个 Special。
    """
    comps, nets = read(net)
    nets = spoil(nets, swap, without, cut)
    where = {pin: n for n, pins in nets.items() for pin in pins}
    used = {n for n, pins in nets.items() if len(pins) > 1 and not n.startswith("unconnected-")}
    known, names = ports_in(files), {}
    for n in nets:                                     # 不同的网络，标识符也要不同
        i = ident(n)
        while i in names.values():
            i += "_"
        names[n] = i

    own = special(comps, nets, names) if special else Special()
    ports, body = [], []
    for ref in sorted(set(comps) - set(without) - own.skip, key=_order):
        c = comps[ref]
        pins = [p.split(".", 1)[1] for p in where if p.startswith(ref + ".")]
        ends = {p: where[f"{ref}.{p}"] for p in sorted(pins, key=_pin_order)}
        wires = {p: names[n] if n in used else "" for p, n in ends.items()}
        if ref.startswith("J"):
            ports += _socket(c, wires, (labels or {}).get(ref, {}))
            continue
        what = model(c, list(ends.values()), use or {})
        if not what:
            continue
        have = known.get(what.split()[0])
        if have:                                       # 网表和模型的引脚要对得上
            lack = [p for p in wires if p not in have]
            if lack:
                raise SystemExit(f"{ref}：模型 {what.split()[0]} 没有 {' '.join(lack)} 号脚")
        cons = [f".{have[p] if have else 'p' + p}({w})" for p, w in wires.items()]
        note = "" if re.match(r"[A-Z]+", ref)[0] in ("U", "Y", "Q") else f"    // {c.value}"
        body.append(_wrap(f"    {what} {ref} (", cons) + note)

    width = max((len(p[0]) for p in ports), default=0)
    comma = [","] * (len(ports) - 1) + [" "]
    out = [f"// 由 KiCad 的网表自动生成（lib/net2sv.py），不要手改：{net.name}，"
           f"{len(comps)} 个器件，{len(nets)} 个网络。", "`timescale 1ns / 1ps", "", f"module {top} ("]
    for (p, n, what), k in zip(ports, comma):
        words = f".{p}({n}){k}" if n and p not in own.ports else p + k
        out.append(f"    {words:{width + 14}}" + (f"  // {what}" if what else "").rstrip())
    out = [t.rstrip() for t in out] + [");"]
    outside = {n for p, n, _ in ports if n and p not in own.ports}
    empty = [p for p, n, _ in ports if not n and p not in own.ports]       # 没有接线的脚
    wires = [names[n] for n in nets if n in used]
    for kind, group in (("inout wire", [w for w in wires if w in outside] + empty),
                        ("wire", [w for w in wires if w not in outside])):
        out += [f"    {kind} " + ", ".join(group[i:i + 8]) + ";" for i in range(0, len(group), 8)]
    out += [f"    {kind} {p};" for p, kind in own.ports.items()]
    return "\n".join(out + ["", *body, *own.lines, "endmodule", ""])


def _socket(c, wires: dict[str, str], names: dict[str, str]) -> list[tuple[str, str, str]]:
    """插座的脚 -> 端口 (名字, 板上的线, 说明)。同名的几只脚并成一个，先看它们是不是真的接在一起。"""
    seen: dict[str, str] = {}
    out = []
    for p, w in wires.items():
        name = names.get(p, ident(p).lstrip("n"))
        if seen.setdefault(name, w) != w:
            raise SystemExit(f"{c.ref} 的几只 {name} 没有接在一起：{seen[name] or '空'} 和 {w or '空'}")
        if (f"{c.ref}_{name}", w) not in [q[:2] for q in out]:
            out.append((f"{c.ref}_{name}", w, c.pins.get(p, ("", ""))[0]))
    return out


def _order(ref: str):
    """R2 排在 R10 前面。"""
    m = re.match(r"([A-Z]+)(\d*)", ref)
    return m[1], int(m[2] or 0)


def _pin_order(p: str):
    return (0, int(p), "") if p.isdigit() else (1, 0, p)


def _wrap(head: str, items: list[str], width: int = 100) -> str:
    lines, cur = [], head
    for i, t in enumerate(items):
        t += ", " if i < len(items) - 1 else ");"
        if len(cur) + len(t) > width:
            lines.append(cur.rstrip())
            cur = "        "
        cur += t
    return "\n".join([*lines, cur])

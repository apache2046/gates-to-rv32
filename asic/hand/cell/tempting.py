#!/usr/bin/env python3
"""一个诱人的错主意：从存储节点直接经过一个传输门读出来。一位从八列栅极减到六列。

    python3 tempting.py            存着的一位，读的时候还在不在
    python3 tempting.py --wave     两种读法的波形，存进 data/tempting.json（书里的图用它）
    python3 tempting.py --own      对照：真正用的读法（栅极接存储节点的三态反相器），同样的条件
    python3 tempting.py --sram     真的 SRAM 怎样从存储节点直接读而不丢：位线先充到高电平，只用 N 管接，下拉管比它有力气

两个读口一起打开，位线上还留着上一次读出来的相反的值。位线比存储节点重得多，它往里倒电荷，可能把存着的值冲掉。
这时还没有版图，管子之间的连线电容用 1 fF 代替。
"""
from __future__ import annotations

import json
import sys
from pathlib import Path

from char import many
from sim import CORNER, run

HERE = Path(__file__).resolve().parent
N, P = "sky130_fd_pr__nfet_01v8", "sky130_fd_pr__pfet_01v8_hvt"


def fet(name: str, d: str, g: str, s: str, kind: str, w: float) -> str:
    return f"x{name} {d} {g} {s} {'vdd' if kind == P else '0'} {kind} w={w} l=0.15"


def keep(corner: str, own: bool, ports: int, bit: int, wn: float, wp: float, line: float, at: tuple = ()) -> tuple[bool, float]:
    """→（读完以后还对不对，存着的那个节点离开自己的电平最远多少，占电源的几成）"""
    v = CORNER[corner][0]
    q, m = (v, 0) if bit else (0, v)
    on, off = f"pwl(0 0 1n 0 1.05n {v})", f"pwl(0 {v} 1n {v} 1.05n 0)"
    o = [fet("a1", "m", "q", "0", N, 0.42), fet("a2", "m", "q", "vdd", P, 0.42), fet("b1", "q", "m", "0", N, wn), fet("b2", "q", "m", "vdd", P, wp), "cm m 0 1f", "cq q 0 1f", f"vr r 0 {on}", f"vn rn 0 {off}"]
    for k in range(ports):
        if own:                                                                # 存储节点只接栅极：q 是 1，位线被拉到 0
            o += [fet(f"r{k}a", f"x{k}", "q", "0", N, 0.48), fet(f"r{k}b", f"b{k}", "r", f"x{k}", N, 0.48), fet(f"r{k}c", f"y{k}", "q", "vdd", P, 0.62), fet(f"r{k}d", f"b{k}", "rn", f"y{k}", P, 0.62)]
        else:
            o += [fet(f"r{k}a", "q", "r", f"b{k}", N, 0.42), fet(f"r{k}b", "q", "rn", f"b{k}", P, 0.42)]
        o += [f"cb{k} b{k} 0 {line}f"]
    start = q if own else v - q                                                 # 位线上原来的值：和这次该读出来的相反
    o += [f".ic v(q)={q} v(m)={m} " + " ".join(f"v(b{k})={start}" for k in range(ports))]
    r = run(f"tempt_{corner}_{int(own)}{ports}{bit}_{wn}_{line}", o, ["tran 2p 8n uic", "meas tran z find v(q) at=7.9n", f"meas tran far {'min' if bit else 'max'} v(q) from=1n to=7n", *(f"meas tran p{k} find v(q) at={t}n" for k, t in enumerate(at))], corner)
    if at:
        return [r[f"p{k}"] for k in range(len(at))]
    return (r["z"] > v / 2) == bool(bit), abs(r["far"] - q) / v


def sram(corner: str, bit: int, down: float, access: float, line: float = 60, ports: int = 2) -> tuple[bool, float]:
    """N 管接位线，位线先充到电源，选择线开着不关（19 ns），没有放大器。→（对不对，被带偏多少）"""
    v = CORNER[corner][0]
    q, m = (v, 0) if bit else (0, v)
    o = [fet("a1", "m", "q", "0", N, down), fet("a2", "m", "q", "vdd", P, 0.42), fet("b1", "q", "m", "0", N, down), fet("b2", "q", "m", "vdd", P, 0.42), "cm m 0 1f", "cq q 0 1f", f"vr r 0 pwl(0 0 1n 0 1.05n {v})"]
    for k in range(ports):
        o += [fet(f"r{k}", "q", "r", f"b{k}", N, access), f"cb{k} b{k} 0 {line}f"]
    o += [f".ic v(q)={q} v(m)={m} " + " ".join(f"v(b{k})={v}" for k in range(ports))]
    r = run(f"sram_{corner}_{bit}_{down}_{access}", o, ["tran 2p 20n uic", "meas tran z find v(q) at=19.9n", f"meas tran far {'min' if bit else 'max'} v(q) from=1n to=19n"], corner)
    return (r["z"] > v / 2) == bool(bit), abs(r["far"] - q) / v


def main() -> int:
    if "--sram" in sys.argv:
        print("读法：位线先充到高电平，一只 N 管接到存储节点，两个口，位线 60 fF。每一格：存着 0 / 存着 1")
        print("下拉管 µm  开关 µm " + "".join(f"{c:^14}" for c in CORNER))
        lost = {}
        for down, access in ((0.65, 0.42), (0.42, 1.26)):
            got = many(lambda j: sram(*j), [(c, bit, down, access) for c in CORNER for bit in (0, 1)])
            lost[access] = sum(not ok for ok, _ in got)
            cell = [f"{100 * far:3.0f}%" if ok else "丢了" for ok, far in got]
            print(f"{down:>6.2f}{access:>10.2f}    " + "".join(f"{a + ' / ' + b:^{14 - (a == '丢了') * 2 - (b == '丢了') * 2}}" for a, b in zip(cell[::2], cell[1::2])), flush=True)
        good = lost[0.42] == 0 and lost[1.26] > 0
        print(f"{'PASS' if good else 'FAIL'}  下拉管有力气：10 次读丢 {lost[0.42]} 次；开关有力气：丢 {lost[1.26]} 次")
        return not good
    if "--wave" in sys.argv:
        t = [round(0.96 + 0.02 * k, 2) for k in range(16)]
        d = {"t": [round(1000 * (x - 1)) for x in t], **{n: [round(x, 3) for x in keep("tt", o, 2, 1, 0.65, 1.0, 60, tuple(t))] for n, o in (("pass", False), ("own", True))}}
        (HERE / "data").mkdir(exist_ok=True)
        (HERE / "data/tempting.json").write_text(json.dumps(d) + "\n", encoding="utf-8")
        print(f"data/tempting.json：{len(t)} 个点；最后传输门读剩 {d['pass'][-1]:.2f} V，三态门读剩 {d['own'][-1]:.2f} V")
        return 0
    own = "--own" in sys.argv
    print("读法：" + ("三态反相器，存储节点只接栅极" if own else "传输门，存储节点直接连到位线") + "。每一格：存着 0 / 存着 1；数字是存储节点最多被带偏多少，占电源的几成")
    print("反相器 µm    位线 fF 几个口" + "".join(f"{c:^14}" for c in CORNER))
    lost = 0
    for wn, wp in ((0.52, 0.64), (0.65, 1.0), (1.3, 2.0)):
        for line in (15, 60):
            for ports in (1, 2):
                jobs = [(c, own, ports, bit, wn, wp, line) for c in CORNER for bit in (0, 1)]
                got = many(lambda j: keep(*j), jobs)
                lost += sum(not ok for ok, _ in got)
                cell = [f"{100 * far:3.0f}%" if ok else "丢了" for ok, far in got]
                print(f"{wn:.2f} / {wp:.2f}{line:>8}{ports:>6}   " + "".join(f"{a + ' / ' + b:^{14 - (a == '丢了') * 2 - (b == '丢了') * 2}}" for a, b in zip(cell[::2], cell[1::2])), flush=True)
    print(f"{'PASS' if not lost else 'FAIL'}  {'三态反相器' if own else '传输门'}：120 次读，{lost} 次把存着的值冲掉了")
    return bool(lost)


if __name__ == "__main__":
    sys.exit(main())

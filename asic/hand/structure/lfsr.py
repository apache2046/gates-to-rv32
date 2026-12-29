"""“过了 N 个周期”：不用加法器的计数器。

    python3 lfsr.py 868                找一个周期正好是 868 的移位寄存器，打印它怎样转
    python3 lfsr.py rtl 868            写出 rtl/tick_lfsr_868.sv，和它的两个对手 tick_up.sv、tick_down.sv
    python3 lfsr.py energy             nets/tick/ 里的每份网表转一整圈，数每根线翻了几次，算每个周期充放多少电

线性反馈移位寄存器（LFSR）每个周期左移一位，新的一位是其中两位的异或。抽头选对了，n 位会走遍 2^n − 1 个状态。
要它提前绕回来，只要在一个状态上动一下手脚：走到状态 s 时，把下一个状态的某一位取反，就跳到了圈上的另一处。
跳过的那一段有多长，由 s 决定；反过来，要跳过多长，也能算出是哪个 s。每一种（抽头，取反哪一位）恰好有一个答案，
从里面挑“认出 s 最省事”的那一个：不必看全部 n 位，只要圈上没有第二个状态在看的那几位上和它一样就行。
"""
from __future__ import annotations

import itertools
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parent / "lib"))
import cellnet as C  # noqa: E402
import judge as J  # noqa: E402



def shift(s: int, n: int, taps: tuple[int, ...]) -> int:
    fb = 0
    for t in taps:
        fb ^= s >> t & 1
    return (s << 1 | fb) & ((1 << n) - 1)


def full(n: int, taps: tuple[int, ...]) -> list[int] | None:
    """从状态 1 出发走一圈；走不满 2^n − 1 就返回 None。"""
    out, s = [], 1
    for _ in range((1 << n) - 1):
        out.append(s)
        s = shift(s, n, taps)
        if s == 1:
            break
    return out if len(out) == (1 << n) - 1 else None


def tap_choices(n: int) -> list[tuple[int, ...]]:
    """两个抽头的；没有就用四个的。最高位总在里面，不然最高位那只触发器白放了。"""
    two = [(n - 1, t) for t in range(n - 1) if full(n, (n - 1, t))]
    if two:
        return two
    out = []
    for a, b, c in itertools.combinations(range(n - 1), 3):
        if full(n, (n - 1, a, b, c)):
            out.append((n - 1, a, b, c))
            if len(out) >= 6:
                break
    return out


def look(ring: list[int], s: int, n: int) -> tuple[int, int]:
    """最少看哪几位就能在圈上认出 s：返回（几位，掩码）。每个别的状态和 s 至少在看的一位上不同。"""
    diff = {x ^ s for x in ring} - {0}
    least = sorted(diff, key=lambda d: bin(d).count("1"))[:4000]            # 差得最少的最难分开，先满足它们
    for k in range(1, n + 1):
        for pos in itertools.combinations(range(n), k):
            m = sum(1 << p for p in pos)
            if all(d & m for d in least) and all(d & m for d in diff):
                return k, m
    raise ValueError("分不开")


def rings(N: int, n: int | None = None):
    """所有（抽头，取反哪一位）的方案：一个个给出 (看几位, 掩码, s, 抽头, 哪一位, 圈)。"""
    n = n or max(3, (N + 1).bit_length())
    if (1 << n) - 1 < N:
        raise ValueError(f"{n} 位装不下 {N} 个状态")
    for taps in tap_choices(n):
        ring = full(n, taps)
        at = {s: i for i, s in enumerate(ring)}
        L = len(ring)
        if L == N:
            s = ring[0]
            yield (*look(ring, s, n), s, taps, None, ring)
            continue
        for bit in range(n):
            for i, s in enumerate(ring):                                 # 走到 s，本来该去 ring[i + 1]，取反一位以后落在 j
                j = at.get(ring[(i + 1) % L] ^ 1 << bit)
                if j is not None and (i - j) % L + 1 == N:               # 从 j 走到 i，一共 N 个状态
                    loop = [ring[(j + k) % L] for k in range(N)]
                    yield (*look(loop, s, n), s, taps, bit, loop)


def best(N: int, n: int | None = None):
    return min(rings(N, n), key=lambda r: (r[0], len(r[3]), r[2]))


def rtl(N: int, n: int | None = None, top: str = "tick") -> str:
    k, m, s, taps, bit, loop = best(N, n)
    n = max(taps) + 1
    fb = " ^ ".join(f"q[{t}]" for t in taps)
    see = [p for p in range(n) if m >> p & 1]
    o = [f"// 每 {N} 个周期 tick 一次：{n} 位的移位寄存器，走到 {s:0{n}b} 时跳一步。由 lfsr.py 生成",
         f"module {top} (", "    input  logic clk,", "    input  logic rst,", "    output logic tick", ");", f"    logic [{n - 1}:0] q, d;",
         f"    // 圈上只有一个状态在这 {k} 位上是这个样子，别的位不用看",
         f"    assign tick = {{{', '.join(f'q[{p}]' for p in reversed(see))}}} == {k}'b{''.join(str(s >> p & 1) for p in reversed(see))};",
         "    always_comb begin", f"        d = {{q[{n - 2}:0], {fb}}};"]
    if bit is not None:
        o.append(f"        d[{bit}] = d[{bit}] ^ tick;                       // 跳过 {(1 << n) - 1 - N} 个状态")
    o += ["    end", f"    always_ff @(posedge clk) q <= rst ? {n}'b{loop[0]:0{n}b} : d;", "endmodule"]
    return "\n".join(o) + "\n"


def binary_rtl(top: str = "tick") -> dict[str, str]:
    """对手：两种最常见的写法，参数 N。"""
    head = f"module {top} #(parameter int N = 868, localparam int W = $clog2(N)) (\n    input  logic clk,\n    input  logic rst,\n    output logic tick\n);\n    logic [W-1:0] q;\n"
    up = "// 从 0 数到 N − 1，再回到 0\n" + head + "    assign tick = q == W'(N - 1);\n    always_ff @(posedge clk) q <= (rst || tick) ? '0 : q + 1'b1;\nendmodule\n"
    down = "// 从 N − 1 数到 0，再装回 N − 1\n" + head + "    assign tick = q == '0;\n    always_ff @(posedge clk) q <= (rst || tick) ? W'(N - 1) : q - 1'b1;\nendmodule\n"
    return {"tick_up.sv": up, "tick_down.sv": down}


def whole_ring(m: dict, N: int) -> tuple[bool, str]:
    """检查网表：上电时触发器里是什么都有可能，每一种都给一个周期的复位，必须到同一个状态；从那里起，第 N 个周期 tick，前面的都不响，然后回到原处。"""
    ff = {k: c for k, c in m["cells"].items() if C.INFO[c["type"]]["kind"] == "ff"}
    ports = {"rst": m["ports"]["rst"], "tick": m["ports"]["tick"]}
    for k, c in ff.items():
        ports[k] = {"direction": "input", "bits": c["connections"]["Q"]}
        ports[k + ".D"] = {"direction": "output", "bits": c["connections"]["D"]}
    comb = {**m, "ports": ports, "cells": {k: c for k, c in m["cells"].items() if k not in ff}}
    lanes = 1 << len(ff)
    full = (1 << lanes) - 1
    out = J.value(comb, {"rst": [full], **{k: [sum(1 << v for v in range(lanes) if v >> i & 1)] for i, k in enumerate(ff)}}, full)
    if any(out[k + ".D"][0] not in (0, full) for k in ff):
        return False, "复位以后停在哪里，还要看上电时是什么"
    first = state = {k: out[k + ".D"][0] & 1 for k in ff}
    for c in range(N):
        out = J.value(comb, {"rst": [0], **{k: [v] for k, v in state.items()}}, 1)
        if (out["tick"][0] & 1) != (c == N - 1):
            return False, f"复位以后第 {c + 1} 个周期，tick 不对"
        state = {k: out[k + ".D"][0] & 1 for k in ff}
    if state != first:
        return False, f"{N} 个周期以后没有回到原处"
    return True, f"{lanes} 种上电状态都能复位，一圈正好 {N} 个周期"


def energy(m: dict, N: int) -> tuple[float, float]:
    """转一整圈，返回（每个周期触发器翻几只，每个周期给信号线充放电花多少 fJ）。只算单元引脚的电容，没有连线、毛刺，也没有时钟和触发器内部。"""
    ff = {k: c for k, c in m["cells"].items() if C.INFO[c["type"]]["kind"] == "ff"}
    ports = {"rst": m["ports"]["rst"], **{k: {"direction": "input", "bits": c["connections"]["Q"]} for k, c in ff.items()}}
    wires = sorted({b for c in m["cells"].values() for (b,) in c["connections"].values() if isinstance(b, int)} - set(m["ports"]["clk"]["bits"]))
    comb = {**m, "cells": {k: c for k, c in m["cells"].items() if k not in ff}}
    comb["ports"] = {**ports, "all": {"direction": "output", "bits": wires}, **{k + ".D": {"direction": "output", "bits": c["connections"]["D"]} for k, c in ff.items()}}
    state, ring = {k: 0 for k in ff}, []
    state = {k: J.value(comb, {"rst": [1], **{q: [0] for q in ff}}, 1)[k + ".D"][0] & 1 for k in ff}
    for _ in range(N + 1):
        ring.append(state)
        out = J.value(comb, {"rst": [0], **{k: [v] for k, v in state.items()}}, 1)
        state = {k: out[k + ".D"][0] & 1 for k in ff}
    full = (1 << N + 1) - 1
    seen = J.value(comb, {"rst": [0], **{k: [sum(s[k] << i for i, s in enumerate(ring))] for k in ff}}, full)["all"]
    flips = {b: bin((v ^ v >> 1) & (full >> 1)).count("1") / N for b, v in zip(wires, seen)}
    cap = dict.fromkeys(wires, 0.0)
    for c in m["cells"].values():
        for p in C.INFO[c["type"]]["pins"]:
            b = c["connections"].get(p["name"], [None])[0]
            if p["direction"] == "input" and b in cap:
                cap[b] += (p["capacitance"] or 0) * 1000                     # pF → fF
    return sum(flips[c["connections"]["Q"][0]] for c in ff.values()), sum(0.5 * cap[b] * 1.8 ** 2 * flips[b] for b in wires)


def main() -> int:
    a = sys.argv[1:]
    if a[:1] == ["energy"]:
        print("  面积 µm²   延迟 ps   每个周期翻几只触发器   信号线每个周期用多少 fJ")
        for who, say in (("old", "二进制，往下数"), ("new", "移位寄存器，跳一步")):
            for m in sorted((C.read(f, "tick") for f in (HERE / "nets/tick").glob(f"{who}_*.v")), key=J.timing):
                n, e = energy(m, 868)
                print(f"  {C.area(m):>6.0f}   {J.timing(m):>7.0f}   {n:>12.2f}   {e:>18.1f}            {say}")
        return 0
    if a[:1] == ["rtl"]:
        for f, text in binary_rtl().items():
            (HERE / "rtl" / f).write_text(text, encoding="utf-8")
        for N in map(int, a[1:]):
            (HERE / f"rtl/tick_lfsr_{N}.sv").write_text(rtl(N), encoding="utf-8")
            print(f"rtl/tick_lfsr_{N}.sv")
        return 0
    for N in map(int, a):
        k, m, s, taps, bit, loop = best(N)
        n = max(taps) + 1
        print(f"N = {N}：{n} 位，新的一位 = " + " ^ ".join(f"q[{t}]" for t in taps) + f"；走到 {s:0{n}b} 时" + (f"把 d[{bit}] 取反，跳过 {(1 << n) - 1 - N} 个状态" if bit is not None else "正好绕完一圈"))
        print(f"      认出它只要看 {k} 位：第 {'、'.join(str(p) for p in range(n) if m >> p & 1)} 位")
    return 0


if __name__ == "__main__":
    sys.exit(main())

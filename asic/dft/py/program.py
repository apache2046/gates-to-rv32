"""用程序测处理器：官方的指令测试在门级网表上跑一遍，能测出多少制造故障？

    python3 py/program.py build/core.json --sample 2000 ../../cpu/tests/hex/small/rv32ui/*.hex

故障有几万个，这里随机抽一部分来估计。一根线的值仍然是一个整数，这回每一位是“某个程序跑在某一颗坏芯片上”：
10 个程序 × 2001 颗芯片，就是两万颗同时往前走。已经测出来的故障，后面的程序不再跑它。
测试机每个周期都看着处理器的全部引脚，这已经是最宽松的条件了。
"""
from __future__ import annotations

import argparse
import ast
import math
import random
import sys
import time
from pathlib import Path

from fsim import Fault, all_faults, fault_name
from netlist import Netlist

GROUP = 10                      # 一次同时跑几个程序


def load(path: str) -> bytearray:
    """$readmemh 的格式：@ 后面是字地址，其余每个是一个 32 位的字。"""
    mem, at = bytearray(1 << 16), 0
    for tok in Path(path).read_text(encoding="ascii").split():
        if tok[0] == "@":
            at = int(tok[1:], 16) * 4
        else:
            mem[at:at + 4] = int(tok, 16).to_bytes(4, "little")
            at += 4
    return mem


# ───────────────────────── 整个网表写成一个长函数 ─────────────────────────
class Rewrite(ast.NodeTransformer):
    """门的式子 → 用 v[线号] 写成的式子。~x 会变成负数，很长的负数算得慢，换成 M ^ x，结果一样。"""

    def __init__(self, names: dict[str, str]):
        self.names = {k: ast.parse(t, mode="eval").body for k, t in names.items()}

    def visit_Name(self, node):
        return self.names[node.id]

    def visit_UnaryOp(self, node):
        m = ast.Name("M", ast.Load())
        return m if isinstance(node.op, ast.USub) else ast.BinOp(m, ast.BitXor(), self.visit(node.operand))


def straight_line(nl: Netlist, every: int, stuck: list[tuple[Fault, int]]):
    """返回 cycle(v)：给好输入和触发器的值，把 v 里其余的线都算出来。stuck 是（故障，它在哪几颗芯片上），直接写进式子里。"""
    zero: dict[int, int] = {}
    one: dict[int, int] = {}
    pins: dict[int, dict[int, list[int]]] = {}
    for f, m in stuck:
        if f.gate < 0:
            box = one if f.v else zero
            box[f.net] = box.get(f.net, 0) | m
        else:
            pins.setdefault(f.gate, {}).setdefault(f.pin, [0, 0])[f.v] |= m
    const: list[int] = []
    lines = ["def cycle(v):"]

    def c(x: int) -> str:
        const.append(x)
        return f"C[{len(const) - 1}]"

    def fix(n: int) -> None:                                     # 整根线坏了：一有值就改掉
        if n in zero:
            lines.append(f" v[{n}] &= {c(every ^ zero[n])}")
        if n in one:
            lines.append(f" v[{n}] |= {c(one[n])}")
    for n in nl.sources:
        fix(n)
    for g, ins in enumerate(nl.ins):
        names = {p: f"v[{n}]" for p, n in zip(nl.fn[g].args, ins)}
        for k, (m0, m1) in pins.get(g, {}).items():              # 只坏了通到这个引脚的一段
            p = nl.fn[g].args[k]
            names[p] = f"({names[p]} & {c(every ^ m0)} | {c(m1)})"
        lines.append(f" v[{nl.out[g]}] = {ast.unparse(Rewrite(names).visit(ast.parse(nl.fn[g].text, mode='eval')))}")
        fix(nl.out[g])
    space = {"M": every, "C": const}
    exec("\n".join(lines), space)                                # noqa: S102 - 式子来自网表和工艺库
    return space["cycle"]


# ───────────────────────── 好的处理器先跑一遍 ─────────────────────────
class Bus:
    """名字叫 name 的一组引脚，按位号排好。"""

    def __init__(self, pins: list[tuple[str, int]], name: str):
        self.nets = [n for _, n in sorted((int(nm.split("[")[1][:-1]) if "[" in nm else 0, n) for nm, n in pins if nm.split("[")[0] == name)]

    def get(self, val: list[int], p: int) -> int:
        return sum((val[n] >> p & 1) << i for i, n in enumerate(self.nets))

    def put(self, val: list[int], p: int, x: int) -> None:
        for i, n in enumerate(self.nets):
            val[n] = val[n] & ~(1 << p) | (x >> i & 1) << p


def record(nl: Netlist, mems: list[bytearray], init: dict[int, int], limit: int) -> tuple[list[dict[int, int]], list[int]]:
    """记下每个周期各输入引脚的值（第 p 位是第 p 个程序）。返回（输入序列，各程序停在第几个周期）。"""
    np, every = len(mems), (1 << len(mems)) - 1
    cycle = straight_line(nl, every, [])
    imem_r, dmem_r = Bus(nl.pi, "imem_rdata"), Bus(nl.pi, "dmem_rdata")
    pc, addr, wdata, wstrb = (Bus(nl.po, x) for x in ("imem_addr", "dmem_addr", "dmem_wdata", "dmem_wstrb"))
    rst, out = dict(nl.pi)["rst"], dict(nl.po)
    v = [0] * len(nl.name)
    v[1] = every
    for q, b in init.items():
        v[q] = every if b else 0
    seq, stop = [], [0] * np
    for t in range(limit):
        for _, n in nl.pi:
            v[n] = 0
        v[rst] = every if t < 2 else 0
        cycle(v)
        for p in range(np):                                      # 取指：地址来自触发器，这时已经稳定
            a = pc.get(v, p) & 0xFFFC
            imem_r.put(v, p, int.from_bytes(mems[p][a:a + 4], "little"))
        cycle(v)
        for p in range(np):                                      # 读存储器
            if v[out["dmem_re"]] >> p & 1:
                a = addr.get(v, p) & 0xFFFC
                dmem_r.put(v, p, int.from_bytes(mems[p][a:a + 4], "little"))
        cycle(v)
        for p in range(np):                                      # 写存储器：在时钟沿上生效
            s = wstrb.get(v, p)
            if s and t >= 2:
                a, w = addr.get(v, p) & 0xFFFC, wdata.get(v, p).to_bytes(4, "little")
                for i in range(4):
                    if s >> i & 1:
                        mems[p][a + i] = w[i]
            if not stop[p] and t >= 2 and v[out["halt"]] >> p & 1:
                stop[p] = t + 1
        seq.append({n: v[n] for _, n in nl.pi})
        clock(nl, v)
        if all(stop):
            return seq, stop
    raise SystemExit(f"FAIL  有程序跑了 {limit} 个周期还没有停：{[i for i, s in enumerate(stop) if not s]}")


def clock(nl: Netlist, v: list[int]) -> None:
    """时钟沿：每个触发器同时存下它的下一个值。"""
    after = [v[d] for _, _, d in nl.ff]
    for (_, q, _), x in zip(nl.ff, after):
        v[q] = x


# ───────────────────────── 坏的处理器：很多颗一起跑 ─────────────────────────
def detected(nl: Netlist, pick: list[Fault], init: dict[int, int], seq: list[dict[int, int]], progs: list[int], cycles: int) -> set[Fault]:
    """progs 这几个程序，能测出 pick 里的哪些故障。每个程序占 wide 位：最低一位是好的芯片，往上每一位是一颗坏的。"""
    np, wide = len(progs), len(pick) + 1
    first = sum(1 << p * wide for p in range(np))
    every = (first << wide) - first
    cycle = straight_line(nl, every, [(f, first << i + 1) for i, f in enumerate(pick)])

    def spread(bits: int) -> int:                                # 每个程序一位 → 那个程序的全部芯片
        s = sum(1 << k * wide for k, p in enumerate(progs) if bits >> p & 1)
        return (s << wide) - s
    v = [0] * len(nl.name)
    v[1] = every
    for q, b in init.items():
        v[q] = every if b else 0
    seen = 0
    for given in seq[:cycles]:
        for n, bits in given.items():
            v[n] = spread(bits)
        cycle(v)
        for _, n in nl.po:
            g = v[n] & first                                     # 好的那颗是什么，整段都应当是什么
            seen |= v[n] ^ ((g << wide) - g)
        clock(nl, v)
    return {f for i, f in enumerate(pick) if seen >> i + 1 & first}


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("netlist")
    ap.add_argument("hex", nargs="+")
    ap.add_argument("--sample", type=int, default=2000)
    ap.add_argument("--seed", type=int, default=1)
    ap.add_argument("--missed", type=int, default=0)
    a = ap.parse_args()
    files = [f for f in sorted(a.hex) if Path(f).stem != "ma_data"]       # 单周期处理器不支持不对齐的访存
    nl = Netlist(a.netlist)
    faults = all_faults(nl)
    rng = random.Random(a.seed)
    pick = sorted(rng.sample(faults, min(a.sample, len(faults))))
    init = {q: rng.getrandbits(1) for _, q, _ in nl.ff}                   # 上电时触发器里碰巧是什么：同一只触发器在每颗芯片里一样
    t0 = time.time()
    seq, stop = record(nl, [load(f) for f in files], init, 5000)
    print(f"{nl.top}：{len(nl.fn):,} 个门，{len(faults):,} 个故障，抽 {len(pick):,} 个")
    print(f"{len(files)} 个官方测试在好的处理器上都跑到了停机，最长的 {max(stop):,} 个周期，合计 {sum(stop):,} 个周期", flush=True)
    left = list(pick)
    for k in range(0, len(files), GROUP):
        progs = list(range(k, min(k + GROUP, len(files))))
        got = detected(nl, left, init, seq, progs, max(stop[p] for p in progs))
        left = [f for f in left if f not in got]
        print(f"  前 {progs[-1] + 1} 个程序测出 {len(pick) - len(left):,} 个", flush=True)
    p = 1 - len(left) / len(pick)
    err = 1.96 * math.sqrt(p * (1 - p) / len(pick))
    print(f"覆盖率 {100 * p:.1f}% ± {100 * err:.1f}%（只抽了一部分故障，这是 95% 把握的误差；用时 {time.time() - t0:.0f} s）")
    for f in left[:a.missed]:
        print("  没测出来：" + fault_name(nl, f))
    return 0


if __name__ == "__main__":
    sys.exit(main())

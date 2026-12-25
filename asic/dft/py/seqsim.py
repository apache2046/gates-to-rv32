"""时序电路的故障仿真：一个整数里装的不再是很多组输入，而是很多颗芯片。

第 0 位是好的芯片，第 i 位是带着第 i 个故障的芯片。它们同时收到同样的输入，一个周期一个周期往前走；
哪一颗的输出引脚和第 0 颗不一样，它的故障就被测出来了。

    python3 py/seqsim.py build/wdt.json --func 10000            功能测试：复位，喂几次，然后让它数
    python3 py/seqsim.py build/wdt_scan.json --scan build/wdt.scan   扫描测试：按测试机的步骤移入、捕获、移出
"""
from __future__ import annotations

import argparse
import random
import sys
import time

from fsim import Fault, all_faults, collapse, fault_name
from netlist import Netlist


def run(nl: Netlist, faults: list[Fault], stimulus: list[dict[str, int]], init: int) -> dict[Fault, int]:
    """返回 故障 → 在第几个周期被看出来。stimulus：每个周期各输入引脚的值；init：上电时触发器里碰巧是什么（每颗芯片各一位）。"""
    chips = len(faults) + 1
    every = (1 << chips) - 1                                     # 每颗芯片一个 1
    # 把故障整理成掩码：zero 里为 1 的芯片，这根线固定为 0；one 里为 1 的芯片，固定为 1
    stem: dict[int, list[int]] = {}
    pins: dict[int, list[tuple[int, int, int]]] = {}
    branch: dict[tuple[int, int], list[int]] = {}
    for i, f in enumerate(faults):
        box = stem.setdefault(f.net, [0, 0]) if f.gate < 0 else branch.setdefault((f.gate, f.pin), [0, 0])
        box[f.v] |= 2 << i
    for (g, k), (zero, one) in branch.items():
        pins.setdefault(g, []).append((k, ~zero, one))

    def force(n: int, v: int) -> int:
        if n in stem:
            zero, one = stem[n]
            return v & ~zero | one
        return v

    val = [0] * len(nl.name)
    val[1] = every
    state = {q: init & every for _, q, _ in nl.ff}
    found: dict[Fault, int] = {}
    alive = every & ~1
    for t, given in enumerate(stimulus):
        for nm, n in nl.pi:
            val[n] = force(n, every if given[nm] else 0)
        for q, v in state.items():
            val[q] = force(q, v)
        for g, ins in enumerate(nl.ins):
            args = [val[n] for n in ins]
            for k, keep, one in pins.get(g, ()):
                args[k] = args[k] & keep | one
            val[nl.out[g]] = force(nl.out[g], nl.fn[g](*args) & every)
        for _, n in nl.po:
            v = val[n]
            fresh = (v ^ (every if v & 1 else 0)) & alive        # 和第 0 颗（好的）不一样的那些
            if fresh:
                alive &= ~fresh
                while fresh:
                    low = fresh & -fresh
                    found[faults[low.bit_length() - 2]] = t
                    fresh ^= low
        state = {q: val[d] for _, q, d in nl.ff}
        if not alive:
            break
    return found


def surely(nl: Netlist, faults: list[Fault], stimulus: list[dict[str, int]], tries: int = 3) -> dict[Fault, int]:
    """上电时触发器里是什么没人知道，所以换几种初值各跑一遍，每一遍都测得出才算数。"""
    rng = random.Random(7)
    inits = [0, -1] + [rng.getrandbits(len(faults) + 1) for _ in range(tries - 2)]
    runs = [run(nl, faults, stimulus, x) for x in inits]
    return {f: max(r[f] for r in runs) for f in faults if all(f in r for r in runs)}


def functional(cycles: int) -> list[dict[str, int]]:
    """wdt 的功能测试：复位两个周期，喂几次，然后一直让它数下去。"""
    kicks = {5, 6, 20, 50}
    return [{"rst": int(t < 2), "kick": int(t in kicks)} for t in range(cycles)]


def scan_stimulus(nl: Netlist, path: str) -> list[dict[str, int]]:
    """测试机的步骤：每组向量先移入（同时移出上一组的结果），再关掉 scan_en 走一个周期。最后再移出一次。"""
    pis = [nm for nm, _ in nl.pi if nm not in ("scan_en", "scan_in")]
    rows = [t.strip().split("_") for t in open(path, encoding="utf-8") if t.strip()]
    out = []
    rest = {p: 0 for p in pis}
    for load, pi, *_ in rows:
        out += [{**rest, "scan_en": 1, "scan_in": int(b)} for b in load]
        out.append({**{p: int(b) for p, b in zip(pis, pi)}, "scan_en": 0, "scan_in": 0})
    out += [{**rest, "scan_en": 1, "scan_in": 0} for _ in rows[0][0]]
    return out


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("netlist")
    ap.add_argument("--func", type=int, default=0)
    ap.add_argument("--scan")
    ap.add_argument("--missed", type=int, default=0)
    a = ap.parse_args()
    nl = Netlist(a.netlist)
    faults = all_faults(nl)
    root = collapse(nl, faults)
    reps = list(dict.fromkeys(root.values()))
    stim = scan_stimulus(nl, a.scan) if a.scan else functional(a.func or 1000)
    t0 = time.time()
    hit = surely(nl, reps, stim)
    first = sorted(hit[root[f]] for f in faults if root[f] in hit)
    print(f"{nl.top}：{len(nl.fn)} 个门（其中触发器 {len(nl.ff)} 个），{len(faults)} 个故障；{'扫描' if a.scan else '功能'}测试 {len(stim):,} 个周期（{time.time() - t0:.1f} s）")
    print(f"{'周期数':>9}  {'测出的故障':>8}  覆盖率")
    k = 10
    while True:
        got = sum(1 for x in first if x < k)
        print(f"{min(k, len(stim)):>12,}  {got:>12,}  {100 * got / len(faults):6.2f}%")
        if k >= len(stim):
            break
        k = min(k * 10, len(stim))
    miss = [f for f in faults if root[f] not in hit]
    for f in miss[:a.missed]:
        print("  没测出来：" + fault_name(nl, f))
    return 0


if __name__ == "__main__":
    sys.exit(main())

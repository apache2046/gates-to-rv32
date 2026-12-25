"""逻辑自测试：用 LFSR 出题、MISR 收答案，能测出多少故障？签名会不会把错误“搅没了”？

    python3 py/bist.py build/alu4.json --count 1000                标准签名、覆盖率、混叠
    python3 py/bist.py build/alu4.json --count 1000 --chips        再把每个故障做成坏芯片，让 alu4_bist.sv 真的自测一遍
    python3 py/bist.py build/exu.json --count 1024                 输入多的电路：LFSR 的输出一位一位移进 scan chain

混叠（aliasing）：答案明明有错，压成签名之后却碰巧和标准签名一样。
"""
from __future__ import annotations

import argparse
import subprocess
import sys
import tempfile
import time
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

from chip import edit
from fsim import Fault, all_faults, collapse, effects, pack
from netlist import Netlist

# 位数 → 抽头。第 i 位是 1，表示反馈里有 q[i]。这些组合都能走满 2^W - 1 步（--periods 会验证）
TAPS = {4: 0xC, 8: 0xB8, 12: 0xE08, 16: 0xD008, 24: 0xE10000, 32: 0x80200003}


def step(q: int, w: int, d: int = 0) -> int:
    """LFSR / MISR 走一个周期，和 lfsr.sv、misr.sv 里那一行写的是同一件事。"""
    return ((q << 1 | bin(q & TAPS[w]).count("1") & 1) & (1 << w) - 1) ^ d


def period_is_full(w: int) -> bool:
    """走一步是一个线性变换。走 2^W - 1 步回到原处，而走它的任何一个真因数步都不回来，周期就是 2^W - 1。"""
    n = (1 << w) - 1

    def apply(m: list[int], v: int) -> int:
        out = 0
        for i in range(w):
            if v >> i & 1:
                out ^= m[i]
        return out

    def power(e: int) -> list[int]:
        res, base = [1 << i for i in range(w)], [step(1 << i, w) for i in range(w)]
        while e:
            if e & 1:
                res = [apply(base, v) for v in res]
            base = [apply(base, v) for v in base]
            e >>= 1
        return res
    one = [1 << i for i in range(w)]
    primes, m, p = set(), n, 2
    while m > 1:
        if p * p > m:
            p = m
        if m % p == 0:
            primes.add(p)
            m //= p
        else:
            p += 1
    return power(n) == one and all(power(n // p) != one for p in primes)


def questions(n_in: int, count: int) -> list[int]:
    """输入不超过 16 位：直接用 LFSR 的低位，每个周期一组。输入多：32 位 LFSR 的输出一位一位移进去，移满算一组。"""
    out, q = [], 1
    if n_in <= 16:
        for _ in range(count):
            out.append(q & (1 << n_in) - 1)
            q = step(q, 16)
        return out
    for _ in range(count):
        v = 0
        for _ in range(n_in):
            v = v << 1 | q >> 31
            q = step(q, 32)
        out.append(v)
    return out


def answers(columns: list[int], count: int, w: int) -> list[int]:
    """columns[i] 是第 i 个输出在各组输入下的值；输出比 W 多时，第 i 个接到第 i mod W 位上。返回每个周期送进 MISR 的 W 位。"""
    d = [0] * count
    for i, c in enumerate(columns):
        while c:
            low = c & -c
            d[low.bit_length() - 1] ^= 1 << i % w
            c ^= low
    return d


def sign(d: list[int], w: int) -> int:
    q = 0
    for x in d:
        q = step(q, w, x)
    return q


def differences(nl: Netlist, good: list[int], f: Fault, mask: int) -> list[int]:
    """故障 f 让每个输出在哪几组输入下出错。"""
    bad = effects(nl, good, f, mask)
    return [bad.get(n, good[n]) ^ good[n] for n in nl.observe]


def real_chips(nl: Netlist, path: Path, faults: list[Fault], golden: int) -> list[bool]:
    """每个故障做一颗坏芯片，装进 alu4_bist，用 Icarus 让它自测。返回每颗有没有被挑出来。"""
    here, cells = Path(__file__).resolve().parents[1], path.parent / "cells.v"
    rtl = [str(here / f) for f in ("lfsr.sv", "misr.sv", "alu4_bist.sv", "tb_alu4_bist.sv")]
    with tempfile.TemporaryDirectory() as tmp:
        work = Path(tmp)
        script = [f"read_json {path}", "design -save base"]
        for i, f in enumerate(faults):
            script += ["design -load base", f"cd {nl.top}", *edit(nl, f), "cd ..", f"write_verilog -noattr {work}/c{i}.v"]
        (work / "all.ys").write_text("\n".join(script) + "\n", encoding="utf-8")
        subprocess.run(["yosys", "-q", str(work / "all.ys")], check=True)

        def test(i: int) -> bool:
            box = work / f"t{i}"
            (box / "build").mkdir(parents=True)
            subprocess.run(["iverilog", "-g2012", "-DBAD", f"-DGOLDEN=16'h{golden:04x}", "-s", "tb_alu4_bist", "-o", str(box / "t.vvp"),
                            str(cells), str(work / f"c{i}.v"), *rtl], check=True, capture_output=True)
            r = subprocess.run(["vvp", "-n", "t.vvp", "+nodump"], cwd=box, capture_output=True, text=True, check=False)
            if "签名" not in r.stdout:
                raise SystemExit(f"第 {i} 颗的自测没有跑完：{r.stdout[-300:]}")
            return "PASS" not in r.stdout
        with ThreadPoolExecutor(4) as pool:
            return list(pool.map(test, range(len(faults))))


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("netlist", nargs="?")
    ap.add_argument("--count", type=int, default=1000)
    ap.add_argument("--chips", action="store_true")
    ap.add_argument("--periods", action="store_true")
    a = ap.parse_args()
    if a.periods:
        for w in TAPS:
            print(f"  {w:>2} 位，抽头 {TAPS[w]:x}：周期{'是' if period_is_full(w) else '不是'} 2^{w} - 1")
        return 0 if all(period_is_full(w) for w in TAPS) else 1
    path = Path(a.netlist).resolve()
    nl = Netlist(path)
    faults = all_faults(nl)
    root = collapse(nl, faults)
    reps = list(dict.fromkeys(root.values()))
    mask = (1 << a.count) - 1
    good = nl.simulate(pack(questions(len(nl.sources), a.count), len(nl.sources)), mask)
    golden = sign(answers([good[n] for n in nl.observe], a.count, 16), 16)
    print(f"{nl.top}：{a.count:,} 组 LFSR 输入，16 位的标准签名是 {golden:04x}")
    wrong = {f: differences(nl, good, f, mask) for f in reps}
    seen = [f for f in reps if any(wrong[f])]
    n_seen = sum(1 for f in faults if any(wrong[root[f]]))
    print(f"逐组比较答案，能测出 {n_seen:,} / {len(faults):,} 个故障（{100 * n_seen / len(faults):.2f}%）")
    print(f"只比签名：（能测出的故障有 {len(seen):,} 类，看其中几类被签名搅没了）")
    lost16: set[Fault] = set()
    for w in (4, 8, 12, 16, 24):
        # MISR 是线性的：两边签名之差，等于把“答案之差”单独送进去得到的签名
        lost = [f for f in seen if sign(answers(wrong[f], a.count, w), w) == 0]
        if w == 16:
            lost16 = set(lost)
        print(f"  {w:>2} 位签名：漏掉 {len(lost):>4} 类，{100 * len(lost) / len(seen):6.3f}%；按 1 / 2^{w} 估计是 {100 / (1 << w):.5f}%")
    if a.chips:
        t0 = time.time()
        caught = real_chips(nl, path, faults, golden)
        ours = [any(wrong[root[f]]) and root[f] not in lost16 for f in faults]
        same = caught == ours
        print(f"真的做成 {len(faults)} 颗坏芯片，让它们自测：挑出 {sum(caught)} 颗（{time.time() - t0:.0f} s）")
        print("PASS  和上面算的每一颗都一致" if same else f"FAIL  有 {sum(x != y for x, y in zip(caught, ours))} 颗和上面算的不一致")
        return 0 if same else 1
    return 0


if __name__ == "__main__":
    sys.exit(main())

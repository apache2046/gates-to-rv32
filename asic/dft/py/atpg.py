"""自动生成测试向量（ATPG）：先用随机输入扫掉容易的故障，剩下的一个一个交给 SAT 求解器。

    python3 py/atpg.py build/exu.json                       随机 1024 组 + SAT + 压缩，写出 build/exu.tests
    python3 py/atpg.py build/exu.json --random 0            不要随机，全部靠求解器
    python3 py/atpg.py build/alu4.json --fault g17.A1/0     只处理一个故障；--show 把交给求解器的题目也打印出来
    python3 py/atpg.py build/core.json --limit 20           一道题最多想 20 秒，想不出来就记作“放弃”

环境变量 JOBS 决定同时开几个求解器，默认 4。
"""
from __future__ import annotations

import argparse
import math
import os
import random
import subprocess
import sys
import tempfile
import time
from concurrent.futures import ThreadPoolExecutor
from functools import lru_cache
from pathlib import Path

from fsim import Fault, all_faults, bits_text, collapse, detect, effects, fault_name, first_hits, pack, random_vectors
from netlist import ROOT, Netlist, natural

SOLVER = "yices-sat"
DEAD, GAVE_UP = "测不出来", "放弃"
FEW = 12                        # 先只盯住这么多个输出；多数故障这样就够了，题目小得多


# ───────────────────────── 把一个故障写成一道 SAT 题 ─────────────────────────
@lru_cache(maxsize=None)
def truth(fn, k: int) -> tuple[int, ...]:
    """一个 k 输入的门的真值表。"""
    return tuple(fn(*[-(r >> i & 1) for i in range(k)]) & 1 for r in range(1 << k))


def gate_clauses(fn, ins: list[int], out: int) -> list[list[int]]:
    """真值表有几行，就写几条子句：“输入不是这一行，或者输出是那个值”。变量号前面加负号表示取反。"""
    return [[-v if r >> i & 1 else v for i, v in enumerate(ins)] + [out if y else -out]
            for r, y in enumerate(truth(fn, len(ins)))]


class Question:
    """两份电路，一份好的、一份带着故障，输入接在一起；问：有没有一组输入，让至少一个输出不一样？

    变量号：好的那一份里，线 n 是 n + 1；坏的那一份里，同一根线是 N + n + 1。"""

    def __init__(self, nl: Netlist):
        self.nl, self.n = nl, len(nl.name)
        self.text: dict[tuple[int, bool], str] = {}              # 每个门的子句只写一次，以后直接拿来拼

    def good(self, net: int) -> int:
        return net + 1

    def bad(self, net: int) -> int:
        return self.n + net + 1

    def gate(self, g: int, copy) -> list[list[int]]:
        return gate_clauses(self.nl.fn[g], [copy(x) for x in self.nl.ins[g]], copy(self.nl.out[g]))

    def cached(self, g: int, is_bad: bool) -> str:
        if (g, is_bad) not in self.text:
            self.text[g, is_bad] = dimacs(self.gate(g, self.bad if is_bad else self.good))
        return self.text[g, is_bad]

    def parts(self, f: Fault, few: int = 0, window: int = 0):
        """返回：好的那一份要哪些门、坏的那一份要重算哪些门、盯住哪些输出、其余的子句、是不是盯住了全部输出。

        window = k 时只看故障附近的一小块：往后 k 级、再往前 2k 级；更远的线当作想要几就是几，
        并且只问“不一样能不能走到这一小块的边上”。连边上都走不到，就更到不了真正的输出。"""
        nl = self.nl
        cone: set[int] = set()
        layer = {f.gate} if f.gate >= 0 else {g for g, _ in nl.loads[f.net]}
        depth = 0
        while layer and (not window or depth < window):          # 故障往后能影响到的门，一级一级往外走
            cone |= layer
            layer = {h for g in layer for h, _ in nl.loads[nl.out[g]]} - cone
            depth += 1
        touched = {nl.out[g] for g in cone} | ({f.net} if f.gate < 0 else set())
        ends = [n for n in dict.fromkeys(nl.observe) if n in touched]
        if window:                                               # 边上的线：还通向小块外面的门
            ends += [n for n in touched if n not in ends and any(h not in cone for h, _ in nl.loads[n])]
        whole = not few or len(ends) <= few
        if not whole:
            ends = [ends[i * len(ends) // few] for i in range(few)]
        need: set[int] = set()
        layer = {nl.driver[n] for n in {*ends, f.net} if n in nl.driver}
        depth = 0
        while layer and (not window or depth < 3 * window):      # 这些输出取决于哪些门
            need |= layer
            layer = {nl.driver[n] for g in layer for n in nl.ins[g] if n in nl.driver} - need
            depth += 1
        cone &= need                                             # 通不到这些输出的，不用抄
        rest = [[-self.good(0)], [self.good(1)]]                 # 恒 0 和恒 1
        for n in {x for g in cone for x in nl.ins[g]} - touched:
            rest += [[-self.bad(n), self.good(n)], [self.bad(n), -self.good(n)]]        # 没受影响的线，两份相同
        if f.gate < 0:
            rest.append([self.bad(f.net) if f.v else -self.bad(f.net)])                 # 坏的那一份：这根线固定为 v
        else:
            pins = [self.bad(x) for x in nl.ins[f.gate]]
            pins[f.pin] = self.good(f.v)                                                # 只有这个引脚固定为 v
            rest += gate_clauses(nl.fn[f.gate], pins, self.bad(nl.out[f.gate]))
            cone.discard(f.gate)
        rest.append([-self.good(f.net) if f.v else self.good(f.net)])                   # 激活：好的那一份里要是相反的值
        diff = []
        for k, n in enumerate(ends):                             # d = 1 时，这个输出在两份里不一样
            d = 2 * self.n + 1 + k
            rest += [[-d, self.good(n), self.bad(n)], [-d, -self.good(n), -self.bad(n)]]
            diff.append(d)
        rest.append(diff)                                        # 至少有一个输出不一样
        return need, cone, ends, rest, whole

    def write(self, f: Fault, path: Path, few: int = 0, window: int = 0) -> bool:
        need, cone, ends, rest, whole = self.parts(f, few, window)
        body = "".join([self.cached(g, False) for g in need] + [self.cached(g, True) for g in cone]) + dimacs(rest)
        path.write_text(f"p cnf {2 * self.n + len(ends)} {body.count(chr(10))}\n{body}", encoding="ascii")
        return whole


def dimacs(clauses: list[list[int]]) -> str:
    return "".join(" ".join(map(str, c)) + " 0\n" for c in clauses)


def ask(path: Path, limit: float) -> list[str]:
    """运行求解器：["sat", 变量 …]、["unsat"]，超过时间就是 []。
    ulimit -t 限制的是占用处理器的时间：电脑同时在忙别的事，也不会多放弃几道题。"""
    run = subprocess.run(["sh", "-c", 'ulimit -t "$1"; exec "$2" -m "$3"', "sh", str(math.ceil(limit)), SOLVER, str(path)],
                         capture_output=True, text=True, check=False)
    out = run.stdout.split()
    if run.returncode < 0 or run.returncode == 21:               # 到了时间，被操作系统叫停
        # 开头已经是 sat 的，是找到了答案、抄到一半时间到了，抄出来的不完整：多给一倍时间，重做一遍
        return ask(path, 2 * limit) if out[:1] == ["sat"] else []
    if out[:1] not in (["sat"], ["unsat"]):
        raise SystemExit(f"求解器没有给出答案：{' '.join(out[:20])}")
    return out


def solve(nl: Netlist, q: Question, f: Fault, fill: int, path: Path, limit: float = 60) -> int | str:
    """返回能测出 f 的一组输入，或者 DEAD（证明了不存在），或者 GAVE_UP（时间用完了，不知道）。
    求解器没有提到的输入，取 fill 里的随机值：说不定顺手多测出几个别的故障。"""
    # 每一步：盯住几个输出（0 是全部）、只看附近几级门（0 是不限）、最多想几秒
    steps = [(FEW, 0, limit), (0, 0, limit)]
    if len(nl.fn) > 2000:                                        # 大电路：先看附近几级门能不能证明它没用，这种题小，答得快
        steps = [(0, 3, 2), (0, 6, 2), *steps]
    for few, window, seconds in steps:
        whole = q.write(f, path, few, window)
        out = ask(path, seconds)
        if out[:1] == ["sat"] and not window:                    # 小块里的 sat 不算数：边上的线未必真能取那些值
            said = {abs(int(x)): not x.startswith("-") for x in out[1:]}
            for i, n in enumerate(nl.sources):
                if q.good(n) in said:
                    fill = fill | 1 << i if said[q.good(n)] else fill & ~(1 << i)
            return fill
        if out[:1] == ["unsat"] and whole:                       # 盯住了全部出口还是 unsat，才算证明
            return DEAD
    return GAVE_UP


# ───────────────────────── 整个流程 ─────────────────────────
def generate(nl: Netlist, reps: list[Fault], n_random: int, seed: int, limit: float) -> tuple[list[int], list[Fault], list[Fault]]:
    """返回（向量表，证明了测不出来的故障，放弃的故障）。"""
    jobs = int(os.environ.get("JOBS", 4))
    rng, width = random.Random(seed + 1000), len(nl.sources)
    big = len(reps) > 10000

    def say(text: str) -> None:
        print(text, flush=True)

    vectors = random_vectors(nl, n_random, seed) if n_random else []
    hit = first_hits(nl, reps, vectors) if vectors else {}
    keep = sorted(set(hit.values()))
    tests = [vectors[k] for k in keep]
    left = [f for f in reps if f not in hit]
    say(f"随机    {n_random:,} 组，其中 {len(keep)} 组有新发现；剩下 {len(left):,} 类故障")
    q, dead, lost, calls, t0, told = Question(nl), [], [], 0, time.time(), time.time()
    watch: dict[int, set[str]] = {}                              # 每根看得见的线是哪个输出（y[3] 只记 y）
    for nm, n in zip(nl.obs_name, nl.observe):
        watch.setdefault(n, set()).add(nm.split("[")[0])

    def shown_on(f: Fault, good: list[int], mask: int) -> set[str]:
        return {nm for n in effects(nl, good, f, mask) for nm in watch.get(n, ())}
    where: set[str] = set()
    # 每次运行用自己的临时目录：两个进程同时跑，也不会读到对方的题目
    with tempfile.TemporaryDirectory() as tmp, ThreadPoolExecutor(jobs) as pool:
        while left:
            batch, left = left[:32], left[32:]                   # 和 JOBS 无关：开几个求解器，结果都一样
            fills = [rng.getrandbits(width) for _ in batch]
            got = list(pool.map(lambda k: solve(nl, q, batch[k], fills[k], Path(tmp) / f"q{k}.cnf", limit), range(len(batch))))
            calls += len(batch)
            dead += [f for f, v in zip(batch, got) if v == DEAD]
            lost += [f for f, v in zip(batch, got) if v == GAVE_UP]
            solved = [(f, v) for f, v in zip(batch, got) if v not in (DEAD, GAVE_UP)]
            if solved:
                mask = (1 << len(solved)) - 1
                good = nl.simulate(pack([v for _, v in solved], width), mask)
                for k, (f, v) in enumerate(solved):              # 不轻信求解器：它给的向量，故障仿真器必须也看得出来
                    if not detect(nl, good, f, mask) >> k & 1:
                        raise SystemExit(f"FAIL  求解器说 {bits_text(nl, v)} 能测出 {fault_name(nl, f)}，故障仿真器说不能")
                shown = {f: shown_on(f, good, mask) for f in [f for f, _ in solved] + left}
                where = where.union(*shown.values())
                left = [f for f in left if not shown[f]]
                lost = [f for f in lost if not detect(nl, good, f, mask)]              # 放弃过的，可能被别人的向量顺手测出来
                tests += [v for _, v in solved]
            if big and time.time() - told > 30:
                told = time.time()
                say(f"        …… 做了 {calls:,} 道题，还剩 {len(left):,} 类")
    say(f"求解器  {calls:,} 道题，用时 {time.time() - t0:.0f} s：证明 {len(dead)} 类没有任何输入能测出来"
        + (f"，{len(lost)} 类超过 {limit:g} s 放弃" if lost else "") + "，其余都有向量")
    if 0 < len(where) <= 6:
        say(f"        这些难测的故障，差别只出现在：{' '.join(sorted(where))}")
    # “测不出来”也要对一遍：现有的向量再加一批新的随机输入，一个都不许测出它们
    if dead and (seen := first_hits(nl, dead, tests + random_vectors(nl, 4096, seed + 1))):
        raise SystemExit(f"FAIL  求解器说 {fault_name(nl, next(iter(seen)))} 测不出来，可是有一组输入测出来了")
    gone, before = set(dead) | set(lost), len(tests)
    tests = compact(nl, [f for f in reps if f not in gone], tests)
    say(f"压缩    {before} 组 → {len(tests)} 组")
    return tests, dead, lost


def compact(nl: Netlist, reps: list[Fault], tests: list[int]) -> list[int]:
    """倒着再仿真一遍，没有新发现的向量就扔掉：后来的向量往往已经把前面随机向量的活干了。"""
    back = tests[::-1]
    hit = first_hits(nl, reps, back)
    return [back[k] for k in sorted(set(hit.values()))]


def scan_rows(nl: Netlist, tests: list[int]) -> list[str]:
    """给测试机的文件，一行一组：移入什么 _ 输入引脚加什么 _ 输出引脚应当是什么 _ 移出来应当是什么。
    最先移进去的那一位会走到链的尽头，所以两串都从最靠近 scan_out 的触发器写起。"""
    mask = (1 << len(tests)) - 1
    val = nl.simulate(pack(tests, len(nl.sources)), mask)
    chain = sorted(nl.ff, key=lambda ff: natural(ff[0]), reverse=True)
    cols = [[q for _, q, _ in chain], [n for _, n in nl.pi], [n for _, n in nl.po], [d for _, _, d in chain]]
    return ["_".join("".join(str(val[n] >> k & 1) for n in col) for col in cols) for k in range(len(tests))]


# ───────────────────────── 命令行 ─────────────────────────
def show(nl: Netlist, q: Question, f: Fault) -> None:
    """把题目写成人能读的样子：坏的那一份里的线加一撇。"""
    need, cone, _, rest, _ = q.parts(f)
    ends_at = 2 * q.n

    def lit(x: int) -> str:
        v = abs(x) - 1
        nm = nl.name[v] if v < q.n else nl.name[v - q.n] + "'" if v < ends_at else f"不同{v - ends_at + 1}"
        return ("¬" if x < 0 else "") + nm

    def line(cs: list[list[int]]) -> str:
        return " ".join("(" + " ∨ ".join(lit(x) for x in c) + ")" for c in cs)
    print("好的那一份：")
    for g in sorted(need):
        print(f"  {nl.name[nl.out[g]]:<5}{line(q.gate(g, q.good))}")
    print("坏的那一份（带撇的）：")
    for g in sorted(cone):
        print(f"  {nl.name[nl.out[g]] + chr(39):<5}{line(q.gate(g, q.bad))}")
    print("把两份连起来，再提出要求：")
    for c in rest[2:]:
        print("  " + line([c]))


def one_fault(nl: Netlist, faults: list[Fault], want: str, a: argparse.Namespace) -> int:
    f = next((x for x in faults if fault_name(nl, x) == want), None)
    if f is None:
        raise SystemExit(f"没有叫 {want} 的故障")
    q = Question(nl)
    if a.show:
        show(nl, q, f)
    with tempfile.TemporaryDirectory() as tmp:
        t0 = time.time()
        vec = solve(nl, q, f, random.Random(a.seed).getrandbits(len(nl.sources)), Path(tmp) / "q.cnf", a.limit)
        head = (Path(tmp) / "q.cnf").read_text(encoding="ascii").split("\n", 1)[0].split()
    print(f"故障 {want}：{int(head[3]):,} 条子句，求解器用了 {time.time() - t0:.2f} s")
    if isinstance(vec, str):
        print("unsat：没有任何一组输入能测出它" if vec == DEAD else f"超过 {a.limit:g} s，放弃：不知道测不测得出来")
        return 0
    good = nl.simulate(pack([vec], len(nl.sources)), 1)
    if not detect(nl, good, f, 1):
        raise SystemExit("FAIL  故障仿真器说这组输入测不出它")
    groups: dict[str, list[int]] = {}
    for i, nm in enumerate(nl.src_name):
        groups.setdefault(nm.split("[")[0], []).append(vec >> i & 1)
    text = [f"{nm}={sum(b << k for k, b in enumerate(bits)):#x}" if len(bits) > 4 else f"{nm}={''.join(map(str, reversed(bits)))}" for nm, bits in groups.items()]
    print("sat：" + "  ".join(text) + "（故障仿真器核对过，测得出来）")
    return 0


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("netlist")
    ap.add_argument("--scan", help="另外写一份给测试机用的扫描向量")
    ap.add_argument("--random", type=int, default=1024)
    ap.add_argument("--seed", type=int, default=1)
    ap.add_argument("--limit", type=float, default=60)
    ap.add_argument("--fault")
    ap.add_argument("--show", action="store_true")
    ap.add_argument("--dead", type=int, default=0, help="列出几个证明了测不出来的故障")
    ap.add_argument("--out")
    a = ap.parse_args()
    nl = Netlist(a.netlist)
    faults = all_faults(nl)
    if a.fault:
        return one_fault(nl, faults, a.fault, a)
    root = collapse(nl, faults)
    reps = list(dict.fromkeys(root.values()))
    print(f"{nl.top}：{len(nl.fn):,} 个门，{len(faults):,} 个故障，等价的并在一起是 {len(reps):,} 类", flush=True)
    tests, dead, lost = generate(nl, reps, a.random, a.seed, a.limit)
    gone = set(dead)
    n_dead = sum(1 for f in faults if root[f] in gone)
    hit = first_hits(nl, reps, tests)
    got = sum(1 for f in faults if root[f] in hit)
    print(f"结果    测出 {got:,} / {len(faults):,}，覆盖率 {100 * got / len(faults):.2f}%；扣掉证明测不出来的 {n_dead} 个，"
          f"是 {100 * got / (len(faults) - n_dead):.2f}%")
    for f in dead[:a.dead]:
        print(f"  测不出来：{'  '.join(fault_name(nl, x) for x in faults if root[x] == f)}")
    out = Path(a.out) if a.out else Path(a.netlist).resolve().parent / f"{nl.top}.tests"
    out.write_text("# 次序：" + " ".join(nl.src_name) + "\n" + "".join(format(v, f"0{len(nl.sources)}b")[::-1] + "\n" for v in tests), encoding="utf-8")
    print(f"向量写到 {os.path.relpath(out.resolve(), ROOT)}")
    if a.scan:
        Path(a.scan).write_text("\n".join(scan_rows(nl, tests)) + "\n", encoding="ascii")
        n, m = len(nl.ff), len(tests)
        print(f"扫描    {m} 组 ×（移入 {n:,} + 捕获 1）+ 最后移出 {n:,} = {m * (n + 1) + n:,} 个周期")
    return 0


if __name__ == "__main__":
    sys.exit(main())

#!/usr/bin/env python3
"""按序多发射流水线的周期模型：不算任何数据，只拿一份执行记录（trace），数它要走多少个周期。

用法：python3 model.py 程序.hex|程序.elf [更多程序 …] [开关]
和 core_dual.sv 的参数对应的：
  --issue N        每个周期最多送走几条，默认 2（1 就是 DUAL=0）
  --fetch N        每个周期取几条（按这么多条对齐），默认 2        --queue N   取指队列几格，默认 4
  --btb N          BTB 一共多少项，默认 64；0 是总猜不跳
假如……（RTL 里没有做，先用模型估一估值不值得）
  --perfect        分支全猜对                                    --endless   取指永远供得上，不管跳转和对齐
  --memports N     访存口有 N 个，默认 1                          --cascade   可以用同一个周期里前一条 ALU 的结果
  --storedata      存数指令要存的那个值可以晚一步给，只有地址必须先有
  --fastload       取数、乘法的结果和 ALU 一样快                   --limit     只受数据相关约束：窗口无限、部件无限、分支全猜对
其他：--json 每个程序打印一行 JSON；--rtl 仿真程序  拿同样的程序让 RTL 也跑一遍，周期数差一个都算错（make model）
"""
from __future__ import annotations

import argparse
import json
import subprocess
import sys
import tempfile
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "tools"))

MARK_START, MARK_STOP = 0x00102013, 0x00202013          # cpu/bench 的两个记号：只量它们之间的部分
LOAD, STORE, BRANCH, JAL, JALR = 0x03, 0x23, 0x63, 0x6F, 0x67
REG, IMM, LUI, AUIPC, SYSTEM = 0x33, 0x13, 0x37, 0x17, 0x73
DIV_BUSY = 33                                           # 除法在 EX 段多停这么多个周期


# ───────────────────────── 每条指令要看的几样，和 dual_types.sv 里的 pick_t 一致 ─────────────────────────
class Pick:
    __slots__ = ("rd", "rs1", "rs2", "mem", "store", "muldiv", "div", "cf", "alone", "late")

    def __init__(self, insn: int):
        op, f3, f7 = insn & 0x7F, insn >> 12 & 7, insn >> 25
        csr = op == SYSTEM and f3 & 3 != 0
        self.muldiv = op == REG and f7 == 1
        self.div = self.muldiv and f3 >= 4
        self.mem, self.store = op in (LOAD, STORE), op == STORE
        self.cf = op in (BRANCH, JAL, JALR)
        self.alone = op == SYSTEM
        self.late = op == LOAD or self.muldiv or csr                       # 结果到 MEM 段末尾才有
        # 不写 / 不读的寄存器都记成 0：x0 本来就不参与相关
        self.rd = insn >> 7 & 31 if op in (LOAD, JAL, JALR, REG, IMM, LUI, AUIPC) or csr else 0
        self.rs1 = insn >> 15 & 31 if op in (LOAD, STORE, BRANCH, JALR, REG, IMM) or csr and f3 < 4 else 0
        self.rs2 = insn >> 20 & 31 if op in (STORE, BRANCH, REG) else 0


def pairable(a: Pick, b: Pick, o) -> bool:
    """b 能不能和它前面的 a 在同一个周期走。和 pair_rule.sv 是同一套规则，再加上几个“假如”。"""
    if a.alone or b.alone:
        return False
    if a.rd and a.rd in (b.rs1, b.rs2):                  # b 要用 a 的结果
        only_data = b.store and a.rd != b.rs1
        if a.late or not (o.cascade or o.storedata and only_data):
            return False
    if a.muldiv and b.muldiv or a.cf and b.cf:
        return False
    return not (a.mem and b.mem and o.memports < 2)


# ───────────────────────── 分支预测，和 btb.sv 一致：块里的每个位置一张表 ─────────────────────────
class Btb:
    def __init__(self, entries: int, ways: int):
        self.ways, self.sets = ways, entries // ways
        self.table: list[dict[int, list]] = [{} for _ in range(ways)]        # 编号 → [tag, 目标, 计数器]

    def find(self, pc: int):
        block, pos = divmod(pc // 4, self.ways)
        table, k = self.table[pos], block % self.sets
        e = table.get(k)
        return table, k, block // self.sets, e if e and e[0] == block // self.sets else None

    def guess(self, pc: int):
        """猜它跳到哪里；猜不跳返回 None。"""
        e = self.find(pc)[3] if self.sets else None
        return e[1] if e and e[2] >= 2 else None

    def update(self, pc: int, taken: bool, target: int) -> None:
        if self.sets:
            table, k, tag, e = self.find(pc)
            if taken:
                table[k] = [tag, target, min(3, e[2] + 1) if e else 2]
            elif e:
                e[2] = max(0, e[2] - 1)


# ───────────────────────── 流水线 ─────────────────────────
class Pipeline:
    """trace 是按次序的 (pc, 机器码, 下一条的 pc)。队列里装的是 trace[head:tail]；走错路时取进来的只记条数（junk）。"""

    def __init__(self, trace: list[tuple[int, int, int]], o):
        kinds: dict[int, Pick] = {}
        self.trace, self.o = trace, o
        self.picks = [kinds.get(i) or kinds.setdefault(i, Pick(i)) for _, i, _ in trace]
        self.btb = Btb(o.btb, o.fetch)
        self.wrong = [False] * len(trace)                # 取指时猜错了去向的那些
        self.issued = [0] * len(trace)                   # 每条指令在哪个周期离开 ID 段
        self.head = self.tail = self.junk = self.busy = 0
        self.lost = False                                # 正走在错路上
        self.ex: list[int] = []                          # EX 段里是哪几条

    def run(self) -> None:
        cycle = 0
        while self.head < len(self.trace):
            cycle += 1
            hold = self.busy > 0                         # 除法没算完，后面的都停着，只有取指还能往队列里装
            flush = not hold and any(self.wrong[i] for i in self.ex)
            go = [] if hold or flush else self.choose()
            for i in go:
                self.issued[i] = cycle
            self.fetch(len(go), flush)
            self.head += len(go)
            if hold:
                self.busy -= 1
                continue
            for i in self.ex:                            # EX 段的结果告诉分支预测：取指下个周期才看得到
                if self.picks[i].cf:
                    pc, insn, nxt = self.trace[i]
                    self.btb.update(pc, insn & 0x7F != BRANCH or nxt != pc + 4, nxt)
            self.ex = go
            self.busy = DIV_BUSY if any(self.picks[i].div for i in go) else 0

    def choose(self) -> list[int]:
        """ID 段：从队头数起，能走几条走几条。"""
        go: list[int] = []
        for i in range(self.head, min(self.tail, self.head + self.o.issue)):
            p = self.picks[i]
            if self.waits(p) or not all(pairable(self.picks[j], p, self.o) for j in go):
                break
            go.append(i)
        return go

    def waits(self, p: Pick) -> bool:
        """有一个操作数，它最新的生产者还在 EX 段，而且结果来得晚。"""
        if self.o.fastload:
            return False
        for r, is_data in ((p.rs1, False), (p.rs2, p.store)):
            for j in reversed(self.ex):
                if r and self.picks[j].rd == r:
                    if self.picks[j].late and not (self.o.storedata and is_data):
                        return True
                    break
        return False

    def fetch(self, leaving: int, flush: bool) -> None:
        """IF 段：队列放得下一整块，就取一块。"""
        o, trace = self.o, self.trace
        if o.endless:
            self.tail = min(len(trace), self.head + leaving + 64)
        elif flush:                                      # 错路上取来的全部作废，下个周期从正确的地址取
            self.lost, self.junk = False, 0
        elif self.tail - self.head + self.junk - leaving + o.fetch <= o.queue:
            if self.lost:
                self.junk += o.fetch
                return
            pc = trace[self.tail][0] if self.tail < len(trace) else 0
            end = pc - pc % (4 * o.fetch) + 4 * o.fetch
            while self.tail < len(trace) and pc < end:
                i, nxt = self.tail, trace[self.tail][2]
                guess = nxt if o.perfect else self.btb.guess(pc)
                self.tail += 1
                pc = pc + 4 if guess is None else guess
                if pc != nxt:
                    self.wrong[i] = self.lost = True
                    return
                if guess is not None and guess != trace[i][0] + 4:           # 猜了要跳，这一块后面的不要
                    return


def limit(trace: list[tuple[int, int, int]]) -> list[int]:
    """只受数据相关约束时，每条指令最早在哪个周期开始执行。不管部件够不够、分支猜没猜对；通过内存传的相关没有算进去。"""
    ready = [0] * 32
    start = []
    for _, insn, _ in trace:
        p = Pick(insn)
        t = max(ready[p.rs1], ready[p.rs2])
        start.append(t)
        if p.rd:
            ready[p.rd] = t + (1 + DIV_BUSY if p.div else 2 if p.late else 1)
    return start


def measure(trace: list[tuple[int, int, int]], o) -> dict:
    """跑一遍模型，只统计两个记号之间的部分；没有记号就是全部。"""
    codes = [insn for _, insn, _ in trace]
    marked = MARK_START in codes and MARK_STOP in codes
    a, b = (codes.index(MARK_START), codes.index(MARK_STOP)) if marked else (0, len(trace) - 1)
    if o.limit:
        start = limit(trace[a + 1:b])
        return {"insns": b - a, "cycles": max(start) + 1, "ipc": (b - a) / (max(start) + 1), "wrong": 0}
    p = Pipeline(trace, o)
    p.run()
    # 没有记号时从复位数起：最后一条离开 ID 段以后，还要走 EX、MEM、WB
    insns, cycles = (b - a, p.issued[b] - p.issued[a]) if marked else (len(trace), p.issued[b] + 3)
    return {"insns": insns, "cycles": cycles, "ipc": insns / cycles, "wrong": sum(p.wrong[a:b])}


# ───────────────────────── 执行记录从哪里来 ─────────────────────────
def read_trace(path: str) -> list[tuple[int, int, int]]:
    """让模拟器执行一遍，记下每条指令的 pc、机器码和下一条的 pc。"""
    platform = path.endswith(".elf")
    iss = ROOT / "iss" / "build" / "iss"
    where = ["--map", "platform" if platform else "small", "--isa", "rv32im_zicsr_zicntr"]
    rows: list[tuple[int, int]] = []
    if iss.exists():
        with tempfile.NamedTemporaryFile("r", suffix=".txt") as f:
            subprocess.run([str(iss), *where, "--lines", f.name, path], stdin=subprocess.DEVNULL, stdout=subprocess.DEVNULL, check=False)
            rows = [(int(t[:8], 16), int(t[9:17], 16)) for t in f]
    else:                                                # 没有编译过 C++ 模拟器：用 Python 的，慢一些
        import rvsim
        sim = rvsim.Sim(where[1], where[3])
        sim.load_hex(path)
        sim.run(5_000_000, lambda r: rows.append((r.pc, r.insn)))
    after = [pc for pc, _ in rows[1:]] + [rows[-1][0] + 4]
    return [(pc, insn, nxt) for (pc, insn), nxt in zip(rows, after)]


def options(argv: list[str] | None = None) -> argparse.Namespace:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter, usage=argparse.SUPPRESS)
    ap.add_argument("programs", nargs="*")
    for name, default in (("issue", 2), ("fetch", 2), ("queue", 4), ("btb", 64), ("memports", 1)):
        ap.add_argument(f"--{name}", type=int, default=default)
    for name in ("perfect", "endless", "cascade", "storedata", "fastload", "limit", "json"):
        ap.add_argument(f"--{name}", action="store_true")
    ap.add_argument("--rtl", default="")
    return ap.parse_args(argv)


def against_rtl(o) -> int:
    """两份各写各的东西，数同样的程序：RTL 一个周期一个周期地走，模型只看执行记录。"""
    p = subprocess.run([o.rtl, "--json", *o.programs], stdin=subprocess.DEVNULL, stdout=subprocess.PIPE, text=True, check=False)
    rtl = {r["name"]: r for r in map(json.loads, (t for t in p.stdout.split("\n") if t.startswith("{")))}
    bad = total = 0
    for path in o.programs:
        name = Path(path).stem
        if name not in rtl:
            print(f"FAIL  {name}：RTL 没有跑完")
            bad += 1
            continue
        want, got = measure(read_trace(path), o)["cycles"], rtl[name]["cycles"]
        total += want
        if want != got:
            bad += 1
            if bad <= 5:
                print(f"FAIL  {name}：RTL 用了 {got} 个周期，模型说应当是 {want} 个")
    print(f"FAIL  {len(o.programs)} 个程序里有 {bad} 个对不上" if bad else f"PASS  周期模型：{len(o.programs)} 个程序共 {total} 个周期，和 RTL 一个不差")
    return 1 if bad else 0


def main() -> int:
    o = options()
    if o.rtl:
        return against_rtl(o)
    for path in o.programs:
        r = measure(read_trace(path), o)
        if o.json:
            print(json.dumps({"name": Path(path).stem, **r}))
        else:
            print(f"{Path(path).stem:<12} {r['insns']:>8} 条指令  {r['cycles']:>8} 个周期  IPC = {r['ipc']:.3f}")
    return 0


if __name__ == "__main__":
    sys.exit(main())

#!/usr/bin/env python3
"""从外面看小内核：不改程序，也不用程序自己打印。一般用 make 来调（规则在 mk/kernel.mk）：

    make line-ksched               在芯片上跑一遍，画出每个任务什么时候在运行；FROM=、TO= 只看一段（周期）
    make ps-ksched AT=60000        在模拟器上跑这么多条指令就停下，看每个任务在哪里、在等什么

靠的是两样东西：ELF 里的符号表告诉它变量在哪里；仿真程序的 --watch 告诉它哪个周期往那里写了什么。
"""
from __future__ import annotations

import argparse
import bisect
import json
import re
import struct
import subprocess
import sys
from pathlib import Path

SOC = Path(__file__).absolute().parents[1]
ROOT = SOC.parent
sys.path.insert(0, str(ROOT / "tools"))
from env import riscv_prefix, tool_env  # noqa: E402

TCB = ("sp", "name", "prio", "base", "in", "next", "wake", "held", "wants", "stack", "words", "run", "all")     # struct task 的次序
RAM, RAM_SIZE, PAINT = 0x8000_0000, 128 << 10, 0xC0DE_C0DE
MSIP, CMP_LO, CMP_HI = 0x0200_0000, 0x0200_4000, 0x0200_4004


# ───────────────────────── 程序里的名字 ─────────────────────────
class Program:
    """一个 ELF：名字 → 地址，地址 → 名字。"""

    def __init__(self, elf: Path):
        self.elf = elf
        out = subprocess.run([(riscv_prefix() or "") + "nm", "-S", "-n", str(elf)], capture_output=True, text=True, env=tool_env(), check=True).stdout
        self.at: dict[str, int] = {}
        self.syms: list[tuple[int, int, str]] = []                     # 地址、大小、名字
        for line in out.splitlines():
            m = re.match(r"([0-9a-f]{8})(?: ([0-9a-f]{8}))? \w (\S+)$", line)
            if m and not m[3].startswith(("$", ".L")):
                self.at.setdefault(m[3], int(m[1], 16))
                self.syms.append((int(m[1], 16), int(m[2] or "0", 16), re.sub(r"\.\d+$", "", m[3])))
        self.syms.sort()

    def where(self, addr: int) -> str:
        """地址属于谁：bell、queue+16、task_a+36。认不出来就给十六进制"""
        i = bisect.bisect_right(self.syms, (addr, 1 << 40, ""))
        for base, size, name in reversed(self.syms[max(0, i - 8):i]):
            if base == addr or base <= addr < base + size:
                return name + (f"+{addr - base}" if addr != base else "")
        return f"0x{addr:08x}"

    def func(self, pc: int) -> str:
        """pc 在哪个函数里：往低处找最近的名字（汇编里的标号没有大小）"""
        return self.syms[bisect.bisect_right(self.syms, (pc, 1 << 40, "")) - 1][2]


class Memory:
    """程序停下来那一刻的 RAM"""

    def __init__(self, data: bytes):
        self.data = data

    def word(self, addr: int) -> int:
        return struct.unpack_from("<I", self.data, addr - RAM)[0]

    def text(self, addr: int) -> str:
        raw = self.data[addr - RAM:]
        return raw[:raw.index(b"\0")].decode("utf-8", "replace")

    def task(self, addr: int) -> dict:
        return {k: self.word(addr + 4 * i) for i, k in enumerate(TCB)} | {"at": addr}


def run_iss(elf: Path, at: int, extra: list[str]) -> tuple[Memory, str]:
    """在模拟器上跑 at 条指令（或者到停机），把整个 RAM 拿回来"""
    cmd = [str(ROOT / "iss/build/iss"), "--ram", "128K", "--device", "0x10010000:0x1000", "--max", str(at), "--mem", f"{RAM:#x}:{RAM_SIZE // 4}"]
    out = subprocess.run([*cmd, *extra, str(elf)], stdout=subprocess.PIPE, stderr=subprocess.STDOUT, stdin=subprocess.DEVNULL).stdout.decode("utf-8", "replace")
    words = [int(w, 16) for w in re.findall(r"^mem\[[0-9a-f]+\] = ([0-9a-f]{8})$", out, re.M)]
    return Memory(struct.pack(f"<{len(words)}I", *words)), re.sub(r"^mem\[.*\n?", "", out, flags=re.M)


# ───────────────────────── ps：停下来看一眼 ─────────────────────────
def ps(a) -> int:
    prog = Program(a.elf)
    mem, said = run_iss(a.elf, a.at, a.extra)
    current = mem.word(prog.at["current"])
    if said.strip():
        print(said.rstrip())
    print(f"第 {mem.word(prog.at['ticks'])} 个节拍" + ("" if current else "，内核没有在运行"))
    addr, tasks = mem.word(prog.at["all_tasks"]), []
    while addr:
        tasks.append(mem.task(addr))
        addr = tasks[-1]["all"]
    names = {t["at"]: mem.text(t["name"]) for t in tasks}
    for t in reversed(tasks):
        if t["at"] == current:
            state = "正在运行"
        elif t["in"] == prog.at["ready"]:
            state = "能运行，在排队"
        elif t["in"] == prog.at["sleeping"]:
            state = f"睡到第 {t['wake']} 个节拍"
        elif t["wants"]:
            state = f"在等锁 {prog.where(t['wants'])}，它在 {names.get(mem.word(t['wants']), '?')} 手里"
        else:
            state = f"在等信号量 {prog.where(t['in'] - 4)}，count = {mem.word(t['in'] - 4)}"
        prio = f"{t['prio']}" + (f"（本来 {t['base']}）" if t["prio"] != t["base"] else "")
        used = ""
        if t["words"]:
            left = next((i for i in range(t["words"]) if mem.word(t["stack"] + 4 * i) != PAINT), t["words"])
            used = f"栈用过 {4 * (t['words'] - left)} / {4 * t['words']} 字节"
        print(f"  {names[t['at']]:<10} 优先级 {prio}  {state}" + (f"  {used}" if used else ""))
    return 0


# ───────────────────────── line：时间线 ─────────────────────────
def watch(a, prog: Program, words: dict[str, int], pcs: str = "") -> list[tuple[int, str, int]]:
    """在芯片上跑一遍，带回（周期，事件，值）"""
    log = a.elf.with_suffix(".watch")
    cmd = [a.sim, "--watch", str(log), "--quiet-uart"] + [x for n, addr in words.items() for x in ("--word", f"{n}={addr:#x}")]
    cmd += (["--pcs", pcs] if pcs else []) + a.extra + [str(a.elf)]
    p = subprocess.run(cmd, stdout=subprocess.PIPE, stderr=subprocess.STDOUT, stdin=subprocess.DEVNULL)
    if p.returncode:
        sys.exit(p.stdout.decode("utf-8", "replace") + f"\n仿真返回 {p.returncode}")
    events = []
    for line in log.read_text().splitlines():
        t, what, value = line.split()
        events.append((int(t), what, int(value, 16)))
    return events


def schedule(a) -> dict:
    """谁在什么时候运行：{"tasks": [[名字, 优先级]…], "runs": [[第几个任务, 从, 到]…], "irqs": …, "marks": …}"""
    prog = Program(a.elf)
    words = {"current": prog.at["current"]} | ({"mark": prog.at["mark"]} if "mark" in prog.at else {})
    events = watch(a, prog, words)
    mem, _ = run_iss(a.elf, 200_000_000, a.issopt.split())                  # 任务的名字在程序运行时才填好，跑完再去读
    kernel = "all_tasks" in prog.at
    seen, runs = {}, []

    def index(v: int) -> int:
        if v not in seen:
            if kernel:
                t = mem.task(v)
                seen[v] = (len(seen), mem.text(t["name"]), t["base"])
            else:                                                       # 第二步还没有内核：current 是编号，名字由 --names 给
                seen[v] = (len(seen), a.names.split(",")[v], 0)
        return seen[v][0]
    end = events[-1][0]
    if not kernel:
        runs.append([index(0), 0, end])
    for t, what, v in events:
        if what == "current" and (v or not kernel):
            if runs:
                runs[-1][2] = t
            runs.append([index(v), t, end])
        elif what == "current" and runs:                                # 内核收场
            runs[-1][2] = end = t
    return {"tasks": [[n, p] for _, n, p in sorted(seen.values())], "runs": runs, "end": end,
            "irqs": [[t, v] for t, what, v in events if what == "irq"], "marks": [[t, v] for t, what, v in events if what == "mark"]}


def width(s: str) -> int:
    return sum(2 if ord(c) > 0x2E80 else 1 for c in s)


def line(a) -> int:
    d = schedule(a)
    if a.json:
        print(json.dumps(d, ensure_ascii=False))
        return 0
    lo, hi = a.lo if a.lo is not None else d["runs"][0][1], a.hi or d["end"]
    cols = a.width
    step = (hi - lo) / cols
    head = max(width(n) for n, _ in d["tasks"]) + 2
    order = sorted(range(len(d["tasks"])), key=lambda i: (-d["tasks"][i][1], i))
    print(" " * head + "".join(f"{f'{(lo + step * c) / 1000:.0f}k':<20}" for c in range(0, cols, 20)))
    for i in order:
        busy = [0.0] * cols                                             # 每一列里，这个任务运行了多少
        for who, x, y in d["runs"]:
            x, y = max(x, lo), min(y, hi)
            if who == i and y > x:
                for c in range(int((x - lo) / step), min(cols, int((y - lo) / step) + 1)):
                    busy[c] += max(0.0, min(y, lo + step * (c + 1)) - max(x, lo + step * c)) / step
        name = d["tasks"][i][0]
        print(name + " " * (head - width(name)) + "".join("█" if b > 0.75 else "▓" if b > 0.4 else "░" if b > 0.02 else "·" for b in busy).rstrip())
    ticks = [" "] * cols
    for t, v in d["irqs"]:
        if lo <= t < hi:
            ticks[int((t - lo) / step)] = {7: "^", 3: "s", 11: "x"}.get(v, "?")
    print("中断" + " " * (head - 4) + "".join(ticks).rstrip())
    total = {i: sum(y - x for w, x, y in d["runs"] if w == i) for i in order}
    print(f"每一格 {step:.0f} 个周期；" + "，".join(f"{d['tasks'][i][0]} 占 {100 * total[i] / (d['end'] - d['runs'][0][1]):.1f}%" for i in order))
    return 0


# ───────────────────────── lat：中断的时间账 ─────────────────────────
def latency(a) -> int:
    """每一次定时器中断：从 mtime 走到 mtimecmp，到 handler 的第一条指令做完，等了多久；从进到出又花了多久"""
    prog = Program(a.elf)
    events = watch(a, prog, {"current": prog.at["current"], "lo": CMP_LO, "hi": CMP_HI})
    lo = hi = 0xFFFF_FFFF
    waits, stay, swap = [], [], []
    entered, swaps = None, 0
    for t, what, v in events:
        if what == "lo":
            lo = v
        elif what == "hi":
            hi = v
        elif what == "irq" and v == 7:
            waits.append((t - 1 - (hi << 32 | lo), t))                  # 退休记录比提交晚一个周期；复位以后 mtime 就等于周期数
            entered, swaps = t, 0
        elif what in ("irq", "trap"):
            entered = None
        elif what == "current":
            swaps += 1
        elif what == "mret" and entered is not None:
            if swaps < 2:                                               # 换了两次以上的，中间夹着别的任务自己的活，不算
                (swap if swaps else stay).append(t - entered)
            entered = None
    out = {"waits": [w for w, _ in waits], "stay": stay, "swap": swap, "worst": max(waits)[1] if waits else 0}
    if a.json:
        print(json.dumps(out))
        return 0
    for name, v in (("从请求到 handler 的第一条指令", out["waits"]), ("进出一次，没有换人", stay), ("进出一次，换了人", swap)):
        if v:
            s = sorted(v)
            print(f"{name}：{len(v)} 次，最少 {s[0]}，中位数 {s[len(s) // 2]}，最多 {s[-1]} 个周期")
    print(f"等得最久的一次，handler 的第一条指令在第 {out['worst']} 个周期")
    return 0


# ───────────────────────── parts：一次抢占式切换，每个周期花在哪里 ─────────────────────────
PARTS = [("存现场", ("trap_entry",)), ("认出是谁", ("kernel_trap", "trap_handler")), ("记节拍、排队", ("tick", "timer_at", "enqueue", "dequeue", "wake", "before")),
         ("决定换谁", ("dispatch",)), ("switch_to", ("switch_to",)), ("取现场", ("trap_exit",))]


def parts(a) -> int:
    prog = Program(a.elf)
    words = {"current": prog.at["current"], "lo": CMP_LO}
    events, found = watch(a, prog, words), []
    start = swaps = None
    cmp_ = request = 0
    for t, what, v in events:                                           # 找第 nth 次“进来、换了一个人、出去”
        if what == "lo":
            cmp_ = v
        elif what == "irq" and v == 7:
            start, swaps, request = t, 0, cmp_
        elif what in ("irq", "trap"):
            start = None
        elif what == "current":
            swaps = (swaps or 0) + 1
        elif what == "mret" and start is not None:
            if swaps == 1:
                found.append((request, start, t))
            start = None
    if len(found) < a.nth:
        sys.exit(f"只找到 {len(found)} 次抢占式切换")
    request, start, end = found[a.nth - 1]
    log = [(t, v) for t, what, v in watch(a, prog, words, f"{start}-{end}") if what == "pc"]
    rows: list[list] = []                                               # [哪一段, 几个周期, 几条指令]，按先后
    last = start
    for t, pc in log:
        name = prog.func(pc)
        part = next((p for p, names in PARTS if name in names), name)
        if not rows or rows[-1][0] != part:
            rows.append([part, 0, 0])
        rows[-1][1] += t - last
        rows[-1][2] += 1
        last = t
    d = {"wait": start - 1 - request, "rows": rows, "total": end - 1 - request, "from": request, "insns": len(log)}
    if a.json:
        print(json.dumps(d, ensure_ascii=False))
        return 0
    print(f"第 {request} 个周期，定时器请求中断；等了 {d['wait']} 个周期，handler 的第一条指令做完")
    for part, n, k in rows:
        print(f"  {part}{' ' * (14 - width(part))}{n:4} 个周期 {k:4} 条指令")
    print(f"从请求到另一个任务接着运行，一共 {d['total']} 个周期，{d['insns']} 条指令")
    return 0


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    sub = ap.add_subparsers(dest="what", required=True)
    p = sub.add_parser("ps")
    p.add_argument("elf", type=Path)
    p.add_argument("--at", type=int, default=100_000)
    for name in ("line", "lat", "parts"):
        p = sub.add_parser(name)
        p.add_argument("elf", type=Path)
        p.add_argument("--sim", required=True)
        p.add_argument("--json", action="store_true")
        if name == "parts":
            p.add_argument("--nth", type=int, default=5)
        if name == "line":
            p.add_argument("--from", dest="lo", type=int)
            p.add_argument("--to", dest="hi", type=int)
            p.add_argument("--width", type=int, default=100)
            p.add_argument("--issopt", default="")
            p.add_argument("--names", default="", help="任务 0、1、2 … 的名字，逗号隔开")
    for q in sub.choices.values():
        q.add_argument("extra", nargs="*", help="给 iss（ps）或者仿真程序（line、lat）的其他选项")
    a = ap.parse_args()
    return {"ps": ps, "line": line, "lat": latency, "parts": parts}[a.what](a)


if __name__ == "__main__":
    sys.exit(main())

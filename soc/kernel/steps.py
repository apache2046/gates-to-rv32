#!/usr/bin/env python3
"""换一次人，一条指令一条指令地看：给网页上的分步演示准备数据。

    python3 kernel/steps.py build/kcoop.elf build/kpreempt.elf        打印两段的摘要
    python3 kernel/steps.py --json …                                  给网页用

办法：在指令集模拟器上带 --trace 跑一遍，从头重放每条指令改了哪个寄存器、哪个字，停在要看的那一段的开头，
往后逐条记下来。重放得对不对，另外核对：让模拟器在这一段的开头和结尾各停一次，把两个栈的内容和 sp 打印出来比较。
"""
from __future__ import annotations

import json
import re
import subprocess
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).absolute().parent))
from ktool import ROOT, Program  # noqa: E402

ISS = [str(ROOT / "iss/build/iss"), "--ram", "128K", "--device", "0x10010000:0x1000"]
REGS = ["ra", "sp"] + [f"s{i}" for i in range(12)]
FRAME = ["ra"] + [f"s{i}" for i in range(12)]                                      # switch_to 存的次序
TRAP = ["ra", "t0", "t1", "t2", "a0", "a1", "a2", "a3", "a4", "a5", "a6", "a7", "t3", "t4", "t5", "t6", "mepc", "mstatus"]
LINE = re.compile(r"\s*(\d+)\s+([0-9a-f]{8})\s+([0-9a-f]+)\s+(.+?)(?:\s{2,}(.*))?$")


def trace(elf: Path, limit: int) -> list[dict]:
    """每条指令一项：pc、反汇编、改了哪个寄存器、写了哪个地址、别的话（中断、跳转）"""
    out = subprocess.run([*ISS, "--trace", "--max", str(limit), str(elf)], stdout=subprocess.PIPE, stderr=subprocess.STDOUT, stdin=subprocess.DEVNULL).stdout
    rows = []
    for line in out.decode("utf-8", "replace").splitlines():
        m = LINE.match(line)
        if not m:
            continue
        rest = m[5] or ""
        reg = re.search(r"\b([a-z][a-z0-9]{1,2}) = ([0-9a-f]{8})\b", rest)
        mem = re.search(r"mem\[([0-9a-f]{8})\] = ([0-9a-f]+)", rest)
        rows.append({"n": int(m[1]), "pc": int(m[2], 16), "text": m[4].strip(), "reg": (reg[1], int(reg[2], 16)) if reg and not rest.startswith("mem") else None,
                     "mem": (int(mem[1], 16), int(mem[2], 16), len(mem[2]) // 2) if mem else None, "rest": rest})
    return rows


class State:
    def __init__(self):
        self.reg = {}
        self.mem = {}                                                               # 按字节

    def step(self, r: dict) -> None:
        if r["reg"]:
            self.reg[r["reg"][0]] = r["reg"][1]
        if r["mem"]:
            a, v, n = r["mem"]
            for i in range(n):
                self.mem[a + i] = v >> (8 * i) & 0xFF

    def word(self, a: int) -> int:
        return sum(self.mem.get(a + i, 0) << (8 * i) for i in range(4))


def dump(elf: Path, n: int, spans: list[tuple[int, int]]) -> tuple[dict[int, int], dict[str, int]]:
    """让模拟器自己跑 n 条就停，打印几段内存和全部寄存器：独立于上面的重放"""
    args = [x for lo, words in spans for x in ("--mem", f"{lo:#x}:{words}")]
    out = subprocess.run([*ISS, "--quiet", "--regs", "--max", str(n), *args, str(elf)], stdout=subprocess.PIPE, stderr=subprocess.STDOUT, stdin=subprocess.DEVNULL).stdout
    text = out.decode("utf-8", "replace")
    return ({int(a, 16): int(v, 16) for a, v in re.findall(r"^mem\[([0-9a-f]+)\] = ([0-9a-f]{8})$", text, re.M)},
            {n: int(v, 16) for n, v in re.findall(r"\bx\d+ +(\w+) +([0-9a-f]{8})", text)})


def pretty(text: str, prog: Program) -> str:
    """反汇编出来的写法换回源程序里的写法：压缩指令去掉 c.，伪指令认出来，跳转的目标换成名字"""
    for a, b in ((r"^c\.swsp (\w+), ", r"sw \1, "), (r"^c\.lwsp (\w+), ", r"lw \1, "), (r"^c\.addi16sp sp, (-?\w+)$", r"addi sp, sp, \1"), (r"^c\.addi (\w+), (-?\w+)$", r"addi \1, \1, \2"),
                 (r"^c\.jr ra$", "ret"), (r"^csrrs (\w+), (\w+), zero$", r"csrr \1, \2"), (r"^csrrw zero, (\w+), (\w+)$", r"csrw \1, \2"), (r"^c\.(add|slli) (\w+), (\w+)$", r"\1 \2, \2, \3"),
                 (r"^c\.jal ", "call "), (r"^c\.", "")):
        text = re.sub(a, b, text)
    m = re.match(r"(call|j|bne \w+, \w+,) (0x[0-9a-f]{8})$", text)
    return f"{m[1]} {prog.where(int(m[2], 16))}" if m else text


def scene(elf: Path, kind: str) -> dict:
    prog = Program(elf)
    rows = trace(elf, 40_000)
    size = 1024
    stacks = {"A": (prog.at["stack_a"], prog.at["stack_a"] + size), "B": (prog.at["stack_b"], prog.at["stack_b"] + size)}
    sw = prog.at["switch_to"]

    def on(sp: int) -> str:
        return next((n for n, (lo, hi) in stacks.items() if lo < sp <= hi), "main")
    # 第一次“从 A 换到 B，而且 B 早就运行过”
    st, calls, seen_b = State(), [], False
    for i, r in enumerate(rows):
        if r["pc"] == sw:
            here, there = on(st.reg["sp"]), on(st.reg["a1"])
            if here == "A" and there == "B" and seen_b:
                calls.append(i)
            seen_b = seen_b or here == "B"
        st.step(r)
    first = calls[0]
    begin = first
    if kind == "preempt":                                                           # 往回找到被打断的那一条
        while prog.func(rows[begin]["pc"]) != "task_a":
            begin -= 1
    done = next(i for i in range(first + 1, len(rows)) if prog.func(rows[i]["pc"]) in ("task_b",))
    end = done + (1 if kind == "coop" else 2)
    st = State()
    for r in rows[:begin]:
        st.step(r)
    start = State()
    start.reg, start.mem = dict(st.reg), dict(st.mem)

    var = {prog.at[n]: n for n in ("sp_a", "sp_b", "sp_main") if n in prog.at}
    if "sp" in prog.at:
        var |= {prog.at["sp"] + 4 * i: f"sp[{i}]" for i in range(3)} | {prog.at["current"]: "current"}
    labels: dict[int, str] = {}                                                     # 栈上的每个字是谁的
    # B 的栈上早就有的两层：switch_to 存的 13 个，和（抢占时）trap_entry 存的 18 个
    base = st.reg["a1"] if kind == "coop" else next(st.word(a) for a, n in var.items() if n == "sp[2]")
    for i, n in enumerate(FRAME):
        labels[base + 4 * i] = n
    steps, owner = [], {r: "A" for r in REGS}
    for r in rows[begin:end]:
        name = prog.func(r["pc"])
        s = {"at": r["pc"], "f": name, "t": r["text"]}
        if r["mem"]:
            a, v, n = r["mem"]
            src = r["text"].split()[1].rstrip(",")
            where = on(a) if on(a) != "main" else ""
            s["m"] = [a & ~3, st.word(a & ~3) if n < 4 else v]
            if a in var:
                s["v"] = var[a]
            elif where and name in ("switch_to", "trap_entry"):
                csr = {"mepc": "mepc", "mstatus": "mstatus"}
                last = next((x for x in reversed(steps[-6:]) if x["t"].startswith("csrrs") and x["t"].split()[1].rstrip(",") == src), None)
                labels[a] = s["l"] = csr.get(last["t"].split()[2].rstrip(","), src) if last and name == "trap_entry" and a - st.reg["sp"] >= 64 else src
            elif where:
                labels[a & ~3] = s["l"] = "C"
        before = dict(st.reg)
        st.step(r)
        if r["mem"] and r["mem"][2] < 4:
            s["m"][1] = st.word(r["mem"][0] & ~3)
        if r["reg"]:
            reg, v = r["reg"]
            s["r"] = [reg, v]
            m = re.match(r"(?:c\.)?lw(?:sp)? \w+, (-?\w+)\((\w+)\)", r["text"])
            who = owner.get(reg, "K")
            if m:
                a = before[m[2]] + int(m[1], 0) & 0xFFFFFFFF
                s["from"] = a
                if name in ("switch_to", "trap_entry") and on(a) == "B":
                    who = "B"
                elif name not in ("task_a", "task_b"):
                    who = "K"
            elif reg != "sp":
                who = {"task_a": "A", "task_b": "B"}.get(name, "K")
            if reg == "sp":
                who = {"A": "A", "B": "B"}.get(on(v), "K")
            owner[reg] = who
            s["o"] = who
        if "中断" in r["rest"]:
            s["irq"] = r["rest"]
        steps.append(s)
    for k, s in enumerate(steps):                                                   # trap_entry 走两遍：前半是 A 的，后半是 B 的
        if s["f"] == "trap_entry" and any(x["f"] == "switch_to" for x in steps[:k]):
            s["back"] = 1
    # B 的 trap frame：等它被取回来的时候才知道是哪几个字
    if kind == "preempt":
        for s in steps:
            if s["f"] == "trap_entry" and "from" in s and on(s["from"]) == "B":
                k = (s["from"] - next(x["from"] for x in steps if x["f"] == "trap_entry" and "from" in x and on(x["from"]) == "B") + 64) // 4
                labels[s["from"]] = TRAP[k]
    for s in steps:
        s["t"] = pretty(s["t"], prog)
    lows = {n: min([s["m"][0] for s in steps if "m" in s and on(s["m"][0]) == n] + [a for a in labels if on(a) == n] + [stacks[n][1] - 16]) & ~15 for n in stacks}
    spans = [(lo, (stacks[n][1] - lo) // 4) for n, lo in lows.items()]
    for when, state in ((rows[begin]["n"] - 1, start), (rows[end - 1]["n"], st)):    # 独立核对
        real, regs = dump(elf, when, spans)
        wrong = [f"{a:08x}: {state.word(a):08x} / {v:08x}" for a, v in real.items() if state.word(a) != v]
        wrong += [f"{n}: {state.reg.get(n, 0):08x} / {v:08x}" for n, v in regs.items() if state.reg.get(n, 0) != v]
        if wrong or len(real) != sum(n for _, n in spans) or len(regs) != 32:
            sys.exit(f"重放的结果和模拟器第 {when} 条之后的不一样：{wrong[:4]}")
    words = {n: [[a, start.word(a), labels.get(a, "")] for a in range(stacks[n][1] - 4, lo - 4, -4)] for n, lo in lows.items()}
    return {"kind": kind, "n": rows[begin]["n"] - 1, "steps": steps, "stacks": words, "regs": {r: start.reg.get(r, 0) for r in REGS}, "pc": rows[begin]["pc"],
            "vars": {n: start.word(a) for a, n in var.items()}, "top": {n: hi for n, (_, hi) in stacks.items()},
            "names": {f"{r['pc']:x}": prog.where(r["pc"]) for r in rows[begin:end + 1]}, "next": rows[end]["pc"]}


def main() -> int:
    elfs = [Path(a) for a in sys.argv[1:] if not a.startswith("-")]
    out = [scene(elfs[0], "coop"), scene(elfs[1], "preempt")]
    if "--json" in sys.argv:
        print(json.dumps(out, separators=(",", ":")))
        return 0
    for d in out:
        runs = []
        for s in d["steps"]:
            if not runs or runs[-1][0] != s["f"]:
                runs.append([s["f"], 0])
            runs[-1][1] += 1
        print(f"{d['kind']}：{len(d['steps'])} 条指令：" + "，".join(f"{f} {n}" for f, n in runs))
        print("  栈上的字：" + "；".join(f"{n} {len(w)} 个，有名字的 {sum(bool(x[2]) for x in w)} 个" for n, w in d["stacks"].items()) + "。寄存器和内存都和模拟器停下来打印的一致")
    return 0


if __name__ == "__main__":
    sys.exit(main())

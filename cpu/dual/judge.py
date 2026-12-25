#!/usr/bin/env python3
"""检查双发射一章的练习（make ex-名字 调用）。用法：python3 -B judge.py 名字 ex|sol

每一项都拿真实的仿真来比，不存标准答案。通过时最后一行以 PASS 开头，退出码 0。
"""
from __future__ import annotations

import importlib.util
import json
import random
import re
import subprocess
import sys
from functools import reduce
from pathlib import Path

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[1]
sys.path.insert(0, str(ROOT / "tools"))
import rvasm  # noqa: E402
import rvsim  # noqa: E402
from env import tool_env  # noqa: E402

OUT = HERE / "build"
ISA = "rv32im_zicsr_zicntr"


def make(*args: str) -> tuple[int, str]:
    p = subprocess.run(["make", "-s", *args], cwd=HERE, env=tool_env(), stdin=subprocess.DEVNULL, stdout=subprocess.PIPE, stderr=subprocess.STDOUT)
    return p.returncode, p.stdout.decode("utf-8", "replace")


def fail(why: str) -> int:
    print(f"FAIL  {why}")
    return 1


def need(ok: bool, why: str) -> None:
    if not ok:
        sys.exit(fail(why))


def says(out: str, n: int = 8) -> str:
    """输出里值得给人看的那几行。"""
    keep = [t for t in out.split("\n") if re.match(r"FAIL|      (模拟器|处理器|反例)|%?(Warning|Error)|\S+\.sv:\d+", t)]
    return "\n".join((keep or out.strip().split("\n")[-n:])[:n])


def trace(prog: str, *args: str) -> dict:
    """一个程序的发射记录：rows 每条指令一行，why 是 周期 → 两个槽空着的原因。"""
    rc, out = make(f"slots-{prog}", "VIEW=--json", *args)
    need(rc == 0 and out.lstrip().startswith("{"), f"{prog} 没有跑起来：\n{says(out)}")
    return json.loads(out.strip().split("\n")[-1])


def cycles(prog: str, *args: str) -> tuple[int, int]:
    """（周期数，指令数），逐条和模拟器核对过。"""
    rc, out = make(f"cosim-{prog}", *args)
    m = re.search(r"共 (\d+) 个周期，(\d+) 条指令", out)
    need(rc == 0 and m is not None, f"{prog} 算错了：\n{says(out)}")
    return int(m.group(1)), int(m.group(2))


# ───────────────────────── ① 能不能一起走 ─────────────────────────
WORD = {5: "单独", 6: "相关", 7: "访存", 8: "分支", 9: "乘除"}               # why_t 的编号 → 练习里用的词


def pairs(d: str) -> int:
    lines = [m.groups() for t in (HERE / d / "pairs.txt").read_text(encoding="utf-8").split("\n") if (m := re.match(r"(\w)\. (.+?)；(.+?)=\s*(\S*)", t))]
    need(len(lines) == 8, "八行的格式被改动了：只改等号右边")
    # 每一对前后都隔一条必须单独走的 csrw，再到真正的处理器上看它们怎么走
    text = "        la s0, v\n        li a1, 21\n        li a2, 3\n        li a3, 4\n        li a5, 5\n        csrw mscratch, zero\n"
    for _, a, b, _ in lines:
        text += f"        {a.strip()}\n        {b.strip()}\n        csrw mscratch, zero\n"
    src = OUT / "ex_pairs.s"
    OUT.mkdir(exist_ok=True)
    src.write_text(text + "end:    ebreak\n        .data\nv:      .word 1, 2, 3, 4\n", encoding="utf-8")
    t = trace("ex_pairs", f"SRC={src}")
    marks = [k for k, r in enumerate(t["rows"]) if "mscratch" in r["text"]]
    bad = 0
    for (name, a, b, got), k in zip(lines, marks):
        first, second = t["rows"][k + 1], t["rows"][k + 2]
        want = "能" if first["d"] == second["d"] else WORD.get(t["why"][str(first["d"])][1], "?")
        if got in ("?", "？", ""):
            bad += fail(f"{name}：还没有填")
        elif got != want:
            bad += fail(f"{name}：填的是“{got}”，处理器不是这样做的（{a.strip()} 和 {b.strip()}）")
    if bad:
        return 1
    print("PASS  pairs：八对都和处理器的做法一致")
    return 0


# ───────────────────────── ② 换次序 ─────────────────────────
def loop(d: str) -> int:
    path = HERE / d / "loop.s"
    ref = (HERE / "sol/loop.s").read_text(encoding="utf-8")

    def shape(text: str) -> list[str]:                               # 偏移可以改，别的都不许动
        code = text.split("loop:")[1].split("ebreak")[0]
        return sorted(re.sub(r"-?\d+\(", "(", re.sub(r"\s+", " ", t.split("#")[0]).strip()) for t in code.split("\n") if t.split("#")[0].strip())
    text = path.read_text(encoding="utf-8")
    need("loop:" in text and shape(text) == shape(ref), "循环体里的指令变了：只许换先后、改访存的偏移，不许增减")
    need(text.split("loop:")[0].split("la ")[1:] == ref.split("loop:")[0].split("la ")[1:], "循环前面的部分被改动了")
    sim = rvsim.Sim("small", ISA)
    sim.load_words(rvasm.assemble(text).words)
    sim.run(10000)
    img = rvasm.assemble(text)
    data, copy = ([sim.read(img.symbols[name] + 4 * k, 4) for k in range(32)] for name in ("src", "dst"))
    plus, xor = sum(data), reduce(lambda a, b: a ^ b, data)
    need(sim.x[13] == plus and sim.x[14] == xor and copy == data, f"结果变了：a3 应当是 {plus}，a4 应当是 {xor}，dst 应当和 src 一样（现在 a3 = {sim.x[13]}，a4 = {sim.x[14]}）")
    n, insns = cycles("ex_loop", f"SRC={path}")
    print(f"{insns} 条指令，{n} 个周期，IPC = {insns / n:.2f}")
    if n > 144:                                                      # 4 × 32，加上头尾和第一次猜错
        return fail(f"还能更快：每圈 4 个周期时，一共不到 145 个。用 make slots-ex_loop SRC={d}/loop.s 看看空槽在哪里")
    print("PASS  loop")
    return 0


# ───────────────────────── ③ 配对规则 ─────────────────────────
def rule(d: str) -> int:
    f = f"DUT={d}/rule/pair_rule__mine.sv"
    for target in (["cosim-all"], ["dense"], ["irq"]):
        rc, out = make(*target, f)
        need(rc == 0, f"make {target[0]} {f} 没有通过，有的指令不该一起走：\n{says(out)}")
        print(f"make {target[0]}：结果都对")
    rc, out = make("model", f)
    if rc:
        print(says(out, 6))
        return fail("结果都对，周期数却和 model.py 说的不一样：有能配的对子没有配上")
    print(out.strip().split("\n")[-1])
    before, after = cycles("vadd2", "DUAL=0")[0], cycles("vadd2", f)[0]
    print(f"vadd2：一次一条要 {before} 个周期，现在 {after} 个")
    # 那 55 个程序里，碰巧没有哪两条挨着写同一个寄存器；正文的九对里有，再拿它比一次
    mine, right = cycles("pairs", f)[0], cycles("pairs")[0]
    if mine != right:
        return fail(f"正文的九对指令（prog/pairs.s）要 {mine} 个周期，应当是 {right} 个：有能配的对子没有配上，用 make slots-pairs {f} 看是哪一对")
    print("PASS  rule")
    return 0


# ───────────────────────── ④ 存数的数据晚一步给 ─────────────────────────
STORES = "GENFLAGS=--near 0.9 --dist 2 --mix store=40,load=20"


def storedata(d: str) -> int:
    f = f"DUT={d}/storedata/core_dual__storedata.sv"
    n = {prog: (cycles(prog)[0], cycles(prog, f)[0]) for prog in ("vadd", "gray", "table", "mix2")}
    print("周期数：" + "，".join(f"{prog} {a} → {b}" for prog, (a, b) in n.items()))
    slower = [prog for prog, (a, b) in n.items() if b > a]
    need(not slower, f"{'、'.join(slower)} 反而变慢了")
    for target in (["cosim-all"], ["vsim-random", "N=60", STORES], ["irq"], ["fv", "DEPTH=6"]):
        rc, out = make(*target, f)
        need(rc == 0, f"make {target[0]} {f} 没有通过：\n{says(out)}")
        print("通过：" + out.strip().split("\n")[-1])
    if n["vadd"][1] > n["vadd"][0] - 16:                              # 16 圈，每圈的 add 和 sw 从前后脚变成一起走
        return fail("结果都对，但 vadd 没有变快：add 和紧跟着的 sw 应当能一起走，每圈省一个周期")
    print("PASS  storedata")
    return 0


# ───────────────────────── ⑤ 找错误 ─────────────────────────
def hunt(d: str) -> int:
    src = f"SRC={d}/hunt.s"
    words = rvasm.assemble((HERE / d / "hunt.s").read_text(encoding="utf-8")).words
    n, _ = cycles("ex_hunt", src)
    need(words.count(0x00100073) >= 1 and len(words) <= 12, f"程序有 {len(words)} 条指令，最多 12 条，而且要以 ebreak 结束")
    rc, out = make("cosim-ex_hunt", src, "BUG=core_dual__hunt")
    if rc == 0:
        return fail("有错的那颗也跑对了：它还藏得好好的")
    seen = "\n".join(x.replace("FAIL  ", "") for x in says(out).split("\n") if "$finish" not in x)         # tools/grade.py 看见 FAIL 就算没过；这里引用的是有错的那颗说的话
    print(f"正确的处理器跑对了（{len(words)} 条指令，{n} 个周期）；有错的那颗：\n{seen}\nPASS  hunt")
    return 0


# ───────────────────────── ⑥ 排指令的工具 ─────────────────────────
class Insn:
    """练习看到的一条指令。text 原文；reads 要读的寄存器编号（集合，不含 x0）；writes 写的寄存器编号，不写是 0；
    load、store、mul 是不是取数、存数、乘除；late 结果是不是晚一个周期才有（取数和乘除）。"""
    def __init__(self, text: str, symbols: dict[str, int]):
        self.text = text
        i = rvsim.decode(rvasm.encode_one(text, 0, symbols))
        kind = rvsim.INSNS[i.name][0]
        self.reads = {getattr(i, f) for f in {"R": ("rs1", "rs2"), "S": ("rs1", "rs2"), "B": ("rs1", "rs2"), "I": ("rs1",), "SH": ("rs1",), "L": ("rs1",)}.get(kind, ())} - {0}
        self.writes = i.rd if kind in ("R", "I", "SH", "L", "U", "J") else 0
        self.load, self.store = kind == "L", kind == "S"
        self.mul = i.name[:3] in ("mul", "div", "rem")
        self.late = self.load or self.mul
        self.jumps = kind in ("B", "J") or i.name in ("jalr", "ebreak")

    def __repr__(self) -> str:
        return self.text


def sched(d: str) -> int:
    path = HERE / d / "sched.py"
    spec = importlib.util.spec_from_file_location("sched", path)
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    OUT.mkdir(exist_ok=True)
    total = [0, 0]
    for name in ("vadd", "gray", "butterfly", "dot2", "hash"):
        text = (HERE / f"prog/{name}.s").read_text(encoding="utf-8")
        code, _, data = text.partition(".data")
        symbols = {m: 0 for m in re.findall(r"^\s*(\w+):", text, re.M)}
        labels = re.findall(r"^\s*(\w+):", data, re.M)
        # 只排循环体：loop: 和 bnez 之间
        head, _, rest = code.partition("loop:")
        body = [t.split("#")[0].strip() for t in rest.split("bnez")[0].split("\n") if t.split("#")[0].strip()]
        tail = "bnez" + rest.split("bnez", 1)[1]
        block = [Insn(t, symbols) for t in body]
        got = mod.schedule(list(block), Insn(tail.split("\n")[0].split("#")[0].strip(), symbols))
        need(sorted(map(id, got)) == sorted(map(id, block)), f"{name}：schedule 返回的必须还是原来那些指令，一条不多、一条不少")
        made = OUT / f"sched_{name}.s"
        made.write_text(head + "loop:   " + "\n        ".join(x.text for x in got) + "\n        " + tail + ("\n        .data" + data if data else ""), encoding="utf-8")
        ends = []
        for t in (text, made.read_text(encoding="utf-8")):
            sim = rvsim.Sim("small", ISA)
            img = rvasm.assemble(t)
            sim.load_words(img.words)
            sim.run(100000)
            memory = [sim.read(a, 4) for a in range(min(img.symbols[m] for m in labels), 4 * len(img.words), 4)]
            ends.append(([v for k, v in enumerate(sim.x) if not 5 <= k <= 7 and k < 28], memory))        # 临时寄存器 t0 – t6 里剩下什么不管
        need(ends[0] == ends[1], f"{name}：换过次序以后结果变了。排好的程序在 build/sched_{name}.s")
        a, b = cycles(name)[0], cycles(f"sched_{name}", f"SRC={made}")[0]
        total[0] += a
        total[1] += b
        print(f"{name:<10} {a:>4} → {b:>4} 个周期")
    print(f"合计       {total[0]:>4} → {total[1]:>4} 个周期，省了 {100 * (1 - total[1] / total[0]):.0f} %")
    if total[1] > LIMIT:
        return fail(f"结果都对，还不够快：合计要不超过 {LIMIT} 个周期")
    small_blocks(mod)
    print("另外 200 小段随便凑的指令，换过次序以后结果也都没有变")
    print("PASS  sched")
    return 0


def small_blocks(mod) -> None:
    """五个循环里碰巧没有的两种先后：两条写同一个寄存器，一存一取撞在同一个地址。凑 200 小段，只比结果，不比快慢。"""
    rng, regs = random.Random(7), ("t0", "t1", "t2", "a3", "a4")
    start = "        la s0, cell\n        la s1, cell\n" + "".join(f"        li {r}, {v}\n" for r, v in zip(regs, (3, 5, 7, 11, 13)))

    def final(order: list[str]) -> list[int]:
        img = rvasm.assemble(start + "".join(f"        {t}\n" for t in order) + "        ebreak\n        .data\ncell:   .word 17, 19\n")
        sim = rvsim.Sim("small", ISA)
        sim.load_words(img.words)
        sim.run(1000)
        return [sim.x[k] for k in (5, 6, 7, 13, 14)] + [sim.read(img.symbols["cell"] + 4 * k, 4) for k in range(2)]
    for _ in range(200):
        body = []
        for _ in range(rng.randint(4, 8)):
            d, x, y = (rng.choice(regs) for _ in range(3))
            at = f"{4 * rng.randrange(2)}({rng.choice(('s0', 's1'))})"
            body.append(rng.choice((f"add {d}, {x}, {y}", f"sub {d}, {x}, {y}", f"mul {d}, {x}, {y}", f"addi {d}, {x}, {rng.randint(1, 9)}", f"lw {d}, {at}", f"sw {x}, {at}")))
        block = [Insn(t, {}) for t in body]
        got = mod.schedule(list(block), Insn("bnez a4, loop", {"loop": 0}))
        need(sorted(map(id, got)) == sorted(map(id, block)), "schedule 返回的必须还是原来那些指令，一条不多、一条不少")
        order = [x.text for x in got]
        need(final(body) == final(order), f"五个循环都对，可是有一小段换过次序以后结果变了（s0 和 s1 指着同一个地方）：\n      原来：{'；'.join(body)}\n      排成：{'；'.join(order)}")


LIMIT = 460
ALL = {"pairs": pairs, "loop": loop, "rule": rule, "storedata": storedata, "hunt": hunt, "sched": sched}
if __name__ == "__main__":
    if len(sys.argv) != 3 or sys.argv[1] not in ALL:
        sys.exit(__doc__)
    sys.exit(ALL[sys.argv[1]](sys.argv[2]))

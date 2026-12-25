#!/usr/bin/env python3
"""核对“RV32 实验台”页面里的 JavaScript：汇编器、反汇编、模拟器、退一步、五级流水、示例程序和练习。

    python3 tools/test_playground.py                    全部（几分钟，大半花在 RTL 仿真上）
    python3 tools/test_playground.py asm sim            只做这几项：asm disasm sim official back pipe say programs
    python3 tools/test_playground.py --quick            每项少跑一些
    python3 tools/test_playground.py ui                 在真实的 Chrome 里操作做好的页面（要先构建页面；不点名就不做）
    python3 tools/test_playground.py --selftest         植入错误：把 JavaScript 故意改错一处，看上面这些检查抓不抓得住（界面的：--selftest ui）

标准答案各不相同，都不是 JavaScript 自己：
    asm       tools/rvasm.py：每种指令写法、两份语料、随机程序、故意写坏的源代码；字节、符号、列表、报错的行号和文字都要相同
    disasm    tools/rvsim.py 的反汇编：全部 65536 个 16 位编码，加上几十万个 32 位编码
    sim       tools/rvsim.py：官方指令测试（两种地图）和几千个随机程序，逐条比较退休记录，再比较停机时的全部状态
    official  官方指令测试的源代码（用 gcc -E 展开宏）：先经过两份汇编器，字节相同；再运行，必须通过
    back      从头走一遍时留下的状态：任意往回跳、往前跳，状态都要和当时一样
    pipe      Icarus 仿真的 RTL（cpu/pipe/core_pipe.sv）：八种开关组合，外加四种单独拨 BYPASS 的；逐周期比较五级里各是哪条指令、停顿、冲刷、转发，
              以及写出的值；关掉开关时算错的寄存器，也要和“RTL 的结果减去 rvsim.py 的结果”相同
    say       每条指令的讲解里写出的数，和退休记录里的对得上
    programs  示例程序的结果；十道练习的骨架通不过、参考答案通过
    ui        按键、刷新、断点、报错的说明、练习、时空图，还有《RV32 指令卡》的查询框：test_playground_ui.js 通过 Chrome 的调试口操作页面

退出码：0 全部通过，1 有的不对，3 没有核对（电脑上没有 node，页面里的 JavaScript 在命令行里跑不起来）。
"""
from __future__ import annotations

import argparse
import hashlib
import json
import os
import random
import re
import shutil
import subprocess
import sys
import time
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
for sub in ("tools", "tools/book", "tools/tests", "src/gens"):
    sys.path.insert(0, str(ROOT / sub))
import playground  # noqa: E402  src/gens/playground.py
import rv_rvc  # noqa: E402
import rvasm  # noqa: E402
import rvsim  # noqa: E402
from env import riscv_prefix, tool_env, which  # noqa: E402

OUT = ROOT / "build" / "playground" / str(os.getpid())                    # 每个进程用自己的目录，同时跑两份也不会互相踩
ASM = ROOT / "tools" / "tests" / "asm"
HEX = ROOT / "cpu" / "tests" / "hex"
QUICK = False


class Mismatch(Exception):
    """某一项检查发现两边不同。"""


class Node:
    """一个装着实验台代码的 node 进程；patches 是要故意改错的地方。"""

    def __init__(self, patches: list[dict] | None = None):
        self.p = subprocess.Popen(["node", str(ROOT / "tools" / "test_playground.js")], stdin=subprocess.PIPE, stdout=subprocess.PIPE, text=True,
                                  encoding="utf-8", env=tool_env())
        got = self("load", tables=playground.isa_tables(), patches=patches or [])
        if "error" in got:
            raise SystemExit(got["error"])

    def __call__(self, cmd: str, **args) -> dict:
        self.p.stdin.write(json.dumps({"cmd": cmd, **args}, ensure_ascii=False) + "\n")
        self.p.stdin.flush()
        line = self.p.stdout.readline()
        if not line:
            raise SystemExit("node 进程退出了")
        got = json.loads(line)
        if "crash" in got:
            raise Mismatch(f"JavaScript 抛出异常：{got['crash'][:600]}")
        return got

    def close(self) -> None:
        self.p.stdin.close()
        self.p.wait()


# ───────────────────────── 汇编器 ─────────────────────────
def py_asm(text: str, base: int = 0, compress: bool = False) -> dict:
    try:
        img = rvasm.assemble(text, base, "x.s", compress)
    except rvasm.AsmError as e:
        return {"ok": False, "errors": [[x.line, x.msg] for x in [e, *e.others]]}
    return {"ok": True, "data": img.data.hex(), "symbols": [[n, str(v)] for n, v in img.symbols.items()], "listing": [list(r) for r in img.listing]}


def same_asm(js: Node, text: str, base: int = 0, compress: bool = False, what: str = "") -> dict:
    want, got = py_asm(text, base, compress), js("asm", text=text, base=base, compress=compress)
    if want != got:
        for key in want:
            if want[key] != got.get(key):
                a, b = want[key], got.get(key)
                if isinstance(a, list) and isinstance(b, list):
                    k = next((k for k in range(min(len(a), len(b))) if a[k] != b[k]), min(len(a), len(b)))
                    a, b = a[k:k + 2], b[k:k + 2]
                raise Mismatch(f"{what or '汇编'}：{key} 不同\n  rvasm.py {str(a)[:300]}\n  页面     {str(b)[:300]}\n  源代码 {text[:300]!r}")
        raise Mismatch(f"{what}：一边成功一边报错\n  rvasm.py {str(want)[:300]}\n  页面     {str(got)[:300]}\n  源代码 {text[:300]!r}")
    return want


NUMBERS = ["0", "1", "-1", "2047", "2048", "-2048", "-2049", "31", "32", "4", "-4", "0x7ff", "0xfff", "0x1000", "0xfffff", "0x100000", "0b101", "010", "09", "'a'", "'\\n'", "1 + 2 << 3",
           "(4 | 1) - 1", "%hi(there)", "%lo(there)", "there", "K", "K * 2", "~K", "-K", "0x80000000", "0xffffffff", "4294967296", "7 / 2", "-7 % 4", "1 / 0", "nope", "1f", "1b", ".", ". + 8", "", "16", "124", "-32"]
REGS = [*rvasm.REGISTERS, "x32", "A0", "t7", "sp ", "a", "zero", "a0", "a1", "s0", "s1", "sp"]


def one_form(rng: random.Random, op: str, shape: str) -> str:
    """按操作数的写法随机填空；大多数合法，故意留一些不合法的。"""
    def fill(m: re.Match) -> str:
        w = m.group()
        if w in ("rd", "rs1", "rs2", "sp"):
            return "sp" if w == "sp" and rng.random() < 0.9 else rng.choice(REGS) if rng.random() < 0.25 else rng.choice(["a0", "a1", "s0", "s1", "a5", "t0", "x9", "x15"])
        if w == "csr":
            return rng.choice([*rvasm.CSRS, "0x123", "mstatuss", "4096", "0"])
        if w == "set":
            return rng.choice(["rw", "iorw", "r", "w", "0", "wr", "io", ""])
        if w == "fa":                                                     # funct3、funct7、.insn 的长度和机器码：多数时候给合法的值
            return str(rng.randrange(8 if rng.random() < 0.9 else 12))
        if w == "fb":
            return str(rng.randrange(128 if rng.random() < 0.9 else 140))
        if w == "size":
            return rng.choice(["2", "4", "4", "3"])
        if w == "code":
            return hex(rng.getrandbits(rng.choice([16, 32, 32])) | rng.choice([0, 3, 3]))
        if w == "target":
            return rng.choice(["there", "1b", "1f", "here", "0", "4", "0x100", "6", "here + 4", "nope", "."])
        return rng.choice(NUMBERS) if rng.random() < 0.7 else str(rng.randrange(-40, 200))
    text = re.sub(r"[a-z]+[12]?", fill, shape)
    if rng.random() < 0.04:
        text += ", a0"
    if rng.random() < 0.04:
        text = text.rpartition(",")[0]
    return f"{op} {text}".strip()


SHAPES = {"R": "rd, rs1, rs2", "I": "rd, rs1, imm", "SH": "rd, rs1, imm", "L": "rd, imm(rs1)", "S": "rs2, imm(rs1)", "B": "rs1, rs2, target", "U": "rd, imm", "J": "rd, target",
          "CSR": "rd, csr, rs1", "CSRI": "rd, csr, imm", "LR": "rd, (rs1)", "AMO": "rd, rs2, (rs1)", "FENCE": "set, set", "SYS": ""}
PSEUDO_SHAPES = {"csr": "rd, csr", "csrw": "csr, rs1", "csrs": "csr, rs1", "csrc": "csr, rs1", "csrwi": "csr, imm", "csrsi": "csr, imm", "csrci": "csr, imm", "csrr": "rd, csr",
                 "la": "rd, target", "j": "target", "jal": "target", "call": "target", "tail": "target", "jr": "rs1", "li": "rd, imm"}


def forms() -> list[tuple[str, str]]:
    """每种写法一项：(助记符, 操作数的样子)。"""
    out = [(op, SHAPES[row[0]]) for op, row in rvasm.OPCODES.items()]
    for (op, n) in [*rvasm.PSEUDO, ("li", 2)]:
        shape = PSEUDO_SHAPES.get(op) if (op, n) not in (("jalr", 1), ("jalr", 3)) else ("rs1" if n == 1 else "rd, rs1, imm")
        if shape is None:
            shape = {0: "", 1: "rd", 2: "rs1, target" if op.startswith("b") else "rd, rs1", 3: "rs1, rs2, target"}[n]
        out.append((op, shape))
    out += [(name, row.operands.replace("hi20", "imm")) for name, row in rv_rvc.BY_NAME.items()] + [("c.unimp", "")]
    kinds = {"r": ", fa, fb, rd, rs1, rs2", "i": ", fa, rd, imm(rs1)", "s": ", fa, rs2, imm(rs1)", "sb": ", fa, rs1, rs2, target", "b": ", fa, rs1, rs2, target",
             "u": ", rd, imm", "uj": ", rd, target", "j": ", rd, target"}
    return out + [(f".insn {k} {op}", v) for k, v in kinds.items() for op in ("CUSTOM_0", "OP", "0x5b", "0x0a")] + [(".insn", "code"), (".insn", "size, code")]


DIRECTIVES = [".word", ".half", ".byte", ".dword", ".short", ".long", ".2byte", ".4byte", ".8byte", ".quad", ".zero", ".space", ".align", ".balign", ".org", ".equ x,", ".set y,", ".globl", ".option",
              ".section", ".text", ".data", ".foo", ".wrod"]
STRINGS = ['"abc"', '"a\\n\\t\\"b"', '"中文"', '"\\101\\0"', '"\\400"', '"\\q"', 'abc', '"unterminated', '"a", "b"', '"#//"']


def check_asm(js: Node) -> str:
    import test_rvasm
    n = 0
    corpora = {f.name: f.read_text(encoding="utf-8") for f in sorted(ASM.glob("*.s"))}
    for name, text in corpora.items():
        for base in (0, 0x8000_0000):
            for compress in (False, True):
                same_asm(js, text.replace(".option norvc", ".option rvc") if compress else text, base, compress, name)
                n += 1
    rng, every = random.Random(11), forms()
    good = set()
    for op, shape in every:
        for _ in range(30 if QUICK else 120):
            line = one_form(rng, op, shape)
            text = f".equ K, 12\nhere: nop\n1: nop\n{line}\n1: nop\nthere: nop\n.data\nd: .word there\n"
            if same_asm(js, text, rng.choice([0, 0x8000_0000]), rng.random() < 0.3, line)["ok"]:
                good.add((op, shape))
            n += 1
    missing = [f"{op} {shape}" for op, shape in every if (op, shape) not in good and "0x0a" not in op]        # 0x0a 的最低两位不是 11，本来就不合法
    if missing:
        raise Mismatch(f"这些写法一次都没有合法地用到，等于没有测：{missing[:5]}")
    far = {"beq a0, a1,": 13, "bltu s0, a1,": 13, "bnez a0,": 13, "bgtz t0,": 13, "jal t0,": 21, "j": 21, "jal": 21, "call": 31, "tail": 31, "la a0,": 31, "c.beqz a0,": 9, "c.bnez s1,": 9, "c.j": 12, "c.jal": 12}
    for op, top in far.items():                                           # 跳得远近不同：立即数的每一位都轮到，刚好够得着和差一点够不着的也有
        for k in range(1, top + 1):
            for d in {2 ** k - 4, 2 ** k - 2, 2 ** k, 2 ** k + 2, 2 * rng.randrange(2 ** (k - 1), 2 ** k)}:
                for sign in "+-":
                    same_asm(js, f"{op} . {sign} {d}\n", rng.choice([0, 0x4000_0000, 0x8000_0000]), rng.random() < 0.5, op)
                    n += 1
    for _ in range(600 if QUICK else 3000):                               # 指示符和字符串
        lines = []
        for _ in range(rng.randrange(1, 5)):
            if rng.random() < 0.3:
                lines.append(f"{rng.choice(['.ascii', '.asciz', '.string'])} {rng.choice(STRINGS)}")
            else:
                op = rng.choice(DIRECTIVES)
                arg = rng.choice(["rvc", "norvc", "push", "pop"]) if op == ".option" else rng.choice([".text", ".rodata", ".data"]) if op == ".section" else ", ".join(rng.choice(NUMBERS) for _ in range(rng.randrange(0, 4)))
                lines.append(f"{rng.choice(['', '', 'L%d: ' % rng.randrange(9)])}{op} {arg}")
        same_asm(js, "there: nop\n.equ K, 5\n" + "\n".join(lines) + "\n.align 2\nnop\n", 0, False)
        n += 1
    for source, line, needle in test_rvasm.NEGATIVE:                      # rvasm 自己的“应当报错”清单
        got = same_asm(js, source)
        if got["ok"] or got["errors"][0][0] != line or needle not in got["errors"][0][1]:
            raise Mismatch(f"应当报错的 {source!r}：{got}")
        n += 1
    for seed in range(4 if QUICK else 24):                                # 随机的长程序
        program, _ = test_rvasm.RandomProgram(seed, 300, 60, compressible=seed % 2 == 1).build()
        same_asm(js, program, rng.choice([0, 0x8000_0000]), seed % 2 == 1, f"随机程序 {seed}")
        n += 1
    pool = [t for text in corpora.values() for t in text.split("\n") if t.strip()] + [t for _, text in playground_sources() for t in text.split("\n") if t.strip()]
    junk = list("abcxs019 ,():#\"'\\+-*/%.\t，（）：１٣中&|^~<>") + ["//", "0x", "%hi(", "sp", "x", "1f", "\\n"]
    for _ in range(1500 if QUICK else 12000):                             # 写坏的源代码：在真实的行里增删改几个字符
        lines = [rng.choice(pool) for _ in range(rng.randrange(1, 6))]
        k = rng.randrange(len(lines))
        t = lines[k]
        for _ in range(rng.randrange(1, 4)):
            at = rng.randrange(len(t) + 1)
            t = rng.choice([t[:at] + rng.choice(junk) + t[at:], t[:at] + t[at + 1:], t[:at] + rng.choice(junk) + t[at + 1:]])
        lines[k] = t
        same_asm(js, "\n".join(lines) + "\n", 0, rng.random() < 0.2)
        n += 1
    return f"{n} 份源代码（{len(every)} 种写法）"


# ───────────────────────── 反汇编 ─────────────────────────
def check_disasm(js: Node) -> str:
    rng, total = random.Random(5), 0
    ops = sorted({m & 0x7F for _, m in rvsim.INSNS.values()})
    batches = [(list(range(0x10000)), 0x1000), (list(range(0x10000)), None)]
    for _ in range(3 if QUICK else 12):
        words = []
        for _ in range(25000):
            w = rng.getrandbits(32)
            r = rng.random()
            if r < 0.6:
                w = w & ~0x7F | rng.choice(ops)
            if r < 0.3:
                w = w & 0x01FF_FFFF | rng.choice([0, 0x20, 1]) << 25
            elif r < 0.4:
                w = rng.choice(list(rvsim.INSNS.values()))[1] ^ (1 << rng.randrange(32) if rng.random() < 0.5 else 0)
            words.append(w)
        batches.append((words, rng.choice([None, 0x8000_0000, 0x40])))
    for words, pc in batches:
        got = js("disasm", raws=words, pc=pc)["texts"]
        for w, text in zip(words, got):
            if text != rvsim.disasm(w, pc):
                raise Mismatch(f"反汇编 {w:08x}：rvsim.py “{rvsim.disasm(w, pc)}”，页面“{text}”")
        total += len(words)
        rvsim._decoded.clear()
    return f"{total} 个编码"


# ───────────────────────── 模拟器 ─────────────────────────
def py_run(data: bytes, map: str = "small", isa: str | None = None, max: int = 200_000, input: str = "", ram: int | None = None) -> dict:
    sim, lines, error = rvsim.Sim(map, isa, ram), [], ""
    sim.ram[:len(data)] = data
    sim.dev.rx += input.encode("latin-1")
    try:
        sim.run(max, lambda r: lines.append(r.line()))
    except rvsim.SimError as e:
        error = str(e)
    return {"lines": lines, "error": error, "count": sim.count, "regs": list(sim.x), "pc": sim.pc, "exit": sim.dev.exit_code, "uart": bytes(sim.uart).hex(), "priv": sim.priv,
            "written": sum(1 << r for r in sim.written), "csr": sim.csr, "ram": hashlib.sha256(sim.ram).hexdigest()}


def same_run(js: Node, data: bytes, what: str, **opt) -> dict:
    want = py_run(data, **opt)
    got = js("run", data=data.hex(), map=opt.get("map", "small"), isa=opt.get("isa"), max=opt.get("max", 200_000), input=opt.get("input", ""), ram=opt.get("ram"))
    # 出错的那一步 rvsim 抛出异常时还没有调用 on_retire，页面也没有记下那一行；中断入口的 lines 两边都有
    if want != got:
        for key in want:
            if want[key] != got[key]:
                a, b = want[key], got[key]
                if key == "lines":
                    k = next((k for k in range(min(len(a), len(b))) if a[k] != b[k]), min(len(a), len(b)))
                    a, b = f"第 {k + 1} 条 {a[k:k + 1]}（{rvsim.disasm(int(a[k].split()[1], 16)) if k < len(a) else ''}）", b[k:k + 1]
                raise Mismatch(f"{what}：{key} 不同\n  rvsim.py {str(a)[:400]}\n  页面     {str(b)[:400]}")
    return want


def hex_bytes(f: Path) -> bytes:
    return b"".join(w.to_bytes(4, "little") for w in rvsim.read_hex(f))


R_OPS = [n for n, row in rvasm.OPCODES.items() if row[0] == "R"]
AMO_OPS = [n for n, row in rvasm.OPCODES.items() if row[0] == "AMO"]


def random_program(seed: int, length: int = 120, isa: str = "rv32imac_zicsr") -> str:
    """一定会停的随机程序：分支只往前跳，访存落在一小块数据上；开了 CSR 时故意放进不对齐、非法、越界、ecall，让 handler 跳过它们。"""
    rng, traps = random.Random(seed), "zicsr" in isa
    m, a = "m" in isa[4:].split("_")[0], "a" in isa[4:].split("_")[0]
    regs = [r for r in rvasm.ABI_NAMES if r not in ("s0", "s1")]
    edge = [0, 1, -1, 2, 31, 32, 0x7FFF_FFFF, -0x8000_0000, 0xFF, 0x8000, -2048]
    ops = [o for o in R_OPS if m or not re.match("mul|div|rem", o)]
    r = lambda: rng.choice(regs)                                        # noqa: E731
    out = ["        la    s0, data"]
    if traps:
        out += ["        la    s1, handler", f"        csrw  mtvec, s1"]
    out += [f"        li    {x}, {rng.choice([*edge, rng.getrandbits(32) - (1 << 31)])}" for x in regs[1:]]

    def one() -> str:
        k = rng.random()
        if k < 0.34:
            return f"{rng.choice(ops)} {r()}, {r()}, {r()}"
        if k < 0.52:
            return f"{rng.choice(['addi', 'slti', 'sltiu', 'xori', 'ori', 'andi'])} {r()}, {r()}, {rng.choice([0, 1, -1, 2047, -2048, rng.randrange(-2048, 2048)])}"
        if k < 0.60:
            return f"{rng.choice(['slli', 'srli', 'srai'])} {r()}, {r()}, {rng.randrange(32)}"
        if k < 0.66:
            return f"{rng.choice(['lui', 'auipc'])} {r()}, {rng.getrandbits(20)}"
        if k < 0.84:
            op = rng.choice("lb lbu lh lhu lw sb sh sw".split())
            size = {"b": 1, "h": 2, "w": 4}[op[1]]
            off = rng.randrange(0, 128, size) + (rng.randrange(4) if traps and rng.random() < 0.05 else 0)
            return f"{op} {r()}, {off}(s0)"
        if a and k < 0.90:
            return rng.choice([f"{rng.choice(AMO_OPS)} {r()}, {r()}, (s0)", f"lr.w {r()}, (s0)"])
        if traps and k < 0.96:
            return rng.choice([f"csrrw {r()}, mscratch, {r()}", f"csrrs {r()}, mscratch, {r()}", f"csrrc {r()}, mscratch, {r()}", f"csrrwi {r()}, mscratch, {rng.randrange(32)}",
                               f"csrr {r()}, {rng.choice(['mstatus', 'mepc', 'mcause', 'mtval', 'misa', 'mcycle', 'minstret', 'mhartid', 'mip', 'mcycleh', '0x7c0'])}",
                               "ecall", ".word 0xffffffff", f"lw {r()}, 0(zero)", f"csrw {rng.choice(['mcycle', 'minstret', 'mcycleh', 'minstreth', 'cycle', 'mstatus'])}, {r()}", "fence"])
        return f"add {r()}, {r()}, {r()}"
    n = 0
    while n < length:
        if rng.random() < 0.15:
            out.append(f"B{n}: {rng.choice(['beq', 'bne', 'blt', 'bge', 'bltu', 'bgeu'])} {r()}, {r()}, B{min(length, n + rng.randrange(1, 6))}")
        elif rng.random() < 0.03:
            out.append(f"B{n}: jal {r()}, B{min(length, n + rng.randrange(1, 6))}")
        else:
            out.append(f"B{n}: {one()}")
        n += 1
    out += [f"B{length}: ebreak"]
    if traps:                                                            # handler：跳过出错的那条（压缩指令占 2 字节），只用 s1 和 mscratch 之外的位置
        out += ["        .align 2", "handler: csrr  s1, mepc", "        lhu   s1, 0(s1)", "        andi  s1, s1, 3", "        addi  s1, s1, -3", "        seqz  s1, s1",
                "        slli  s1, s1, 1", "        addi  s1, s1, 2", "        csrw  mscratch, s1", "        csrr  s1, mepc", "        csrrw s1, mscratch, s1",
                "        sw    s1, 252(s0)", "        csrr  s1, mscratch", "        sw    s1, 248(s0)", "        lw    s1, 252(s0)", "        sw    t0, 244(s0)", "        lw    t0, 248(s0)",
                "        add   s1, s1, t0", "        lw    t0, 244(s0)", "        csrw  mepc, s1", "        mret"]
    out += ["        .data", "        .align 3", "data:"] + [f"        .word {rng.getrandbits(32)}" for _ in range(64)]
    return "\n".join(out) + "\n"


def check_sim(js: Node) -> str:
    import rvgen
    insns = programs = 0
    for f in sorted(HEX.glob("*/*/*.hex")):
        opt = {"map": f.parts[-3], "max": 400_000}                     # csr_map 把 4096 个编号都读写一遍，要三十万条
        if f.stem == "ma_data":                                         # 要求硬件完成不对齐访存：两边都会 trap，比较的是“一样地不通过”
            opt["max"] = 3000
        if QUICK and programs % 3:
            programs += 1
            continue
        got = same_run(js, hex_bytes(f), f"官方测试 {f.parts[-3]}/{f.parts[-2]}/{f.stem}", **opt)
        if f.stem != "ma_data" and got["regs"][3] != 1:
            raise Mismatch(f"{f.stem} 没有通过：gp = {got['regs'][3]}")
        insns += len(got["lines"])
        programs += 1
    official = programs
    mix = [("small", "rv32i", False), ("small", "rv32im_zicsr", False), ("small", "rv32im_zicsr_zicntr", False), ("small", "rv32imac_zicsr_zicntr_zifencei", True), ("small", "rv32imacu_zicsr", True)]
    for seed in range(300 if QUICK else 4000):
        map, isa, compress = mix[seed % len(mix)]
        text = random_program(seed, 60 + seed % 90, isa)
        got = same_run(js, rvasm.assemble(text, compress=compress).data, f"随机程序 {seed}（{isa}）", map=map, isa=isa, max=5000)
        insns += len(got["lines"])
        programs += 1
    for seed in range(20 if QUICK else 240):                             # tools/rvgen.py 的随机程序：中断、异常、U 态、原子指令、压缩指令、自修改代码
        knobs = [{}, {"isa": "rv32im_zicsr"}, {"map": "platform"}, {"map": "platform", "irq": 150}, {"map": "platform", "irq": 220, "plic": True}, {"map": "platform", "timing": 0.5}][seed % 6]
        text = rvgen.generate(1000 + seed, length=200, **knobs)
        got = same_run(js, rvasm.assemble(text, 0x8000_0000 if "map" in knobs else 0).data, f"rvgen 种子 {1000 + seed} {knobs}", map=knobs.get("map", "small"), isa=knobs.get("isa"), max=60_000)
        insns += len(got["lines"])
        programs += 1
    for seed in range(12 if QUICK else 120):                             # --wide：往回跳的 jal、2 KiB 以外的分支、加偏移之后绕过 2^32 的地址，平常的随机程序里一次也没有
        knobs = [{}, {"isa": "rv32imac_zicsr"}, {"map": "platform"}][seed % 3]
        text = rvgen.generate(5000 + seed, length=120, wide=True, **knobs)
        got = same_run(js, rvasm.assemble(text, 0x8000_0000 if "map" in knobs else 0).data, f"rvgen --wide 种子 {5000 + seed} {knobs}", map=knobs.get("map", "small"), isa=knobs.get("isa"), max=60_000)
        insns += len(got["lines"])
        programs += 1
    rng = random.Random(3)                                               # 纯随机的机器码：几乎马上出错，专门看出错时的行为
    for k in range(200 if QUICK else 2000):
        words = [rng.getrandbits(32) & ~0x7F | rng.choice([0x33, 0x13, 0x03, 0x23, 0x63, 0x6F, 0x67, 0x73, 0x2F, 0x0F, 0x37, 0x17]) if rng.random() < 0.8 else rng.getrandbits(32) for _ in range(40)]
        isa = rng.choice(["rv32i", "rv32imac", "rv32im_zicsr", "rv32imacu_zicsr_zifencei_zicntr"])
        map = rng.choice(["small", "platform"]) if "zicsr" in isa else "small"
        same_run(js, b"".join(w.to_bytes(4, "little") for w in words), f"随机机器码 {k}（{map} {isa}）", map=map, isa=isa, max=60)
        programs += 1
    echo = rvasm.assemble(ECHO).data
    same_run(js, echo, "串口回显", input="hello, RV32\n.", isa="rv32im_zicsr")
    if bytes.fromhex(py_run(echo, input="hi.", isa="rv32im_zicsr")["uart"]) != b"HI.":
        raise Mismatch("串口回显的标准答案不对")
    return f"{official} 个官方测试，共 {programs} 个程序、{insns} 条指令"


ECHO = """# 把收到的小写字母变成大写发回去，收到句点就停
        li   s0, 0x10000000
next:   lbu  t0, 5(s0)
        andi t0, t0, 1
        beqz t0, next
        lbu  t1, 0(s0)
        li   t2, 'a'
        blt  t1, t2, send
        li   t2, 'z'
        bgt  t1, t2, send
        addi t1, t1, -32
send:   sb   t1, 0(s0)
        li   t2, '.'
        bne  t1, t2, next
        ebreak
"""


# ───────────────────────── 退一步 ─────────────────────────
# ───────────────────────── 官方测试的源代码 ─────────────────────────
# GNU 汇编器才有的写法 → 课程汇编器里等价的写法
GNU_ONLY = [(r"\.bss$", ".data"), (r"\.skip\b", ".zero"), (r"lla\b", "la"), (r"sbreak$", "ebreak"), (r"scall$", "ecall"), (r"sret$", ".insn 0x10200073"), (r"sfence\.vma$", ".insn 0x12000073"),
            (r"(add|and|or|xor|sll|srl|sra|slt)\s+(\w+), *(\w+), *(-?\d\w*)$", r"\1i \2, \3, \4"), (r"csrwi scounteren\b", "csrwi 0x106"),
            (r"(l[bhw]u?)\s+(\w+), *([a-z]\w*(?:\+\d+)?)$", r"la \2, \3\n\1 \2, 0(\2)"), (r"(s[bhw])\s+(\w+), *(\w+(?:\+\d+)?), *(\w+)$", r"la \4, \3\n\1 \2, 0(\4)"),
            (r"jr\s+(\w+), *(-?\d+)$", r"jalr zero, \2(\1)"), (r"(li\s+\w+, *)0xffffffff([0-9a-f]{8})$", r"\g<1>0x\2")]


def plain(s: str) -> str:
    m = re.match(r"((?:\w+:\s*)*)(.*)", s)
    label, body = m.groups()
    for old, new in GNU_ONLY:
        body = re.sub("^" + old, new, body)
    if fill := re.match(r"\.fill (\w+), 1, (\w+)$", body):
        body = ".byte " + ", ".join([fill.group(2)] * int(fill.group(1), 0))
    return label + body


def official_sources() -> list[tuple[str, str]]:
    """riscv-tests 的 .S 用了 C 预处理和宏：用 gcc -E 展开，一行一条语句，再把没有参数的宏（init）代进去，就是课程汇编器认得的写法。"""
    tests = ROOT / "cpu" / "tests"
    prefix = riscv_prefix()

    def one(job: tuple[str, str, Path]) -> tuple[str, str]:
        kind, suite, f = job
        r = subprocess.run([prefix + "gcc", "-E", "-P", "-D__ASSEMBLY__=1", "-march=rv32ima_zicsr_zifencei", "-mabi=ilp32", f"-I{tests / 'env' / kind}", f"-I{tests / 'riscv-test-env'}",
                            f"-I{tests / 'riscv-tests/isa/macros/scalar'}", str(f)], capture_output=True, text=True, env=tool_env())
        if r.returncode:
            raise Mismatch(f"gcc -E {f.name}：{r.stderr[:300]}")
        lines = [plain(s.strip()) for line in r.stdout.split("\n") for s in ([line] if '"' in line else line.split("#")[0].split(";"))]
        macros, out, name, times = {}, [], "", 0
        for s in lines:
            if s.startswith(".rept "):                                   # .rept n … .endr：重复 n 遍
                times, before = int(s.split()[1]), len(out)
            elif s == ".endr":
                out += out[before:] * (times - 1)
            elif s.startswith(".macro") and len(s.split()) == 2:
                name = s.split()[1]
                macros[name] = []
            elif s == ".endm":
                name = ""
            elif name:
                macros[name].append(s)
            else:
                out += macros.get(s, [s])
        weak = [s.split()[1] for s in out if s.startswith(".weak")]           # 没有定义的弱符号等于 0
        out = [f".equ {w}, 0" for w in weak if f"{w}:" not in out] + [s for s in out if s and not s.startswith(".weak")]
        return f"{kind}/{suite}/{f.stem}", "\n".join(out) + "\n"
    jobs = [(kind, suite, f) for kind, suites in (("small", ["rv32ui"]), ("platform", ["rv32ui", "rv32um", "rv32ua", "rv32uc", "rv32mi"])) for suite in suites
            for f in sorted((tests / "riscv-tests/isa" / suite).glob("*.S")) if not (kind == "small" and f.stem in ("fence_i", "ma_data"))]
    with ThreadPoolExecutor(4) as pool:
        return list(pool.map(one, jobs))


def check_official(js: Node) -> str:
    if not riscv_prefix():
        return "没有 RISC-V 编译器，跳过（python3 tools/setup_riscv.py 安装）"
    passed, refused = 0, {}
    for name, text in official_sources():
        small = name.startswith("small")
        got = same_asm(js, text, 0 if small else 0x8000_0000, what=f"官方测试 {name}")
        if not got["ok"]:
            refused.setdefault(re.sub(r"'[^']*'|0x\w+|-?\d+", "…", got["errors"][0][1]), []).append(name)
            continue
        opt = {"map": "small" if small else "platform", "max": 60_000}
        run, ref = same_run(js, bytes.fromhex(got["data"]), f"官方测试 {name}", **opt), py_run(hex_bytes(HEX / f"{name}.hex"), **opt)
        end = [(r["exit"], r["regs"][3], bool(r["error"])) for r in (run, ref)]
        if end[0] != end[1]:
            raise Mismatch(f"官方测试 {name}：从源代码汇编的程序结局是 {end[0]}，gcc 编译的是 {end[1]}（关机代码、gp、有没有出错）")
        passed += end[0][0] == 0 if not small else end[0][1] == 1
    if passed < 110:
        raise Mismatch(f"只有 {passed} 个官方测试的源代码能用课程的汇编器汇编：{ {k: len(v) for k, v in refused.items()} }")
    return f"{passed} 个官方测试从源代码汇编、运行并通过（ma_data 要求硬件支持不对齐的访存，和 gcc 编译的一样不通过），字节与 rvasm.py 相同" + (f"；{sum(map(len, refused.values()))} 个用到了课程汇编器没有的写法，两边报同样的错" if refused else "")


def check_back(js: Node) -> str:
    rng, total = random.Random(8), 0
    jobs = [(rvasm.assemble(ECHO).data, "small", "rv32im_zicsr", [[5, "ab"], [90, "cd"], [91, "x"], [300, "."]])]
    jobs += [(hex_bytes(HEX / f"platform/{n}.hex"), "platform", None, []) for n in ("course/irq_clint", "course/irq_plic", "rv32ua/lrsc", "rv32mi/csr", "rv32ui/sw")]
    jobs += [(rvasm.assemble(random_program(s, 100, "rv32im_zicsr")).data, "small", "rv32im_zicsr", []) for s in range(5 if QUICK else 40)]
    for data, map, isa, inputs in jobs:
        for every in (7, 60):
            got = js("travel", data=data.hex(), map=map, isa=isa, max=1500, jumps=[rng.random() for _ in range(12)], every=every, inputs=inputs)
            if got["bad"]:
                raise Mismatch(f"跳回执行完 {got['bad'][0]} 条指令的时候，状态和第一次走到那里时不同（{map} {isa}，每 {every} 条一份存档）")
            total += 36
    return f"{len(jobs)} 个程序，来回跳 {total} 次"


# ───────────────────────── 五级流水 ─────────────────────────
PROBE = """// test_playground.py 生成：每个周期记下五级里各是哪条指令；寄存器堆先清零（真实的寄存器堆没有复位值，页面上从 0 开始）
module probe;
    integer f, beat = 0;
    string  name;
    initial begin
        if ($value$plusargs("log=%s", name)) f = $fopen(name, "w");
        for (int i = 0; i < 32; i++) `DUT.u_regs.regs[i] = 32'd0;
    end
    always @(posedge tb_cpu.clk) if (!tb_cpu.rst) begin
        beat = beat + 1;
        $fdisplay(f, "%0d %08x %b %08x %b %08x %b %08x %b %08x %b %b %b %b %b%b%b%b", beat, `DUT.pc, !`DUT.stopped, `DUT.if_id.pc, `DUT.if_id.valid,
                  `DUT.id_ex.pc, `DUT.id_ex.valid, `DUT.ex_mem.ret.pc, `DUT.ex_mem.valid, `DUT.mem_wb.ret.pc, `DUT.mem_wb.valid, `DUT.stall, `DUT.kill, `DUT.redirect,
                  `DUT.id_ex.ctrl.uses_rs1 && `DUT.fwd1_mem, `DUT.id_ex.ctrl.uses_rs1 && !`DUT.fwd1_mem && `DUT.fwd1_wb,
                  `DUT.id_ex.ctrl.uses_rs2 && `DUT.fwd2_mem, `DUT.id_ex.ctrl.uses_rs2 && !`DUT.fwd2_mem && `DUT.fwd2_wb);
    end
endmodule
"""


class Rtl:
    """流水线的 RTL 和它的测试台；compile() 按开关编译，run() 跑一个程序。"""

    def __init__(self):
        cpu = ROOT / "cpu"
        self.core = cpu / "pipe" / "core_pipe.sv"
        self.files = [cpu / "common" / f"{n}.sv" for n in ("alu_pkg", "rv_pkg", "alu", "regfile", "decoder", "lsu")] + [self.core, cpu / "tb" / "machine.sv", cpu / "tb" / "tb_cpu.sv"]
        for f in self.files:
            if not f.exists():
                raise Mismatch(f"找不到流水线的 RTL：{f.relative_to(ROOT)}")

    def compile(self, f: int, s: int, k: int, b: int) -> Path:
        vvp = OUT / f"tb_f{f}s{s}k{k}b{b}.vvp"
        params = f",.FORWARD({f}),.STALL({s}),.FLUSH({k})" + (f",.BYPASS({b})" if b != f else "")          # 不给 BYPASS 时它应当自己跟着 FORWARD 走
        r = subprocess.run([which("iverilog"), "-g2012", f"-DCORE={self.core.stem}", f"-DCORE_PARAMS={params}", "-DDUT=tb_cpu.sys.dut", "-s", "tb_cpu", "-s", "probe", "-o", str(vvp),
                            *map(str, self.files), str(OUT / "probe.sv")], capture_output=True, text=True, env=tool_env())
        said = "\n".join(t for t in (r.stdout + r.stderr).split("\n") if t.strip() and "sorry: constant selects in always_" not in t)
        if r.returncode or "error" in said:
            raise Mismatch(f"编译 {self.core.name} 失败：{said[:800]}")
        return vvp

    def run(self, vvp: Path, data: bytes, max: int, tag: str) -> dict:
        stem = OUT / f"run_{tag}"
        hexf, log, trace, regs = (stem.with_suffix(x) for x in (".hex", ".log", ".trace", ".regs"))
        hexf.write_text("".join(f"{int.from_bytes(data[i:i + 4], 'little'):08x}\n" for i in range(0, len(data), 4)))
        r = subprocess.run([which("vvp"), "-n", str(vvp), f"+hex={hexf}", f"+log={log}", f"+trace={trace}", f"+regs={regs}", f"+max={max}"], capture_output=True, env=tool_env())
        said = r.stdout.decode("utf-8", "replace")
        end = "halt" if "停机：ebreak" in said else "illegal" if "非法指令" in said else "limit" if "超时" in said else "exit" if "关机口" in said else "?"
        out = {"end": end, "said": said, "raw": r.stdout, "log": [re.sub(r"[0-9a-fx]{8} 0", "-------- 0", t) for t in log.read_text().splitlines()], "lines": trace.read_text().splitlines(),
               "regs": [int(x, 16) if re.fullmatch("[0-9a-f]+", x) else x for x in regs.read_text().split()]}
        for f in (hexf, log, trace, regs):
            f.unlink()
        return out


LOOKALIKE = {"jalr": 0x1067, "取数": 0x3003, "存数": 0x3023, "分支": 0x2063, "加法": 0x0200_0033, "左移": 0x4000_1013, "fence": 0x200F, "csrrw": 0x1073, "ecall": 0x73}
# 样子像某一类、funct3 或 funct7 却不合法的机器码（rd = t1，rs1 = rs2 = t0）：前面紧挨着给 t0 取数。它不该停顿、不该跳走，也不该写
ILLEGAL = """        lw   t0, 64(zero)
        .word {code:#x}
        add  a0, t1, t0
        addi a1, a1, 1
        ebreak
        .org 64
        .word 80, 7, 8, 9, 0x00100073, 0x00100073
"""
DEVICES = """        li   t0, 0x02000000      # CLINT 的几个寄存器：写进去、读出来；mtime 在流水线里数的是周期
        li   t1, 0x0200BFF8
        lw   a0, 0(t1)
        lw   a1, 0(t1)
        li   t2, 5
        sw   t2, 0(t0)           # msip 只有最低位
        lw   a2, 0(t0)
        li   t3, 0x02004000
        lw   a3, 4(t3)
        sw   t2, 0(t3)
        sw   t1, 4(t3)
        lw   a4, 0(t3)
        lw   a5, 4(t3)
        li   t4, -3
        sw   t4, 0(t1)           # mtime 低 32 位写成 0xfffffffd：几个周期之后往高位进一
        lw   s2, 0(t1)
        lw   s3, 4(t1)
        nop
        lw   s4, 4(t1)
        sw   t2, 4(t1)
        lw   s5, 4(t1)
        lw   s6, 0(t1)
        sb   t2, 0(t3)           # 不是整字的写，设备不理
        lw   s7, 0(t3)
        lui  s8, 0x10000
        lbu  s9, 5(s8)
        ebreak
"""


def pipe_programs() -> list[tuple[str, bytes]]:
    import rvgen
    rng = random.Random(21)
    jobs = [("设备", rvasm.assemble(DEVICES).data)]
    jobs += [(f"非法 {k}", rvasm.assemble(ILLEGAL.format(code=w if k == "ecall" else w | 5 << 20 | 5 << 15 | 6 << 7)).data) for k, w in LOOKALIKE.items()]
    jobs += [(f.stem, rvasm.assemble(f.read_text(encoding="utf-8")).data) for f in sorted((ROOT / "cpu" / "prog").glob("*.s"))]
    jobs += [(name, rvasm.assemble(text).data) for name, text in playground_sources() if not re.search(r"\b(csr\w*|mul\w*|div\w*|rem\w*|ecall|mret)\b", text)]
    jobs += [(f"官方 {f.stem}", hex_bytes(f)) for f in sorted((HEX / "small" / "rv32ui").glob("*.hex"))]
    n = 6 if QUICK else 40
    jobs += [(f"随机程序 {s}", rvasm.assemble(rvgen.generate(s, length=120, near=0.7, dist=3, x0=0.1)).data) for s in range(n)]
    jobs += [(f"远跳 {s}", rvasm.assemble(rvgen.generate(700 + s, length=60, wide=True, near=0.7, dist=3)).data) for s in range(3 if QUICK else 12)]
    for s in range(n):                                                   # 纯随机的 RV32I 机器码：地址不对齐、跳到数据里、写坏自己的指令……比较的是“错得一样”
        words = []
        for _ in range(60):
            kind, match = rng.choice([v for name, v in rvsim.INSNS.items() if rvasm.OPCODES.get(name) and rvasm.OPCODES[name][0] in "R I SH L S B U J".split() and "mul div rem".find(name[:3]) < 0])
            words.append(match | rng.getrandbits(32) & ~rvsim.KINDS[kind][0] & 0xFFFF_FFFF)
        jobs.append((f"随机机器码 {s}", b"".join(w.to_bytes(4, "little") for w in words)))
    return jobs


def check_pipe(js: Node) -> str:
    rtl, jobs = Rtl(), pipe_programs()
    (OUT / "probe.sv").write_text(PROBE, encoding="utf-8")
    combos = [(f, s, k, f) for f in (0, 1) for s in (0, 1) for k in (0, 1)] + [(0, 1, 1, 1), (1, 1, 1, 0), (0, 0, 0, 1), (1, 0, 0, 0)]
    if QUICK:
        jobs = [j for k, j in enumerate(jobs) if k % 3 == 0 or j[0][:2] in ("设备", "非法")]
    refs = [py_run(data, max=20_000) for _, data in jobs]
    cycles = insns = spoiled = 0
    with ThreadPoolExecutor(4) as pool:
        for c, vvp in zip(combos, pool.map(lambda c: rtl.compile(*c), combos)):
            opt = dict(zip(("forward", "stall", "flush", "bypass"), map(bool, c)))
            if c[3] == c[0]:
                del opt["bypass"]
            limit = 5000 if all(c) else 900
            runs = pool.map(lambda j: rtl.run(vvp, j[1][1], limit, f"{''.join(map(str, c))}_{j[0]}"), enumerate(jobs))
            for (name, data), ref, want in zip(jobs, refs, runs):
                got = js("pipe", data=data.hex(), opt=opt, max=limit)
                what = f"{name}（FORWARD={c[0]} STALL={c[1]} FLUSH={c[2]} BYPASS={c[3]}）"
                if want["end"] != got["end"]:
                    raise Mismatch(f"{what}：RTL 的结局是 {want['end']}，页面是 {got['end']}\n  {want['said'][-200:]}")
                log = got["log"][:len(want["log"])]                       # $finish 那个周期，RTL 的最后一行可能来不及写
                if want["log"] != log or len(got["log"]) - len(want["log"]) not in (0, 1):
                    k = next((k for k in range(min(len(log), len(want["log"]))) if log[k] != want["log"][k]), len(log))
                    raise Mismatch(f"{what}：第 {k + 1} 个周期不同\n  RTL  {want['log'][k:k + 1]}\n  页面 {got['log'][k:k + 1]}")
                if want["lines"] != got["lines"]:
                    k = next((k for k in range(min(len(want["lines"]), len(got["lines"]))) if want["lines"][k] != got["lines"][k]), min(len(want["lines"]), len(got["lines"])))
                    raise Mismatch(f"{what}：第 {k + 1} 条走完的指令不同\n  RTL  {want['lines'][k:k + 1]}\n  页面 {got['lines'][k:k + 1]}")
                if want["end"] == "halt" and want["regs"] != got["regs"]:
                    raise Mismatch(f"{what}：停机时的寄存器不同\n  RTL  {want['regs']}\n  页面 {got['regs']}")
                if not want["raw"].startswith(bytes.fromhex(got["uart"])):       # 比原始字节：算错的程序打印的不一定是文字
                    raise Mismatch(f"{what}：串口输出不同")
                if want["end"] == "halt" and not ref["error"] and ref["count"] < 20_000 and name != "设备":          # 哪些寄存器算错了：RTL 的结果和 rvsim.py 的差别
                    wrong = [[k, want["regs"][k], ref["regs"][k]] for k in range(1, 32) if want["regs"][k] != ref["regs"][k]]
                    if wrong != got["wrong"]:
                        raise Mismatch(f"{what}：算错的寄存器，页面说是 {got['wrong']}，RTL 是 {wrong}")
                    spoiled += bool(wrong)
                    if wrong and not got["first"]:
                        raise Mismatch(f"{what}：有寄存器算错了，页面没有指出从哪一条开始错")
                if all(c) and want["end"] == "halt":                      # 三个开关全开：和指令集模拟器也要一致，周期数要满足账本
                    if not ref["error"] and (got["first"] or ref["lines"] != got["lines"] and name != "设备"):
                        raise Mismatch(f"{what}：和 rvsim.py 不同")
                    if got["cycles"] != got["insns"] + 4 + got["stalls"] + 2 * got["redirects"]:
                        raise Mismatch(f"{what}：周期 {got['cycles']} ≠ 指令 {got['insns']} + 4 + 停顿 {got['stalls']} + 2 × 改向 {got['redirects']}")
                cycles += got["cycles"]
                insns += len(got["lines"])
    version = subprocess.run([which("iverilog"), "-V"], capture_output=True, text=True, env=tool_env()).stdout.split("\n")[0]
    return f"{len(jobs)} 个程序 × {len(combos)} 种开关，{cycles} 个周期、{insns} 条指令，和 {rtl.core.relative_to(ROOT)} 的仿真逐周期相同；其中 {spoiled} 次关了开关算错，错的寄存器也相同（{version}）"


# ───────────────────────── 讲解 ─────────────────────────
def check_say(js: Node) -> str:
    """每一句讲解里都要出现这条指令真正产生的数：写进寄存器的值、访问的地址、跳到的地址。"""
    def forms(v: int) -> list[str]:
        s = rvsim.s32(v)
        return [str(s).replace("-", "−"), f"{v:#x}", str(v), f"0x{v:04x}", f"0x{v:08x}"]
    total, seen = 0, set()
    jobs = [(name, rvasm.assemble(text).data, "small", "rv32im_zicsr") for name, text in playground_sources() if not name.startswith("ex/") and name != "echo"]
    jobs += [(f"随机程序 {s}", rvasm.assemble(random_program(s, 80, "rv32imac_zicsr"), compress=s % 2 == 1).data, "small", "rv32imac_zicsr") for s in range(6 if QUICK else 60)]
    jobs += [(f, hex_bytes(HEX / f"platform/{f}.hex"), "platform", None) for f in ("course/irq_clint", "course/atomics", "rv32mi/csr", "rv32um/div", "rv32um/rem", "rv32um/mulh")]
    for name, data, map, isa in jobs:
        run, said = py_run(data, map, isa, 3000), js("say", data=data.hex(), map=map, isa=isa, max=3000)["said"]
        if len(run["lines"]) != len(said):
            raise Mismatch(f"{name}：{len(run['lines'])} 条指令，{len(said)} 句讲解")
        for line, text in zip(run["lines"], said):
            f = line.split()
            pc, insn, rd, val, addr, mask = int(f[0], 16), int(f[1], 16), int(f[2][1:]), int(f[3], 16), int(f[4], 16), int(f[5], 16)
            i = rvsim.decode(insn)
            seen.add(i.name if i else "非法")
            must = [forms(val)] if rd else []
            if mask and addr != rvsim_uart:
                must.append(forms(addr))
            if len(f) > 7:                                               # 异常、中断：说出编号或名字
                must = [[f"异常 {int(f[7][1:], 16)}"]] if f[7][0] == "T" and len(f[7]) > 1 else [["中断"]]
            for options in must:
                if not any(o in text for o in options):
                    raise Mismatch(f"{name}：{pc:08x} {rvsim.disasm(insn, pc)} 的讲解“{text}”里没有 {options[:2]}")
            if re.search(r"undefined|NaN|null|\[object", text):
                raise Mismatch(f"{name}：{rvsim.disasm(insn, pc)} 的讲解里有没填上的地方：{text}")
            total += 1
    rng = random.Random(4)
    raws = [m | rng.getrandbits(32) & ~rvsim.KINDS[k][0] & 0xFFFF_FFFF for k, m in rvsim.INSNS.values() for _ in range(20)] + rng.sample(range(0x10000), 3000)
    for raw, got in zip(raws, js("fields", raws=raws)["fields"]):         # 字段首尾相接，拼回去就是原来的机器码
        size, at, text = 32 if raw & 3 == 3 else 16, None, ""
        for g in got["groups"]:
            if (at if at is not None else size) != g["hi"] + 1 or len(g["bits"]) != g["hi"] - g["lo"] + 1:
                raise Mismatch(f"{raw:08x} 的字段没有首尾相接：{got}")
            at, text = g["lo"], text + g["bits"]
        if at != 0 or int(text, 2) != raw:
            raise Mismatch(f"{raw:08x} 的字段拼不回原来的机器码：{got}")
    return f"{total} 句，{len(seen)} 种指令；{len(raws)} 个机器码的字段"


rvsim_uart = 0x1000_0000


# ───────────────────────── 示例程序与练习 ─────────────────────────
def py_check(task: dict, text: str) -> list[bool]:
    """练习的另一份判分：用 rvasm.py 和 rvsim.py 按同样的规矩做一遍（周期数除外）。"""
    img, verdicts = rvasm.assemble(text), []
    for c in task["cases"]:
        ram = bytearray(img.data).ljust(1 << 16, b"\0")
        for label, v in c["set"].items():
            at = img.symbols[label]
            raw = v.encode() + b"\0" if isinstance(v, str) else b"".join(((img.symbols[w] if isinstance(w, str) else w) & rvsim.MASK).to_bytes(4, "little") for w in v)
            ram[at:at + len(raw)] = raw
        got, want = py_run(bytes(ram), isa="rv32i", max=300_000), c["want"]
        sim = rvsim.Sim("small", "rv32i")
        sim.ram[:] = ram
        try:
            sim.run(300_000)
        except rvsim.SimError:
            verdicts.append(False)
            continue
        ok = sim.halted and not got["error"]
        ok &= all(sim.x[rvasm.REGISTERS[r]] == v & rvsim.MASK for r, v in want.get("regs", {}).items())
        ok &= all(bytes(sim.ram[img.symbols[n]:img.symbols[n] + 4 * len(w)]) == b"".join((x & rvsim.MASK).to_bytes(4, "little") for x in w) for n, w in want.get("words", {}).items())
        ok &= all(bytes(sim.ram[img.symbols[n]:]).split(b"\0")[0].decode() == s for n, s in want.get("strings", {}).items())
        ok &= "uart" not in want or bytes(sim.uart).decode("latin-1") == want["uart"]
        verdicts.append(bool(ok))
    return verdicts


def check_programs(js: Node) -> str:
    for name, _, _, _, want in playground.EXAMPLES:
        text = playground.source(name)
        same_asm(js, text, what=name)
        got = same_run(js, rvasm.assemble(text).data, f"示例 {name}", isa="rv32im_zicsr", input="hi, there.")
        if got["error"] or got["count"] >= 200_000:
            raise Mismatch(f"示例 {name} 没有停机：{got['error']}")
        for r, v in want.items():
            if got["regs"][rvasm.REGISTERS[r]] != v & rvsim.MASK:
                raise Mismatch(f"示例 {name}：{r} = {got['regs'][rvasm.REGISTERS[r]]}，应为 {v}")
        uart = bytes.fromhex(got["uart"]).decode("latin-1")
        if uart != {"puthex": "2026BEEF\n", "echo": "HI, THERE.", "trap": "OK"}.get(name, ""):
            raise Mismatch(f"示例 {name} 的串口输出是 {uart!r}")
    bubble = rvasm.assemble(playground.source("bubble"))
    sim = rvsim.Sim("small", "rv32i")
    sim.load_words(bubble.words)
    sim.run()
    nums = [rvsim.s32(int.from_bytes(sim.ram[a:a + 4], "little")) for a in range(bubble.symbols["nums"], bubble.symbols["nums"] + 32, 4)]
    if nums != sorted(nums) or sorted(nums) != sorted([52, -7, 19, 3, 88, -40, 0, 21]):
        raise Mismatch(f"冒泡排序的结果是 {nums}")
    for t in playground.TASKS:
        for kind, wanted in (("ex", False), ("sol", True)):
            text = playground.source(f"{kind}/{t['id']}")
            same_asm(js, text, what=f"练习 {t['id']} {kind}")
            got, other = js("check", task=t, text=text), py_check(t, text)
            if got["ok"] != wanted:
                raise Mismatch(f"练习 {t['id']} 的{'参考答案没有通过' if wanted else '骨架居然通过了'}：{json.dumps(got, ensure_ascii=False)[:500]}")
            mine = [c["ok"] or "个周期，要" in c["say"] for c in got["cases"]]            # 周期数只有页面这边算
            if mine != other:
                raise Mismatch(f"练习 {t['id']}（{kind}）两边的判分不同：页面 {mine}，rvsim {other}")
    for name, text in playground_sources():                              # 周期总数的另一种算法：只看模拟器的执行记录
        if name in ("echo", "trap"):
            continue
        cost, p = playground.pipeline_cost(text), js("pipe", data=rvasm.assemble(text).data.hex(), opt={}, max=100_000)
        mine = (p["insns"], p["stalls"], 2 * p["redirects"], p["cycles"])
        if mine != (cost["insns"], cost["stalls"], sum(cost["flush"].values()), cost["cycles"]):
            raise Mismatch(f"{name} 的周期数：页面的模型 {mine}，按执行记录算 {cost}")
    said = " ".join([t for _, _, looks, _, _ in playground.EXAMPLES for t in looks] + [t["text"] for t in playground.TASKS])
    if re.search(r"‹|›", playground.numbers(said)) or "0 个周期" in re.findall(r"\d+ 个周期", playground.numbers(said)):
        raise Mismatch("说明文字里有没算出来的数")
    line = playground.TASKS[0]                                           # 几种典型的“不对”，说明要说到点子上
    for text, needle in ((playground.source("sol/line").replace("x:", "xx:").replace("la    t1, x", "la    t1, xx"), "找不到标号 x"),
                         (playground.source("ex/line").replace("# 从这里往下写", "li a0, 5\n mul a0, a0, t0"), "只许用 RV32I"),
                         (playground.source("ex/line").replace("# 从这里往下写", "here: j here"), "死循环"),
                         (playground.source("ex/line").replace("# 从这里往下写", "lw a0, 1(t0)"), "未对齐"),
                         (playground.source("ex/line").replace("# 从这里往下写", "li a0, 22"), "应当是")):
        got = js("check", task=line, text=text)
        if got["ok"] or needle not in json.dumps(got, ensure_ascii=False):
            raise Mismatch(f"练习检查的说明里应当有“{needle}”：{json.dumps(got, ensure_ascii=False)[:400]}")
    return f"{len(playground.EXAMPLES)} 个示例、{len(playground.TASKS)} 道练习"


# ───────────────────────── 界面 ─────────────────────────
def check_ui(js: Node | None, plant: tuple[str, str] | None = None) -> str:
    """plant 给出时，先在页面的副本里改错一处。"""
    pages = [ROOT / "book" / "playground.html", *(ROOT / "book").glob("*-rv32ref.html")]
    if len(pages) != 2 or not pages[0].exists():
        raise Mismatch("页面还没有做好：先运行 python3 tools/book/build.py playground rv32ref")
    texts = [p.read_text(encoding="utf-8") for p in pages]
    for text, scripts in zip(texts, ("playground*.js", "rv32ref.js")):
        for f in sorted((ROOT / "src" / "widgets").glob(scripts)):
            if f.read_text(encoding="utf-8").strip() not in text:
                raise Mismatch(f"页面比 {f.name} 旧：先重新构建")
    page = pages[0]
    if plant:
        if sum(t.count(plant[0]) for t in texts) != 1:
            raise SystemExit(f"要改的地方在页面里出现了 {sum(t.count(plant[0]) for t in texts)} 次：{plant[0]}")
        for p, text in zip(pages, texts):
            (OUT / p.name).write_text(text.replace(*plant), encoding="utf-8")
        page = OUT / "playground.html"
    r = subprocess.run(["node", str(ROOT / "tools" / "test_playground_ui.js"), str(page)], capture_output=True, text=True, encoding="utf-8", env=tool_env())
    bad = [t for t in r.stdout.splitlines() if t.startswith("FAIL")]
    if r.returncode or bad:
        raise Mismatch("\n          ".join(bad) or r.stdout[-600:] + r.stderr[-600:])
    return r.stdout.strip().splitlines()[-1].removeprefix("PASS  ")


def playground_sources() -> list[tuple[str, str]]:
    return playground.sources() if hasattr(playground, "sources") else []


# ───────────────────────── 总控 ─────────────────────────
PARTS = {"asm": check_asm, "disasm": check_disasm, "sim": check_sim, "official": check_official, "back": check_back, "pipe": check_pipe, "say": check_say, "programs": check_programs, "ui": check_ui}


# ───────────────────────── 植入错误 ─────────────────────────
ASMJS, SIMJS, PIPEJS, SAYJS, TASKJS = (f"playground_{n}.js" for n in ("asm", "sim", "pipe", "say", "tasks"))
PLANTS = [                                                               # 哪一项检查应当抓住它、说明、文件、原文、改成
    ("asm", "B 型立即数的第 11 位放错", ASMJS, "bits(imm, 11, 11) << 7 | op);", "bits(imm, 10, 10) << 7 | op);"),
    ("asm", "%hi 忘了为负的 %lo 加一", ASMJS, "((v & 0xFFF) ^ 0x800) - 0x800;", "v & 0xFFF;"),
    ("asm", "12 位立即数的上限写成 2048", ASMJS, "case 'I': return [reg(ops[0]), reg(ops[1]), 0, check(ev(ops[2]), -2048, 2047)];", "case 'I': return [reg(ops[0]), reg(ops[1]), 0, check(ev(ops[2]), -2048, 2048)];"),
    ("asm", ".data 没有从 4 的倍数开始", ASMJS, "widest[section] = section === 'text' ? this.textAlign : 4;", "widest[section] = section === 'text' ? this.textAlign : 1;"),
    ("asm", "1b 找到了最远的那个标号", ASMJS, "back ? hits[hits.length - 1] : hits[0]", "back ? hits[0] : hits[0]"),
    ("disasm", "c.addi16sp 让给了 c.lui", ASMJS, "popcount(b.mask) - popcount(a.mask)", "popcount(a.mask) - popcount(b.mask)"),
    ("sim", "sra 当成逻辑右移", SIMJS, "sra: (a, b) => (a | 0) >> (b & 31)", "sra: (a, b) => a >>> (b & 31)"),
    ("sim", "lb 没有符号扩展", SIMJS, "[['lb', 1, 24]", "[['lb', 1, 0]"),
    ("sim", "mulhsu 当成 mulhu", SIMJS, "mulhsu: (a, b) => mulhu(a, b) - (a >>> 31 ? b : 0)", "mulhsu: (a, b) => mulhu(a, b)"),
    ("sim", "csrrs 的源是 x0 时也写", SIMJS, "if (kind === 'w' || i.rs1 !== 0) {", "if (true) {"),
    ("sim", "sc.w 之后预约没有作废", SIMJS, "const ok = s.reserved === addr; s.reserved = null;", "const ok = s.reserved === addr;"),
    ("sim", "读地址加偏移之后没有绕回 32 位", SIMJS, "const addr = s.x[i.rs1] + i.imm >>> 0, value = s.read(addr, size);", "const addr = s.x[i.rs1] + i.imm, value = s.read(addr, size);"),
    ("sim", "jalr 没有把目标的最低位清零", SIMJS, "s.jump(s.x[i.rs1] + i.imm & ~1, r)", "s.jump(s.x[i.rs1] + i.imm, r)"),
    ("back", "往回走时串口的输入没有重放", SIMJS, "this.fed = m.fed;", ""),
    ("back", "存档里漏了 lr.w 的预约", SIMJS, "this.instretOff, this.reserved, this.halted, this.written, this.vectorSet] };", "this.instretOff, null, this.halted, this.written, this.vectorSet] };"),
    ("pipe", "WB 的转发抢在 MEM 前面", PIPEJS, "if (this.forward && hit(m)) { val[k] = m.result; from = 'MEM'; } else if (this.forward && hit(w)) { val[k] = w.wb; from = 'WB'; }",
     "if (this.forward && hit(w)) { val[k] = w.wb; from = 'WB'; } else if (this.forward && hit(m)) { val[k] = m.result; from = 'MEM'; }"),
    ("pipe", "load-use 停顿不看 rs2", PIPEJS, "|| c.use2 && c.rs2 === x.c.rd));", "));"),
    ("pipe", "flush 只作废一条", PIPEJS, "this.d = kill || !f ? null : f;", "this.d = !f ? null : f;"),
    ("pipe", "x0 也转发", PIPEJS, "hit = q => q && q.c.we && q.c.rd !== 0 && q.c.rd === r;", "hit = q => q && q.c.we && q.c.rd === r;"),
    ("pipe", "BYPASS 总是跟着 FORWARD，单独拨它没有用", PIPEJS, "if (this.bypass === undefined) this.bypass = this.forward;", "this.bypass = this.forward;"),
    ("pipe", "不认识的指令还带着别的控制信号", PIPEJS, "return c.illegal ? Object.assign(c,", "return false ? Object.assign(c,"),
    ("pipe", "分支偏移的第 11 位接到了符号位", PIPEJS, "(i >>> 7 & 1) << 11 | (i >>> 25 & 63) << 5", "(i >>> 31) << 11 | (i >>> 25 & 63) << 5"),
    ("pipe", "mtime 差一个周期", PIPEJS, "this.timeOff + BigInt(this.t - 1)", "this.timeOff + BigInt(this.t)"),
    ("pipe", "少报一个算错的寄存器", PIPEJS, "for (let k = 1; k < 32; k++) if (sim.x[k] !== pipe.regs[k])", "for (let k = 1; k < 31; k++) if (sim.x[k] !== pipe.regs[k] && k !== 10)"),
    ("say", "讲解里写的是立即数，不是访问的地址", SAYJS, "= ${place(r.memAddr)}`, who", "= ${place(i.imm)}`, who"),
    ("say", "S 型立即数的字段切错了一位", SAYJS, "add(31, 25, 'imm[11:5]', 'gold', imm); rs2(); rs1(); f3(); add(11, 7, 'imm[4:0]', 'gold');", "add(31, 25, 'imm[11:5]', 'gold', imm); rs2(); rs1(); f3(); add(11, 8, 'imm[4:0]', 'gold');"),
    ("programs", "判分不看寄存器", TASKJS, "if (got !== v >>> 0) wrong.push(`${r} 是", "if (false) wrong.push(`${r} 是"),
    ("programs", "判分不看周期数", TASKJS, "if (cycles > w.cycles)", "if (false)"),
    ("ui", "换程序时丢掉刚才的改动", "", "pause(); settleEdit();\n    S.case = null;", "pause();\n    S.case = null;"),
    ("ui", "Shift + Tab 多删一个字符", "", "type(''); ta.setSelectionRange(p, p);", "type(''); document.execCommand('delete'); ta.setSelectionRange(p, p);"),
    ("ui", "地址 0 上的异常说错原因", "", "if (sim.count > n && r.trap >= 0 && !sim.vectorSet) {", "if (!error && r.trap >= 0 && !sim.vectorSet) {"),
    ("ui", "断点停晚一行", "", "S.breaks.has(l) && S.addrOf.get(l) === sim.pc", "S.breaks.has(l - 1) && S.addrOf.get(l) === sim.pc"),
    ("ui", "账本里一次 flush 只算 1 个周期", "", "flush = V.sw.flush ? 2 * p.redirects : 0", "flush = V.sw.flush ? p.redirects : 0"),
    ("ui", "查询框：换一个词，上次填进卡片的数没有恢复", "", "filled.cells.forEach((s, k) => { s.innerHTML = filled.was[k]; });", ""),
    ("ui", "查询框：按名字查到了，还混进说明里提到的", "", "hits = wide || !name.length ?", "hits = true ?"),
    ("ui", "查询框：目录里的链接指着藏起来的一节，点了没有反应", "", "if (to && page.classList.contains('ic-find')", "if (false && page.classList.contains('ic-find')"),
    ("ui", "出错的那组数据没有真的装进机器", "", "put instanceof Uint8Array ? put : a.bytes", "put instanceof Uint8Array ? a.bytes : a.bytes"),
]


def selftest(only: list[str]) -> int:
    """每次只改错一处（改的是内存里的副本），再做对应的那项检查。检查通过了，就说明它抓不住这个错误。"""
    missed = 0
    for part, what, file, old, now in PLANTS:
        if part not in (only or [p for p in PARTS if p != "ui"]):
            continue
        js, t0 = Node([] if part == "ui" else [{"file": file, "old": old, "now": now}]), time.time()
        try:
            PARTS[part](js, *([(old, now)] if part == "ui" else []))
            missed += 1
            print(f"漏掉  {part:<9}{what}", flush=True)
        except Mismatch as e:
            print(f"抓住  {part:<9}{what}（{time.time() - t0:.1f} s）\n          {str(e).splitlines()[0][:150]}", flush=True)
        js.close()
    print(f"SELFTEST {'FAIL：有错误没被发现' if missed else 'PASS'}")
    return 1 if missed else 0


def main() -> int:
    global QUICK
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("parts", nargs="*")
    ap.add_argument("--quick", action="store_true")
    ap.add_argument("--selftest", action="store_true")
    a = ap.parse_args()
    QUICK = a.quick
    OUT.mkdir(parents=True, exist_ok=True)
    bad = [p for p in a.parts if p not in PARTS]
    if bad:
        ap.error(f"没有这一项：{' '.join(bad)}；可以选 {' '.join(PARTS)}")
    if which("node") is None:
        print("跳过：没有找到 node（nodejs.org），页面里的 JavaScript 没有核对")
        return 3
    if a.selftest:
        QUICK = True
        return selftest(a.parts)
    js, failed = Node(), 0
    for name in a.parts or [p for p in PARTS if p != "ui"]:
        t0 = time.time()
        try:
            print(f"PASS  {name:<9}{PARTS[name](js)}（{time.time() - t0:.1f} s）", flush=True)
        except Mismatch as e:
            failed += 1
            print(f"FAIL  {name:<9}{e}", flush=True)
    js.close()
    return 1 if failed else 0


def run() -> int:
    try:
        return main()
    finally:
        shutil.rmtree(OUT, ignore_errors=True)


if __name__ == "__main__":
    sys.exit(run())

#!/usr/bin/env python3
"""rvasm.py 的测试：python3 -B tools/tests/test_rvasm.py

独立的参照是 GNU binutils（as / ld / objcopy / nm）：rvasm 产生的每一个映像都和 GNU 的逐字节比较。
  1. asm/corpus.s、corpus_ext.s（每条指令、伪指令、指示符）：不压缩、自动压缩，两个起始地址
  2. asm/far_jal.s（jal 范围的边界）
  3. 随机程序（固定种子），不压缩和自动压缩各一遍；再对每一行试 encode_one()
  4. 压缩分支、跳转在距离边界上来回变长的程序
  5. 该报错的写法：每一类错误都被拒绝，说明里有行号
  6. 命令行：hex / bytes / symbols / listing 的输出、出错格式、退出码
  7. 自检：故意改错编码函数，上面的比较能发现
没有 GNU binutils 时只做 5、6 两项里不需要它的部分。
输出 'PASS  rvasm：N 项检查'，或者列出失败的，退出码为 1。临时文件放在 build/rvasm_test/。
"""
from __future__ import annotations

import json
import os
import random
import re
import subprocess
import sys

TESTS = os.path.dirname(os.path.abspath(__file__))
TOOLS = os.path.dirname(TESTS)
ROOT = os.path.dirname(TOOLS)
ASM = os.path.join(TESTS, "asm")
OUT = os.path.join(ROOT, "build", "rvasm_test")
RVASM = os.path.join(TOOLS, "rvasm.py")
sys.path.insert(0, TOOLS)
import env  # noqa: E402
import rv_rvc  # noqa: E402
import rvasm  # noqa: E402
import rvsim  # noqa: E402

checks = 0
failures: list[str] = []
PREFIX = env.riscv_prefix()


def check(ok: bool, what: str) -> bool:
    global checks
    checks += 1
    if not ok:
        failures.append(what)
    return ok


def read(path: str) -> str:
    with open(path, encoding="utf-8") as f:
        return f.read()


def write(path: str, text: str) -> None:
    with open(path, "w", encoding="utf-8") as f:
        f.write(text)


# ------------------------------------------------------------------ GNU 参照
# .data（和 .rodata）紧跟在 .text 后面、4 字节对齐：和 rvasm 产生的平坦映像一样
LINKER_SCRIPT = """SECTIONS
{{
  . = 0x{base:x};
  .text : {{ *(.text*) }}
  . = ALIGN(4);
  .data : {{ *(.data*) *(.rodata*) }}
}}
"""


def run(cmd: list[str]) -> str:
    r = subprocess.run(cmd, capture_output=True, text=True, env=env.tool_env())
    if r.returncode:
        raise RuntimeError(f"{' '.join(cmd)} 失败：\n{r.stderr}")
    return r.stdout


def gnu_source(text: str) -> str:
    """RISC-V 的 GNU as 没有 // 注释：换成 #（字符串和字符常量里的不动）。"""
    lines = []
    for line in text.splitlines():
        quote, i = "", 0
        while i < len(line):
            c = line[i]
            if quote:
                if c == "\\":
                    i += 1
                elif c == quote:
                    quote = ""
            elif c in "\"'":
                quote = c
            elif c == "#":
                break
            elif line.startswith("//", i):
                line = line[:i] + "#" + line[i + 2:]
                break
            i += 1
        lines.append(line)
    return "\n".join(lines) + "\n"


def gnu_build(name: str, text: str, base: int = 0, compress: bool = False) -> tuple[bytes, dict]:
    """用 GNU binutils 汇编、链接；返回 (映像, {符号: 地址})。"""
    stem = os.path.join(OUT, name + ("_c" if compress else ""))
    write(stem + ".gnu.s", gnu_source(text))
    write(stem + ".ld", LINKER_SCRIPT.format(base=base))
    march = "rv32ima" + ("c" if compress else "") + "_zicsr_zifencei_zihintpause_zicntr"
    run([PREFIX + "as", f"-march={march}", "-mabi=ilp32", "-mno-relax", stem + ".gnu.s", "-o",
         stem + ".o"])
    run([PREFIX + "ld", "-m", "elf32lriscv", "--no-relax", "--no-warn-rwx-segments", "-T",
         stem + ".ld", stem + ".o",
         "-o", stem + ".elf"])
    run([PREFIX + "objcopy", "-O", "binary", stem + ".elf", stem + ".bin"])
    with open(stem + ".bin", "rb") as f:
        data = f.read()
    symbols = {}
    for line in run([PREFIX + "nm", stem + ".elf"]).splitlines():
        parts = line.split()
        if len(parts) == 3 and not parts[2].startswith("$"):     # $x / $d 是映射符号
            symbols[parts[2]] = int(parts[0], 16)
    return data + bytes(-len(data) % 4), symbols


def diff_images(mine: bytes, ref: bytes, listing=(), base: int = 0, limit: int = 4) -> list[str]:
    """两个映像逐半字的差别；完全相同时返回 []。"""
    rows = {addr - base: text for addr, _, text in listing}
    out = []
    if len(mine) != len(ref):
        out.append(f"长度：rvasm {len(mine)} 字节，GNU {len(ref)} 字节")
    for i in range(0, min(len(mine), len(ref)), 2):
        if mine[i:i + 2] != ref[i:i + 2]:
            a, b = mine[i:i + 4], ref[i:i + 4]
            near = max((k for k in rows if k <= i), default=0)
            out.append(f"+0x{i:x}：rvasm {a[::-1].hex()}  GNU {b[::-1].hex()}  {rows.get(near, '')}")
            if len(out) >= limit:
                break
    return out


def compare(name: str, text: str, base: int = 0, compress: bool = False):
    """两边都汇编，要求映像和符号的值都相同。"""
    img = rvasm.assemble(text, base, name, compress)
    ref, gsyms = gnu_build(name.replace(".", "_") + f"_{base:x}", text, base, compress)
    diff = diff_images(img.data, ref, img.listing, base)
    what = f"{name} @0x{base:x}{' 压缩' if compress else ''}"
    check(not diff, f"{what}：和 GNU as 不同：\n    " + "\n    ".join(diff))
    for sym, value in gsyms.items():
        mine = img.symbols.get(sym)
        check(mine is not None and mine & 0xFFFFFFFF == value,
              f"{what}：符号 {sym} = {mine}，GNU 是 0x{value:x}")
    extra = {s for s in img.symbols if not s.startswith(".L")} - set(gsyms)
    check(not extra, f"{what}：GNU 的符号表里没有 {sorted(extra)}")
    return img, ref, gsyms


# ------------------------------------------------------------------ 1. 语料的完整性
REQUIRED_PSEUDO = """nop li la mv not neg seqz snez sltz sgtz beqz bnez blez bgez bltz bgtz bgt
    ble zext.b bgtu bleu j jr ret call tail csrr csrw csrs csrc csrwi csrsi csrci unimp
    rdcycle rdtimeh rdinstret""".split()
REQUIRED_FORMS = [("jal", 1), ("jalr", 1), ("jalr", 3), ("fence", 0)]
REQUIRED_DIRECTIVES = """.text .data .word .half .byte .dword .ascii .asciz .string .zero .space
    .align .balign .equ .set .globl .global .section .option .type .size .org .insn""".split()
REQUIRED_LI = ["0x7ff", "0x800", "0xfffff800", "0x80000000", "0x12345678", "-1", "-2048", "2047"]


def corpus_coverage(text: str) -> None:
    """语料真的用到了每一样东西（这里另写一套简单的解析，不用 rvasm 的）。"""
    used, li_values = set(), set()
    for line in text.splitlines():
        line = re.sub(r"^\s*(?:[\w.$]+:\s*)*", "", line)
        m = re.match(r"([.\w]+)\s*([^#]*)", line)
        if m and not line.startswith(("#", "//")):
            name, rest = m.group(1).lower(), re.sub(r"//.*", "", m.group(2)).strip()
            used.add((name, len(rest.split(",")) if rest else 0))
            if name == "li":
                li_values.add(rest.split(",")[1].strip())
    names = {n for n, _ in used}
    plain = [n for n in rvasm.OPCODES if not n.endswith((".aq", ".rl", ".aqrl"))]
    for name in plain + list(rv_rvc.BY_NAME) + REQUIRED_PSEUDO + REQUIRED_DIRECTIVES:
        check(name in names, f"语料里没有用到 {name}")
    for form in REQUIRED_FORMS:
        check(form in used, f"语料里没有用到 {form} 这种写法")
    for value in REQUIRED_LI:
        check(value in li_values, f"语料里没有 li … {value}")


# ------------------------------------------------------------------ 3. 随机程序
R_OPS = "add sub sll slt sltu xor srl sra or and mul mulh mulhsu mulhu div divu rem remu".split()
I_OPS = "addi slti sltiu xori ori andi".split()
AMO_OPS = [n for n, row in rvasm.OPCODES.items() if row[0] == "AMO"]
LR_OPS = [n for n, row in rvasm.OPCODES.items() if row[0] == "LR"]
CSR_NAMES = """mstatus misa mie mtvec mscratch mepc mcause mtval mip mcycle minstret mcycleh
    cycle time minstreth mvendorid marchid mimpid mhartid mcounteren""".split()
REG_NAMES = [f"x{i}" for i in range(32)] + """zero ra sp gp tp t0 t1 t2 s0 fp s1 a0 a1 a2 a3 a4 a5
    a6 a7 s2 s3 s4 s5 s6 s7 s8 s9 s10 s11 t3 t4 t5 t6""".split()
SMALL_REGS = "s0 s1 a0 a1 a2 a3 a4 a5 sp".split()
LI_EDGES = [0, 1, -1, 2047, 2048, -2048, -2049, 0x7FF, 0x800, 0xFFF, 0x1000, 0x7FFFF800, 31, 32,
            -32, -33, 0x1F000, 0x20000,
            0x7FFFFFFF, 0x80000000, 0x80000800, 0xFFFFF000, 0xFFFFF7FF, 0xFFFFF800, 0xFFFFFFFF,
            0xFFFE0000, 0xFFFDF000]


class RandomProgram:
    """compressible：多用 x8 – x15、sp 和小立即数，让自动压缩有很多机会。"""

    def __init__(self, seed: int, n_text: int, n_data: int, compressible: bool = False):
        self.rng, self.n, self.m, self.small = random.Random(seed), n_text, n_data, compressible

    def num(self, v: int) -> str:
        r, sign, mag = self.rng.random(), "-" if v < 0 else "", abs(v)
        if r < 0.5 or mag < 2:
            return str(v)
        if r < 0.8:
            return f"{sign}0x{mag:x}"
        return f"{sign}0b{mag:b}" if r < 0.9 else f"{sign}0{mag:o}"

    def imm(self, lo: int, hi: int) -> str:
        rng = self.rng
        if self.small and rng.random() < 0.6:
            edge = rng.choice([-32, -33, 31, 32, 0, 4, 8, 16, 124, 128, 252, 256, 496, 512, -512,
                               -528, 1020, 1024, rng.randint(-32, 31), 4 * rng.randint(0, 64)])
            return self.num(max(lo, min(hi, edge)))
        return self.num(rng.choice([lo, hi, 0, rng.randint(lo, hi), rng.randint(lo, hi),
                                    rng.randint(max(lo, -16), min(hi, 16))]))

    def reg(self) -> str:
        return self.rng.choice(SMALL_REGS if self.small and self.rng.random() < 0.8 else REG_NAMES)

    def two(self) -> str:
        """rd, rs1：压缩模式下经常是同一个。"""
        rd = self.reg()
        return f"{rd}, {rd if self.small and self.rng.random() < 0.7 else self.reg()}"

    def near(self, i: int) -> str:            # 前后 200 行以内：在分支的范围里
        return f"r{self.rng.randint(max(0, i - 200), min(self.n - 1, i + 200))}"

    def any_label(self) -> str:
        text = self.rng.random() < 0.7
        return f"r{self.rng.randrange(self.n)}" if text else f"d{self.rng.randrange(self.m)}"

    def mem(self) -> str:
        return self.rng.choice([f"{self.imm(-2048, 2047)}({self.reg()})", f"({self.reg()})",
                                f"%lo({self.any_label()})({self.reg()})"])

    def csr(self) -> str:
        if self.rng.random() < 0.6:
            return self.rng.choice(CSR_NAMES)
        return self.num(self.rng.randrange(4096))

    def li_value(self) -> str:
        rng = self.rng
        v = rng.choice([rng.choice(LI_EDGES), rng.randint(-2**31, 2**32 - 1),
                        rng.randint(-3000, 3000),
                        rng.randint(0, 0xFFFFF) << 12,
                        (rng.randint(0, 0xFFFFF) << 12) + rng.randint(-2048, 2047)])
        v = max(-2**31, min(v, 2**32 - 1))
        # li a0, 0xffffffff 和 li a0, -1 是同一个数；自动压缩时 GNU as 只压缩后一种写法，rvasm 都压缩，所以这里只写后一种
        return self.num(v - 2**32 if self.small and v >= 2**31 else v)

    def text_line(self, i: int) -> str:
        rng, reg, imm = self.rng, self.reg, self.imm

        def one(names: str) -> str:
            return rng.choice(names.split())

        def some() -> str:                                      # fence 的一个集合
            return "".join(c for c in "iorw" if rng.random() < 0.5) or "rw"
        t = self.near(i)
        line = rng.choice([
            lambda: f"{rng.choice(R_OPS)} {self.two()}, {reg()}",
            lambda: f"{rng.choice(['add', 'sub', 'and', 'or', 'xor'])} {self.two()}, {reg()}",
            lambda: f"{rng.choice(I_OPS)} {self.two()}, {imm(-2048, 2047)}",
            lambda: f"addi {self.two()}, {imm(-2048, 2047)}",
            lambda: f"addi {reg()}, {reg()}, %lo({self.any_label()})",
            lambda: f"{one('slli srli srai')} {self.two()}, "
                    f"{rng.choice([0, 1, 31, rng.randint(0, 31)])}",
            lambda: f"{one('lb lh lw lbu lhu lw lw')} {reg()}, {self.mem()}",
            lambda: f"{rng.choice(['sb', 'sh', 'sw', 'sw'])} {reg()}, {self.mem()}",
            lambda: f"{one('beq bne blt bge bltu bgeu bgt ble bgtu bleu')} {reg()}, {reg()}, {t}",
            lambda: f"{one('beqz bnez blez bgez bltz bgtz beqz bnez')} {reg()}, {t}",
            lambda: f"{one('lui auipc')} {reg()}, "
                    + rng.choice([imm(0, 0xFFFFF), "1", "31", "32", "0xfffe0", "0xfffdf"]),
            lambda: f"lui {reg()}, %hi({self.any_label()})",
            lambda: rng.choice([f"jal {reg()}, {t}", f"jal {t}", f"j {t}", f"call {self.near(i)}",
                                f"tail {t}"]),
            lambda: rng.choice([f"jalr {reg()}, {self.mem()}", f"jalr {reg()}", f"jr {reg()}",
                                "ret"]),
            lambda: f"{rng.choice(['csrrw', 'csrrs', 'csrrc'])} {reg()}, {self.csr()}, {reg()}",
            lambda: f"{one('csrrwi csrrsi csrrci')} {reg()}, {self.csr()}, {rng.randint(0, 31)}",
            lambda: rng.choice([f"csrr {reg()}, {self.csr()}", f"csrw {self.csr()}, {reg()}",
                                f"csrs {self.csr()}, {reg()}", f"csrc {self.csr()}, {reg()}",
                                f"csrwi {self.csr()}, {rng.randint(0, 31)}",
                                f"csrsi {self.csr()}, {rng.randint(0, 31)}",
                                f"csrci {self.csr()}, {rng.randint(0, 31)}"]),
            lambda: rng.choice(["fence", "ecall", "ebreak", "mret", "wfi", "nop", "fence.i",
                                f"fence {some()}, {some()}"]),
            lambda: f"{rng.choice(AMO_OPS)} {reg()}, {reg()}, ({reg()})",
            lambda: f"{rng.choice(LR_OPS)} {reg()}, ({reg()})",
            lambda: f"li {reg()}, {self.li_value()}",
            lambda: f"la {rng.choice(REG_NAMES[1:32])}, {self.any_label()}",     # GNU as：la x0 不合法
            lambda: f"{one('mv not neg seqz snez sltz sgtz mv')} {reg()}, {reg()}",
        ])()
        if rng.random() < 0.05:                               # 助记符不分大小写
            head, _, rest = line.partition(" ")
            line = head.upper() + " " + rest
        return line

    def data_line(self) -> str:
        rng = self.rng
        kind = rng.randrange(7)
        if kind == 0:
            return ".word " + ", ".join(self.num(rng.randint(-2**31, 2**32 - 1))
                                        for _ in range(rng.randint(1, 4)))
        if kind == 1:
            return ".word " + ", ".join(self.any_label() for _ in range(rng.randint(1, 3)))
        if kind == 2:
            return ".half " + ", ".join(self.num(rng.randint(-32768, 65535))
                                        for _ in range(rng.randint(1, 4)))
        if kind == 3:
            return ".byte " + ", ".join(self.num(rng.randint(-128, 255))
                                        for _ in range(rng.randint(1, 5)))
        if kind == 4:
            chars = "".join(rng.choice('abcXYZ019 ,#:"\\') for _ in range(rng.randint(0, 9)))
            body = chars.replace("\\", "\\\\").replace('"', '\\"')
            return f'{rng.choice([".ascii", ".asciz", ".string"])} "{body}"'
        if kind == 5:
            return rng.choice([f".align {rng.randint(0, 3)}",
                               f".balign {rng.choice([1, 2, 4, 8])}"])
        return f".zero {rng.randint(0, 9)}"

    def build(self) -> tuple[str, list[str]]:
        text = [self.text_line(i) for i in range(self.n)]
        lines = [f"r{i}: {t}" for i, t in enumerate(text)]
        lines += [".data"] + [f"d{k}: {self.data_line()}" for k in range(self.m)]
        return "\n".join(lines) + "\n", text


def random_programs() -> None:
    program, lines = RandomProgram(seed=2026, n_text=3000, n_data=400).build()
    _, rref, rsyms = compare("random.s", program)
    for i, line in enumerate(lines[:-1]):                 # 每一条单字的语句都试一遍 encode_one
        pc = rsyms[f"r{i}"]
        if rsyms[f"r{i + 1}"] - pc == 4:
            want = int.from_bytes(rref[pc:pc + 4], "little")
            try:
                got = rvasm.encode_one(line, pc, rsyms)
            except rvasm.AsmError as e:
                got = f"报错 {e}"
            check(got == want, f"encode_one({line!r}, pc=0x{pc:x}) = {got}，GNU 是 0x{want:08x}")
    # 种子 5 不用：里面有一条 beqz，写成 2 字节时距离是 254（够得着），写成 4 字节时距离是 256（够不着），
    # 两种写法都说得通；GNU as 停在 4 字节，rvasm 从短的开始试，得到 2 字节
    for seed in (1, 2, 3, 4, 6, 7):
        program, _ = RandomProgram(seed, 1500, 60, compressible=True).build()
        img, _, _ = compare(f"random_rvc{seed}.s", program, compress=True)
        check(len(img.short) > 200, f"随机程序 {seed} 只有 {len(img.short)} 条压缩指令，太少了")
        compare(f"random_rvc{seed}.s", program)


def edge_programs() -> None:
    """压缩分支够得着 -256 – 254，压缩跳转够得着 -2048 – 2046：在边界两边各试几个距离，并让几处互相影响。"""
    for op, reach in (("beqz a0,", 256), ("c.bnez s0,", 256), ("j", 2048), ("jal", 2048)):
        for d in range(-6, 7, 2):
            fwd = f"start: {op} far\n.zero {reach - 2 + d}\nfar: nop\n"
            back = f"far: nop\n.zero {reach - 2 + d}\n{op} far\nnop\n"
            for name, text in (("fwd", fwd), ("back", back)):
                if op.startswith("c.") and not (-reach <= (-(reach + d) if name == "back"
                                                           else reach + d) <= reach - 2):
                    try:
                        rvasm.assemble(text, 0, "edge.s", True)
                        check(False, f"{op} 距离超出范围却没有报错（{name} {d}）")
                    except rvasm.AsmError as e:
                        check("跳转偏移" in e.msg, f"{op} 超出范围的说明不对：{e}")
                    continue
                compare(f"edge_{name}_{op.split()[0].replace('.', '')}_{d + 6}.s", text,
                        compress=True)
    # 一串互相跨越的跳转：一处变长，会把别处也顶出范围。GNU as 有时停在不是最短的解上，
    # 所以这里不要求和它相同，只要求：每条都跳到该去的地方，总长度不超过 GNU 的
    chain = [f"b{i}: beqz a0, b{i + 100}\n    j b{max(0, i - 330)}"
             for i in range(900)] + [f"b{i}: nop" for i in range(900, 1000)]
    aligned = [f"a{i}: beqz a0, a{min(399, i + 90)}\n    c.nop\n    .align {i % 4}"
               for i in range(400)]
    for name, lines in (("chain", chain), ("chain_align", aligned)):
        text = "\n".join(lines) + "\n"
        img = rvasm.assemble(text, 0, name, True)
        ref, _ = gnu_build(name, text, 0, True)
        check(len(img.data) <= len(ref), f"{name}：{len(img.data)} 字节，GNU 只用了 {len(ref)}")
        for addr, code, source in img.listing:
            m = re.search(r"(?:beqz a0,|j) ([ab]\d+)$", source)
            if m:
                insn = rvsim.decode(code)
                check(insn is not None and addr + insn.imm == img.symbols[m.group(1)],
                      f"{name}：{addr:x} 处的 {source} 跳错了地方")


# ------------------------------------------------------------------ 5. 该报错的写法
NEGATIVE = [   # (源代码, 出错的行, 说明里必须有的文字)
    ("nop\nfrob a0, a1\n", 2, "未知的指令"),
    ("addd a0, a1, a2\n", 1, "是不是 add"),
    ("add a0, a1, x32\n", 1, "x0 – x31"),
    ("addi A0, a0, 1\n", 1, "小写"),                        # GNU as 同样拒绝
    ("lw a0, 0(q9)\n", 1, "无效的寄存器"),
    ("addi a0, a0, 2048\n", 1, "超出范围"),
    ("addi a0, a0, -2049\n", 1, "超出范围"),
    ("sw a0, 2048(sp)\n", 1, "超出范围"),
    ("lw a0, -2049(sp)\n", 1, "超出范围"),
    ("slli a0, a0, 32\n", 1, "移位量"),
    ("srai a0, a0, -1\n", 1, "移位量"),
    ("lui a0, 0x100000\n", 1, "超出范围"),
    ("auipc a0, -1\n", 1, "超出范围"),
    ("csrrwi a0, mstatus, 32\n", 1, "超出范围"),
    ("csrr a0, 4096\n", 1, "CSR 编号"),
    ("csrr a0, mstatuss\n", 1, "是不是 mstatus"),
    ("li a0, 0x100000000\n", 1, "32 位"),                  # GNU as 悄悄生成 lui a0, 0
    ("li a0, -0x80000001\n", 1, "32 位"),
    (".byte 256\n", 1, "超出 1 字节"),
    (".byte -129\n", 1, "超出 1 字节"),                    # GNU as 悄悄存成 0x7f
    (".half 0x10000\n", 1, "超出 2 字节"),
    (".word 0x100000000\n", 1, "超出 4 字节"),
    ("nop\nj nowhere\n", 2, "未定义的符号"),
    ("loop: nop\nj lop\n", 2, "是不是 loop"),
    (".data\n.word missing + 4\n", 2, "未定义的符号"),
    ("beq a0, a1, 1f\n", 1, "局部标号"),
    ("1: nop\nj 1f\n", 2, "局部标号"),
    ("x: nop\nx: nop\n", 2, "重复定义"),
    (".equ x, 1\nx: nop\n", 2, "重复定义"),
    (".equ x, 1\n.set x, 2\n", 2, "重复定义"),              # GNU as 允许重新赋值
    ("beq a0, a1, far\n.zero 4092\nfar: nop\n", 1, "超出范围"),   # +4096；GNU as 改写成 bne + jal
    ("b: nop\n.zero 4096\nbeq a0, a1, b\n", 3, "超出范围"),        # -4100
    ("jal far\n.zero 1048572\nfar: nop\n", 1, "超出范围"),          # +1048576
    ("k: nop\n.zero 1048576\nj k\n", 3, "超出范围"),               # -1048580
    ("j t\n.byte 1\nt: .byte 2\n", 1, "4 字节对齐"),              # GNU as 接受
    ("beq a0, a1, 6\n", 1, "4 字节对齐"),
    ("c.nop\nbeq a0, a1, 7\n", 2, "2 字节对齐"),
    ("call 0x102\n", 1, "4 字节对齐"),
    (".byte 1\nnop\n", 2, "指令地址"),
    (".foo 1\n", 1, "未知的汇编指示符"),
    (".wrod 1\n", 1, "是不是 .word"),
    ("li a0, label\nlabel: nop\n", 1, "装入地址请用 la"),
    ("x: la zero, x\n", 1, "x0"),
    (".zero COUNT\n.equ COUNT, 4\n", 1, "常量"),
    ("nop\nnop\n.org 4\n", 3, "向回"),
    ("addi a0, a0, 1 +\n", 1, "不完整"),
    ("addi a0, a0, (1\n", 1, "缺少"),
    ("addi a0, a0, 1 2\n", 1, "无法解析"),
    ("lw a0, 4\n", 1, "offset(寄存器)"),
    ("mv a0\n", 1, "操作数个数"),
    ("add a0, a1\n", 1, "需要 3 个操作数"),
    ("ecall a0\n", 1, "需要 0 个操作数"),
    ("fence wr, r\n", 1, "fence"),
    ('.ascii "\\q"\n', 1, "转义"),
    (".ascii abc\n", 1, "双引号"),
    (".word 1 / 0\n", 1, "除数为 0"),
    (".balign 3\n", 1, "2 的幂"),
    (".align 1, 0\n", 1, "一个参数"),
    (".word 09\n", 1, "八进制"),
    ("addi a0, a0, %pcrel_lo(x)\n", 1, "%hi"),
    ("nop; nop\n", 1, "未知的指令"),                         # 一行只能写一条
    ("amoadd.w a0, a1, 4(a2)\n", 1, "不能带偏移"),
    ("lr.w a0, a1\n", 1, "offset(寄存器)"),
    ("amoadd.w.xx a0, a1, (a2)\n", 1, "未知的指令"),
    ("c.addi t0, 32\n", 1, "[-32, 31]"),
    ("c.lw a0, 3(a1)\n", 1, "4 的倍数"),
    ("c.lw a0, 128(a1)\n", 1, "[0, 124]"),
    ("c.lw t0, 0(a1)\n", 1, "x8 – x15"),
    ("c.addi4spn a0, sp, 0\n", 1, "不能是 0"),
    ("c.addi16sp sp, 8\n", 1, "16 的倍数"),
    ("c.lui a0, 0\n", 1, "不能是 0"),
    ("c.lui sp, 1\n", 1, "不能用这些寄存器"),
    ("c.lwsp zero, 0(sp)\n", 1, "不能用这些寄存器"),
    ("c.addi4spn a0, a1, 4\n", 1, "只能是 sp"),
    ("c.mv a0\n", 1, "需要 2 个操作数"),
    ("x: nop\n.zero 256\nc.beqz a0, x\n", 3, "跳转偏移"),
    (".insn\n", 1, ".insn"),
    (".insn r 0x0a, 0, 0, a0, a1, a2\n", 1, "最低两位"),
    (".insn r CUSTOM_0, 8, 0, a0, a1, a2\n", 1, "funct3"),
    (".insn r CUSTOM_0, 0, 0, a0, a1\n", 1, "需要 6 个字段"),
    (".insn 2, 0x33\n", 1, "占 4 字节"),
    (".option pop\n", 1, "push"),
]


def negative_tests() -> None:
    for source, line, needle in NEGATIVE:
        try:
            rvasm.assemble(source, 0, "neg.s")
        except rvasm.AsmError as e:
            check(e.line == line and needle in e.msg and str(e).startswith(f"neg.s:{line}: "),
                  f"错误用例 {source!r}：得到 '{e}'，应当是第 {line} 行、含有“{needle}”")
        else:
            check(False, f"错误用例 {source!r}：被接受了，第 {line} 行应当报错")
    try:                                                   # 一次报告多处错误
        rvasm.assemble("nop\nfoo\nadd a0, a1\nnop\naddi a0, a0, 5000\n", 0, "many.s")
        check(False, "多处错误的程序被接受了")
    except rvasm.AsmError as e:
        check([t.split(":")[1] for t in str(e).split("\n")] == ["2"], f"第一遍的错误应当先报告：{e}")
    try:
        rvasm.assemble("add a0, a1\nnop\naddi a0, a0, 5000\nj nowhere\n", 0, "many.s")
        check(False, "多处错误的程序被接受了")
    except rvasm.AsmError as e:
        check([t.split(":")[1] for t in str(e).split("\n")] == ["1", "3", "4"],
              f"应当报告第 1、3、4 行：{e}")
    for line in ["li a0, 0x12345678", ".word 1", "", "frob"]:
        try:
            rvasm.encode_one(line)
            check(False, f"encode_one({line!r}) 被接受了")
        except rvasm.AsmError:
            check(True, "")


# ------------------------------------------------------------------ 6. 命令行
def cli_tests() -> None:
    src = os.path.join(OUT, "cli.s")
    text = "start:  li a0, 0x12345678\n        j start\n        .data\nvalue:  .byte 1, 2, 3\n"
    write(src, text)
    ref = bytes.fromhex("37553412 13058567 6ff09fff 01020300".replace(" ", ""))
    gsyms = {"start": 0, "value": 12}
    if PREFIX:
        check((ref, gsyms) == gnu_build("cli", text), "命令行测试里写死的参照和 GNU as 的结果不同")
    hex_path, sym_path, bytes_path = (os.path.join(OUT, n)
                                      for n in ("cli.hex", "cli.sym.json", "cli.bytes"))
    r = subprocess.run([sys.executable, "-B", RVASM, src, "-o", hex_path, "--listing", "--symbols",
                        sym_path],
                       capture_output=True, text=True)
    check(r.returncode == 0 and not r.stderr, f"cli：退出码 {r.returncode}，stderr {r.stderr!r}")
    words = [f"{int.from_bytes(ref[i:i + 4], 'little'):08x}" for i in range(0, len(ref), 4)]
    check(read(hex_path).splitlines() == words, f"cli：hex 文件 {read(hex_path)!r} 应为 {words}")
    check(json.loads(read(sym_path)) == gsyms, f"cli：符号表 {read(sym_path)!r} 应为 {gsyms}")
    rows = r.stdout.splitlines()
    check(all(re.fullmatch(r"[0-9a-f]{8}  [0-9a-f]{8}  .*", row) for row in rows), f"cli：列表 {rows}")
    check(rows[:2] == ["00000000  12345537  start:  li a0, 0x12345678",
                       "00000004  67850513  addi a0, a0, 1656"], f"cli：li 的两行 {rows[:2]}")
    check(len(rows) == 4 and rows[3].startswith("0000000c  00030201  value:"), f"cli：数据行 {rows}")
    r = subprocess.run([sys.executable, "-B", RVASM, src, "-o", bytes_path, "--bytes"],
                       capture_output=True, text=True)
    check(r.returncode == 0 and read(bytes_path).splitlines() == [f"{b:02x}" for b in ref],
          f"cli --bytes：{read(bytes_path)!r}")
    r = subprocess.run([sys.executable, "-B", RVASM, src, "-o", hex_path, "--compress", "--listing",
                        "--base", "0x80000000"],
                       capture_output=True, text=True)
    check("80000008      bfe5  " in r.stdout, f"cli --compress：j 应当压缩成 bfe5：{r.stdout!r}")
    bad, bad_hex = os.path.join(OUT, "cli_bad.s"), os.path.join(OUT, "cli_bad.hex")
    write(bad, "nop\nnop\naddi a0, a0, 4096\n")
    if os.path.exists(bad_hex):
        os.remove(bad_hex)
    r = subprocess.run([sys.executable, "-B", RVASM, bad, "-o", bad_hex], capture_output=True,
                       text=True)
    check(r.returncode == 1 and re.fullmatch(re.escape(bad) + r":3: .*超出范围.*\n", r.stderr)
          and not os.path.exists(bad_hex), f"cli 出错：退出码 {r.returncode}，stderr {r.stderr!r}")


# ------------------------------------------------------------------ 7. 自检：故意改错，比较能发现
def mutation_tests(text: str, img, ref: bytes, ref_c: bytes) -> None:
    rng = random.Random(7)
    for _ in range(3):
        k = rng.randrange(len(img.data))
        bad = bytearray(img.data)
        bad[k] ^= 1 << rng.randrange(8)
        check(diff_images(bytes(bad), ref) != [], f"自检：+0x{k:x} 处翻转一位，没有被发现")
    check(diff_images(img.data[:-4], ref) != [], "自检：少了一个字，没有被发现")

    good_b, good_split, good_compress = rvasm.enc_b, rvasm.hi_lo, rv_rvc.compress

    def swapped_b(opcode, funct3, rs1, rs2, imm):     # 立即数的第 11、12 位互换
        return good_b(opcode, funct3, rs1, rs2,
                      imm & ~0x1800 | (imm >> 1 & 0x800) | (imm << 1 & 0x1000))

    def unrounded(value):                             # 忘了 +0x800
        return (value & 0xFFFFFFFF) >> 12, good_split(value)[1]

    def lazy(name, rd, rs1, rs2, imm):                # 从不压缩 c.lwsp
        return None if name == "lw" and rs1 == 2 else good_compress(name, rd, rs1, rs2, imm)

    for what, module, attr, broken, compress in [
            ("B 型立即数第 11、12 位互换", rvasm, "enc_b", swapped_b, False),
            ("%hi 忘了 +0x800", rvasm, "hi_lo", unrounded, False),
            ("少一种压缩", rv_rvc, "compress", lazy, True)]:
        original = getattr(module, attr)
        setattr(module, attr, broken)
        try:
            mutant = rvasm.assemble(text, 0, "corpus.s", compress).data
        finally:
            setattr(module, attr, original)
        check(diff_images(mutant, ref_c if compress else ref) != [], f"自检：{what}，语料没有发现")
    check(rvasm.assemble(text, 0, "corpus.s").data == img.data, "自检：编码函数没有复原")


def main() -> int:
    os.makedirs(OUT, exist_ok=True)
    negative_tests()
    cli_tests()
    if PREFIX:
        corpus = read(os.path.join(ASM, "corpus.s"))
        extra = read(os.path.join(ASM, "corpus_ext.s"))
        corpus_coverage(corpus + extra)
        img, ref, _ = compare("corpus.s", corpus, 0)
        compare("corpus.s", corpus, 0x80000000)
        for base in (0, 0x80000000):
            compare("corpus_ext.s", extra, base)
        free = corpus.replace(".option norvc", ".option rvc").replace("li      a0, 0xffffffff", "")
        _, ref_c, _ = compare("corpus_free.s", free, 0, compress=True)
        compare("corpus_ext_free.s", extra.replace(".option norvc", ".option rvc"), 0,
                compress=True)
        compare("far_jal.s", read(os.path.join(ASM, "far_jal.s")), 0)
        random_programs()
        edge_programs()
        mutation_tests(corpus, img, ref,
                       gnu_build("corpus_mut", corpus.replace(".option norvc", ""), 0, True)[0])
    if failures:
        for f in failures[:40]:
            print("FAIL ", f)
        print(f"FAIL  rvasm：{checks} 项检查，{len(failures)} 项不对")
        return 1
    print(f"PASS  rvasm：{checks} 项检查" + ("" if PREFIX else "（没有 GNU binutils，跳过了和它的比较）"))
    return 0


if __name__ == "__main__":
    sys.exit(main())

#!/usr/bin/env python3
"""Tests for tools/rvasm.py. Run with: python3 -B tools/tests/test_rvasm.py

GNU binutils (riscv64-elf-as / ld / objcopy / nm) is the independent reference:
every image rvasm builds is compared byte for byte with the GNU one.
  1. asm/corpus.s (every instruction, pseudo-instruction and directive) at two bases
  2. asm/far_jal.s (jal at the edges of its range)
  3. a random program (fixed seed), and encode_one() on each of its one-word lines
  4. negative tests: each error class is rejected with a message naming the line
  5. the command line: hex / bytes / symbols / listing output, error format, exit status
  6. mutation self-checks: the comparison does catch a wrong encoding
Prints 'PASS rvasm: N checks', or the failures and exits with status 1.
Scratch files go to build/rvasm_test/.
"""
from __future__ import annotations

import json
import os
import random
import re
import shutil
import subprocess
import sys

TESTS = os.path.dirname(os.path.abspath(__file__))
TOOLS = os.path.dirname(TESTS)
ROOT = os.path.dirname(TOOLS)
ASM = os.path.join(TESTS, "asm")
OUT = os.path.join(ROOT, "build", "rvasm_test")
RVASM = os.path.join(TOOLS, "rvasm.py")
sys.path.insert(0, TOOLS)
import rvasm  # noqa: E402

checks = 0
failures: list[str] = []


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


# ------------------------------------------------------------------ GNU reference
# .data (and .rodata) right after .text, aligned to 4 -- the flat image rvasm builds.
LINKER_SCRIPT = """SECTIONS
{{
  . = 0x{base:x};
  .text : {{ *(.text*) }}
  . = ALIGN(4);
  .data : {{ *(.data*) *(.rodata*) }}
}}
"""


def run(cmd: list[str]) -> str:
    r = subprocess.run(cmd, capture_output=True, text=True)
    if r.returncode:
        raise RuntimeError(f"{' '.join(cmd)} failed:\n{r.stderr}")
    return r.stdout


def gnu_source(text: str) -> str:
    """GNU as on RISC-V has no // comments: turn them into # (outside literals)."""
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


def gnu_build(name: str, text: str, base: int = 0) -> tuple[bytes, dict]:
    """Assemble and link with GNU binutils; return (image, {symbol: address})."""
    stem = os.path.join(OUT, name)
    write(stem + ".gnu.s", gnu_source(text))
    write(stem + ".ld", LINKER_SCRIPT.format(base=base))
    run(["riscv64-elf-as", "-march=rv32im_zicsr", "-mabi=ilp32", "-mno-relax",
         stem + ".gnu.s", "-o", stem + ".o"])
    run(["riscv64-elf-ld", "-m", "elf32lriscv", "--no-relax", "--no-warn-rwx-segments",
         "-T", stem + ".ld", stem + ".o", "-o", stem + ".elf"])
    run(["riscv64-elf-objcopy", "-O", "binary", stem + ".elf", stem + ".bin"])
    with open(stem + ".bin", "rb") as f:
        data = f.read()
    symbols = {}
    for line in run(["riscv64-elf-nm", stem + ".elf"]).splitlines():
        parts = line.split()
        if len(parts) == 3 and not parts[2].startswith("$"):     # $x / $d: mapping symbols
            symbols[parts[2]] = int(parts[0], 16)
    return data + bytes(-len(data) % 4), symbols


def diff_images(mine: bytes, ref: bytes, listing=(), base: int = 0, limit: int = 4) -> list[str]:
    """Word-by-word differences between two images; [] when they are identical."""
    rows = {addr - base: text for addr, _, text in listing}
    out = []
    if len(mine) != len(ref):
        out.append(f"size: rvasm {len(mine)} bytes, GNU {len(ref)} bytes")
    for i in range(0, min(len(mine), len(ref)), 4):
        a, b = mine[i:i + 4], ref[i:i + 4]
        if a != b:
            out.append(f"+0x{i:x}: rvasm {a[::-1].hex()}  GNU {b[::-1].hex()}  {rows.get(i, '')}")
            if len(out) >= limit:
                break
    return out


def compare(name: str, text: str, base: int = 0):
    """Assemble with both tools, require identical images and symbol values."""
    img = rvasm.assemble(text, base, name)
    ref, gsyms = gnu_build(name.replace(".", "_") + f"_{base:x}", text, base)
    diff = diff_images(img.data, ref, img.listing, base)
    check(not diff, f"{name} @0x{base:x}: image differs from GNU as:\n    " + "\n    ".join(diff))
    for sym, value in gsyms.items():
        mine = img.symbols.get(sym)
        check(mine is not None and mine & 0xFFFFFFFF == value,
              f"{name}: symbol {sym} = {mine} in rvasm, 0x{value:x} in GNU")
    extra = {s for s in img.symbols if not s.startswith(".L")} - set(gsyms)
    check(not extra, f"{name}: symbols missing from GNU's table: {sorted(extra)}")
    return img, ref, gsyms


# ------------------------------------------------------------------ 1-2. corpus
REQUIRED_INSNS = """lui auipc jal jalr beq bne blt bge bltu bgeu lb lh lw lbu lhu sb sh sw addi slti
    sltiu xori ori andi slli srli srai add sub sll slt sltu xor srl sra or and fence ecall ebreak
    csrrw csrrs csrrc csrrwi csrrsi csrrci mret wfi mul mulh mulhsu mulhu div divu rem remu""".split()
REQUIRED_PSEUDO = """nop li la mv not neg seqz snez sltz sgtz beqz bnez blez bgez bltz bgtz bgt ble
    bgtu bleu j jr ret call tail csrr csrw csrs csrc csrwi csrsi csrci""".split()
REQUIRED_FORMS = [("jal", 1), ("jalr", 1), ("fence", 0)]        # pseudo forms of real names
REQUIRED_DIRECTIVES = """.text .data .word .half .byte .ascii .asciz .string .zero .space .align
    .balign .equ .set .globl .global .section .option .type .size .org""".split()
REQUIRED_LI = ["0x7ff", "0x800", "0xfffff800", "0x80000000", "0x12345678", "-1", "-2048", "2047"]


def corpus_coverage(text: str) -> None:
    """The corpus really uses everything the brief lists (parsed independently of rvasm)."""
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
    for name in REQUIRED_INSNS + REQUIRED_PSEUDO + REQUIRED_DIRECTIVES:
        check(name in names, f"corpus.s does not use {name}")
    for form in REQUIRED_FORMS:
        check(form in used, f"corpus.s does not use the form {form}")
    for value in REQUIRED_LI:
        check(value in li_values, f"corpus.s does not use li with {value}")


# ------------------------------------------------------------------ 3. random program
R_OPS = "add sub sll slt sltu xor srl sra or and mul mulh mulhsu mulhu div divu rem remu".split()
I_OPS = "addi slti sltiu xori ori andi".split()
CSR_NAMES = """mstatus misa mie mtvec mscratch mepc mcause mtval mip mcycle minstret mcycleh
    minstreth mvendorid marchid mimpid mhartid""".split()
REG_NAMES = [f"x{i}" for i in range(32)] + """zero ra sp gp tp t0 t1 t2 s0 fp s1 a0 a1 a2 a3 a4 a5
    a6 a7 s2 s3 s4 s5 s6 s7 s8 s9 s10 s11 t3 t4 t5 t6""".split()
LI_EDGES = [0, 1, -1, 2047, 2048, -2048, -2049, 0x7FF, 0x800, 0xFFF, 0x1000, 0x7FFFF800,
            0x7FFFFFFF, 0x80000000, 0x80000800, 0xFFFFF000, 0xFFFFF7FF, 0xFFFFF800, 0xFFFFFFFF]


class RandomProgram:
    def __init__(self, seed: int, n_text: int, n_data: int):
        self.rng, self.n, self.m = random.Random(seed), n_text, n_data

    def num(self, v: int) -> str:
        r, sign, mag = self.rng.random(), "-" if v < 0 else "", abs(v)
        if r < 0.5 or mag < 2:
            return str(v)
        if r < 0.8:
            return f"{sign}0x{mag:x}"
        return f"{sign}0b{mag:b}" if r < 0.9 else f"{sign}0{mag:o}"

    def imm(self, lo: int, hi: int) -> str:
        rng = self.rng
        return self.num(rng.choice([lo, hi, 0, rng.randint(lo, hi), rng.randint(lo, hi),
                                    rng.randint(max(lo, -16), min(hi, 16))]))

    def reg(self) -> str:
        return self.rng.choice(REG_NAMES)

    def near(self, i: int) -> str:            # within +-200 lines: inside the branch range
        return f"r{self.rng.randint(max(0, i - 200), min(self.n - 1, i + 200))}"

    def any_label(self) -> str:
        return f"r{self.rng.randrange(self.n)}" if self.rng.random() < 0.7 else f"d{self.rng.randrange(self.m)}"

    def mem(self) -> str:
        return self.rng.choice([f"{self.imm(-2048, 2047)}({self.reg()})", f"({self.reg()})",
                                f"%lo({self.any_label()})({self.reg()})"])

    def csr(self) -> str:
        return self.rng.choice(CSR_NAMES) if self.rng.random() < 0.6 else self.num(self.rng.randrange(4096))

    def li_value(self) -> str:
        rng = self.rng
        v = rng.choice([rng.choice(LI_EDGES), rng.randint(-2**31, 2**32 - 1), rng.randint(-3000, 3000),
                        rng.randint(0, 0xFFFFF) << 12, (rng.randint(0, 0xFFFFF) << 12) + rng.randint(-2048, 2047)])
        return self.num(max(-2**31, min(v, 2**32 - 1)))

    def text_line(self, i: int) -> str:
        rng, reg, imm = self.rng, self.reg, self.imm
        t = self.near(i)
        line = rng.choice([
            lambda: f"{rng.choice(R_OPS)} {reg()}, {reg()}, {reg()}",
            lambda: f"{rng.choice(I_OPS)} {reg()}, {reg()}, {imm(-2048, 2047)}",
            lambda: f"addi {reg()}, {reg()}, %lo({self.any_label()})",
            lambda: f"{rng.choice(['slli', 'srli', 'srai'])} {reg()}, {reg()}, {imm(0, 31)}",
            lambda: f"{rng.choice(['lb', 'lh', 'lw', 'lbu', 'lhu'])} {reg()}, {self.mem()}",
            lambda: f"{rng.choice(['sb', 'sh', 'sw'])} {reg()}, {self.mem()}",
            lambda: f"{rng.choice(['beq', 'bne', 'blt', 'bge', 'bltu', 'bgeu', 'bgt', 'ble', 'bgtu', 'bleu'])} {reg()}, {reg()}, {t}",
            lambda: f"{rng.choice(['beqz', 'bnez', 'blez', 'bgez', 'bltz', 'bgtz'])} {reg()}, {t}",
            lambda: f"{rng.choice(['lui', 'auipc'])} {reg()}, {imm(0, 0xFFFFF)}",
            lambda: f"lui {reg()}, %hi({self.any_label()})",
            lambda: rng.choice([f"jal {reg()}, {t}", f"jal {t}", f"j {t}", f"call {self.near(i)}", f"tail {t}"]),
            lambda: rng.choice([f"jalr {reg()}, {self.mem()}", f"jalr {reg()}", f"jr {reg()}", "ret"]),
            lambda: f"{rng.choice(['csrrw', 'csrrs', 'csrrc'])} {reg()}, {self.csr()}, {reg()}",
            lambda: f"{rng.choice(['csrrwi', 'csrrsi', 'csrrci'])} {reg()}, {self.csr()}, {imm(0, 31)}",
            lambda: rng.choice([f"csrr {reg()}, {self.csr()}", f"csrw {self.csr()}, {reg()}",
                                f"csrs {self.csr()}, {reg()}", f"csrc {self.csr()}, {reg()}",
                                f"csrwi {self.csr()}, {imm(0, 31)}", f"csrsi {self.csr()}, {imm(0, 31)}",
                                f"csrci {self.csr()}, {imm(0, 31)}"]),
            lambda: rng.choice(["fence", "ecall", "ebreak", "mret", "wfi", "nop",
                                "fence " + ", ".join("".join(c for c in "iorw" if rng.random() < 0.5) or "rw"
                                                     for _ in range(2))]),
            lambda: f"li {reg()}, {self.li_value()}",
            lambda: f"la {rng.choice(REG_NAMES[1:32])}, {self.any_label()}",     # GNU as: la x0 is illegal
            lambda: f"{rng.choice(['mv', 'not', 'neg', 'seqz', 'snez', 'sltz', 'sgtz'])} {reg()}, {reg()}",
        ])()
        if rng.random() < 0.05:                               # mnemonics are case-insensitive
            head, _, rest = line.partition(" ")
            line = head.upper() + " " + rest
        return line

    def data_line(self) -> str:
        rng = self.rng
        kind = rng.randrange(7)
        if kind == 0:
            return ".word " + ", ".join(self.num(rng.randint(-2**31, 2**32 - 1)) for _ in range(rng.randint(1, 4)))
        if kind == 1:
            return ".word " + ", ".join(self.any_label() for _ in range(rng.randint(1, 3)))
        if kind == 2:
            return ".half " + ", ".join(self.num(rng.randint(-32768, 65535)) for _ in range(rng.randint(1, 4)))
        if kind == 3:
            return ".byte " + ", ".join(self.num(rng.randint(-128, 255)) for _ in range(rng.randint(1, 5)))
        if kind == 4:
            chars = "".join(rng.choice('abcXYZ019 ,#:"\\') for _ in range(rng.randint(0, 9)))
            body = chars.replace("\\", "\\\\").replace('"', '\\"')
            return f'{rng.choice([".ascii", ".asciz", ".string"])} "{body}"'
        if kind == 5:
            return rng.choice([f".align {rng.randint(0, 3)}", f".balign {rng.choice([1, 2, 4, 8])}"])
        return f".zero {rng.randint(0, 9)}"

    def build(self) -> tuple[str, list[str]]:
        text = [self.text_line(i) for i in range(self.n)]
        lines = [f"r{i}: {t}" for i, t in enumerate(text)]
        lines += [".data"] + [f"d{k}: {self.data_line()}" for k in range(self.m)]
        return "\n".join(lines) + "\n", text


# ------------------------------------------------------------------ 4. negative tests
NEGATIVE = [   # (source, line of the error, text the message must contain)
    ("nop\nfrob a0, a1\n", 2, "未知的指令"),
    ("add a0, a1, x32\n", 1, "无效的寄存器"),
    ("addi A0, a0, 1\n", 1, "无效的寄存器"),                 # GNU as rejects it too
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
    ("csrr a0, mstatuss\n", 1, "未知的 CSR"),
    ("li a0, 0x100000000\n", 1, "32 位"),                  # GNU as silently emits lui a0, 0
    ("li a0, -0x80000001\n", 1, "32 位"),
    (".byte 256\n", 1, "超出 1 字节"),
    (".byte -129\n", 1, "超出 1 字节"),                    # GNU as silently stores 0x7f
    (".half 0x10000\n", 1, "超出 2 字节"),
    (".word 0x100000000\n", 1, "超出 4 字节"),
    ("nop\nj nowhere\n", 2, "未定义的符号"),
    (".data\n.word missing + 4\n", 2, "未定义的符号"),
    ("beq a0, a1, 1f\n", 1, "局部标号"),
    ("1: nop\nj 1f\n", 2, "局部标号"),
    ("x: nop\nx: nop\n", 2, "重复定义"),
    (".equ x, 1\nx: nop\n", 2, "重复定义"),
    (".equ x, 1\n.set x, 2\n", 2, "重复定义"),              # GNU as allows redefinition
    ("beq a0, a1, far\n.zero 4092\nfar: nop\n", 1, "超出范围"),   # +4096; GNU as: bne + jal
    ("b: nop\n.zero 4096\nbeq a0, a1, b\n", 3, "超出范围"),        # -4100
    ("jal far\n.zero 1048572\nfar: nop\n", 1, "超出范围"),          # +1048576
    ("k: nop\n.zero 1048576\nj k\n", 3, "超出范围"),               # -1048580
    ("j t\n.byte 1\nt: .byte 2\n", 1, "4 字节对齐"),              # GNU as accepts it
    ("beq a0, a1, 6\n", 1, "4 字节对齐"),
    ("call 0x102\n", 1, "4 字节对齐"),
    (".byte 1\nnop\n", 2, "指令地址"),
    (".foo 1\n", 1, "未知的汇编指示符"),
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
    ("nop; nop\n", 1, "未知的指令"),                         # one statement per line
]


def negative_tests() -> None:
    for source, line, needle in NEGATIVE:
        try:
            rvasm.assemble(source, 0, "neg.s")
        except rvasm.AsmError as e:
            check(e.line == line and needle in e.msg and str(e).startswith(f"neg.s:{line}: "),
                  f"negative {source!r}: got '{e}', want line {line} and '{needle}'")
        else:
            check(False, f"negative {source!r}: accepted, want an error on line {line}")
    for line in ["li a0, 0x12345678", ".word 1", "", "frob"]:
        try:
            rvasm.encode_one(line)
            check(False, f"encode_one({line!r}) accepted")
        except rvasm.AsmError:
            check(True, "")


# ------------------------------------------------------------------ 5. command line
def cli_tests() -> None:
    src = os.path.join(OUT, "cli.s")
    text = "start:  li a0, 0x12345678\n        j start\n        .data\nvalue:  .byte 1, 2, 3\n"
    write(src, text)
    ref, gsyms = gnu_build("cli", text)
    hex_path, sym_path, bytes_path = (os.path.join(OUT, n) for n in ("cli.hex", "cli.sym.json", "cli.bytes"))
    r = subprocess.run([sys.executable, "-B", RVASM, src, "-o", hex_path, "--listing",
                        "--symbols", sym_path], capture_output=True, text=True)
    check(r.returncode == 0 and not r.stderr, f"cli: exit {r.returncode}, stderr {r.stderr!r}")
    words = [f"{int.from_bytes(ref[i:i + 4], 'little'):08x}" for i in range(0, len(ref), 4)]
    check(read(hex_path).splitlines() == words, f"cli: hex file {read(hex_path)!r} != GNU {words}")
    check(json.loads(read(sym_path)) == gsyms, f"cli: symbols {read(sym_path)!r} != GNU {gsyms}")
    rows = r.stdout.splitlines()
    check(all(re.fullmatch(r"[0-9a-f]{8}  [0-9a-f]{8}  .*", row) for row in rows), f"cli: listing {rows}")
    check(rows[:2] == ["00000000  12345537  start:  li a0, 0x12345678",
                       "00000004  67850513  addi a0, a0, 1656"], f"cli: li listing rows {rows[:2]}")
    check(len(rows) == 4 and rows[3].startswith("0000000c  00030201  value:"), f"cli: data row {rows}")
    r = subprocess.run([sys.executable, "-B", RVASM, src, "-o", bytes_path, "--bytes"],
                       capture_output=True, text=True)
    check(r.returncode == 0 and read(bytes_path).splitlines() == [f"{b:02x}" for b in ref],
          f"cli --bytes: {read(bytes_path)!r}")
    bad, bad_hex = os.path.join(OUT, "cli_bad.s"), os.path.join(OUT, "cli_bad.hex")
    write(bad, "nop\nnop\naddi a0, a0, 4096\n")
    if os.path.exists(bad_hex):
        os.remove(bad_hex)
    r = subprocess.run([sys.executable, "-B", RVASM, bad, "-o", bad_hex], capture_output=True, text=True)
    check(r.returncode == 1 and re.fullmatch(re.escape(bad) + r":3: .*超出范围.*\n", r.stderr)
          and not os.path.exists(bad_hex), f"cli error: exit {r.returncode}, stderr {r.stderr!r}")


# ------------------------------------------------------------------ 6. mutation self-checks
def mutation_tests(text: str, img, ref: bytes) -> None:
    rng = random.Random(7)
    for _ in range(3):
        k = rng.randrange(len(img.data))
        bad = bytearray(img.data)
        bad[k] ^= 1 << rng.randrange(8)
        check(diff_images(bytes(bad), ref) != [], f"mutation: a flipped bit at +0x{k:x} went unnoticed")
    check(diff_images(img.data[:-4], ref) != [], "mutation: a missing word went unnoticed")

    good_b, good_split = rvasm.enc_b, rvasm.hi_lo

    def swapped_b(opcode, funct3, rs1, rs2, imm):     # imm[11] and imm[12] exchanged
        imm = imm & ~0x1800 | (imm >> 1 & 0x800) | (imm << 1 & 0x1000)
        return good_b(opcode, funct3, rs1, rs2, imm)

    def unrounded(value):                             # forgets the +0x800 rounding
        return (value & 0xFFFFFFFF) >> 12, good_split(value)[1]

    for name, attr, broken in [("B-type imm[11]/imm[12] swap", "enc_b", swapped_b),
                               ("%hi without +0x800 rounding", "hi_lo", unrounded)]:
        original = getattr(rvasm, attr)
        setattr(rvasm, attr, broken)
        try:
            mutant = rvasm.assemble(text, 0, "corpus.s").data
        finally:
            setattr(rvasm, attr, original)
        check(diff_images(mutant, ref) != [], f"mutation: {name} went unnoticed by the corpus")
    check(rvasm.assemble(text, 0, "corpus.s").data == img.data, "mutation: encoders not restored")


def main() -> int:
    missing = [t for t in ("riscv64-elf-as", "riscv64-elf-ld", "riscv64-elf-objcopy", "riscv64-elf-nm")
               if not shutil.which(t)]
    if missing:
        print(f"FAIL rvasm: GNU binutils not found: {', '.join(missing)}")
        return 1
    os.makedirs(OUT, exist_ok=True)

    corpus = read(os.path.join(ASM, "corpus.s"))
    corpus_coverage(corpus)
    img, ref, _ = compare("corpus.s", corpus, 0)
    compare("corpus.s", corpus, 0x80000000)
    compare("far_jal.s", read(os.path.join(ASM, "far_jal.s")), 0)

    program, lines = RandomProgram(seed=2026, n_text=3000, n_data=400).build()
    write(os.path.join(OUT, "random.s"), program)
    _, rref, rsyms = compare("random.s", program)
    for i, line in enumerate(lines[:-1]):                 # encode_one on every one-word line
        pc = rsyms[f"r{i}"]
        if rsyms[f"r{i + 1}"] - pc == 4:
            want = int.from_bytes(rref[pc:pc + 4], "little")
            try:
                got = rvasm.encode_one(line, pc, rsyms)
            except rvasm.AsmError as e:
                got = f"error {e}"
            check(got == want, f"encode_one({line!r}, pc=0x{pc:x}) = {got}, GNU 0x{want:08x}")

    negative_tests()
    cli_tests()
    mutation_tests(corpus, img, ref)

    if failures:
        for f in failures[:40]:
            print("FAIL", f)
        print(f"FAIL rvasm: {len(failures)} of {checks} checks failed")
        return 1
    print(f"PASS rvasm: {checks} checks")
    return 0


if __name__ == "__main__":
    sys.exit(main())

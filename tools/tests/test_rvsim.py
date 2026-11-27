"""Checks for tools/rvsim.py (python3 -B tools/tests/test_rvsim.py).

1. The 40 official rv32ui tests (cpu/riscv-tests/hex, built by GNU as) must end with gp == 1.
2. disasm() is checked against the assembler, which itself is checked against GNU as:
   for random operands of every mnemonic, encode -> disasm -> encode must give the word back.
3. A handful of hand-written semantic checks for things rv32ui does not reach
   (x0, RV32M corner cases, the UART, CSRs / traps / the timer interrupt).
"""
from __future__ import annotations

import random
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "tools"))
import rvasm  # noqa: E402
import rvsim  # noqa: E402

checks = 0
failures: list[str] = []


def check(cond: bool, what: str) -> None:
    global checks
    checks += 1
    if not cond:
        failures.append(what)


def run(text: str, **kw) -> rvsim.Sim:
    sim = rvsim.Sim(**kw)
    sim.load_words(rvasm.assemble(text).words)
    sim.run(100_000)
    return sim


def riscv_tests() -> None:
    files = sorted((ROOT / "cpu" / "riscv-tests" / "hex").glob("*.hex"))
    check(len(files) == 40, f"riscv-tests: {len(files)} hex files, expected 40")
    for f in files:
        sim = rvsim.Sim()
        sim.load_hex(f)
        try:
            sim.run(200_000)
        except rvsim.SimError as e:
            failures.append(f"riscv-tests {f.stem}: {e}")
            continue
        check(sim.halted and sim.x[3] == 1, f"riscv-tests {f.stem}: halted={sim.halted} gp={sim.x[3]:#x} (failing case {sim.x[3] >> 1})")


def round_trip() -> None:
    rng = random.Random(2026)
    regs = rvsim.ABI
    for mn, (syntax, *_rest) in rvasm.OPCODES.items():
        for _ in range(60):
            pc = rng.randrange(0, 1 << 20) & ~3
            r = lambda: rng.choice(regs)                                   # noqa: E731
            imm12 = rng.choice([0, 1, -1, 2047, -2048, rng.randrange(-2048, 2048)])
            if syntax == "R":
                text = f"{mn} {r()}, {r()}, {r()}"
            elif syntax == "I":
                text = f"{mn} {r()}, {r()}, {imm12}"
            elif syntax == "SH":
                text = f"{mn} {r()}, {r()}, {rng.randrange(32)}"
            elif syntax == "L":
                text = f"{mn} {r()}, {imm12}({r()})"
            elif syntax == "S":
                text = f"{mn} {r()}, {imm12}({r()})"
            elif syntax == "B":
                text = f"{mn} {r()}, {r()}, {max(0, pc + rng.randrange(-4096, 4096) & ~3)}"
            elif syntax == "U":
                text = f"{mn} {r()}, {rng.randrange(1 << 20)}"
            elif syntax == "J":
                text = f"{mn} {r()}, {max(0, pc + rng.randrange(-(1 << 20), 1 << 20) & ~3)}"
            elif syntax == "CSR":
                text = f"{mn} {r()}, {rng.choice(list(rvasm.CSRS))}, {r()}"
            elif syntax == "CSRI":
                text = f"{mn} {r()}, {rng.choice(list(rvasm.CSRS))}, {rng.randrange(32)}"
            elif syntax == "SYS":
                text = mn
            else:                                                          # FENCE
                continue
            try:
                word = rvasm.encode_one(text, pc)
            except rvasm.AsmError:
                continue                                                   # target out of reach: skip
            shown = rvsim.disasm(word, pc)
            try:
                back = rvasm.encode_one(shown, pc)
            except rvasm.AsmError as e:
                failures.append(f"disasm {text!r} -> {shown!r}: {e}")
                continue
            check(back == word, f"round trip {text!r}: {word:08x} -> {shown!r} -> {back:08x}")
            check(rvsim.mnemonic(word) == mn, f"mnemonic {text!r}: {rvsim.mnemonic(word)}")
    for bad in (0x0000_0000, 0xFFFF_FFFF, 0x0000_1013 | (1 << 25), 0x4000_1033, 0x0000_2063, 0x0000_3003):
        check(rvsim.mnemonic(bad) is None, f"{bad:08x} should be illegal, got {rvsim.mnemonic(bad)}")


def semantics() -> None:
    sim = run("li t0, 5\n addi x0, t0, 7\n mv a0, x0\n ebreak")
    check(sim.x[0] == 0 and sim.x[10] == 0, "x0 stays 0")
    sim = run("""
        li a0, -7
        li a1, 2
        div a2, a0, a1
        rem a3, a0, a1
        li a4, 0
        div a5, a0, a4
        remu a6, a0, a4
        lui t0, 0x80000
        li t1, -1
        div s0, t0, t1
        rem s1, t0, t1
        mulh s2, a0, a1
        mulhu s3, a0, a1
        mulhsu s4, a0, a1
        ebreak""", m_ext=True)
    want = {12: -3, 13: -1, 15: -1, 16: -7, 8: 0x8000_0000, 9: 0, 18: -1, 19: 1, 20: -1}
    for reg, v in want.items():
        check(sim.x[reg] == v & 0xFFFF_FFFF, f"RV32M x{reg} = {sim.x[reg]:08x}, want {v & 0xFFFFFFFF:08x}")
    sim = run("""
        li t0, 0x10000000
        li t1, 'O'
        sb t1, 0(t0)
        li t1, 'K'
        sb t1, 0(t0)
        lw a0, 4(t0)
        ebreak""")
    check(bytes(sim.uart) == b"OK" and sim.x[10] == 1, f"uart {bytes(sim.uart)!r}")
    try:
        run("ecall")
        check(False, "ecall without --traps should stop the simulator")
    except rvsim.SimError:
        check(True, "")
    # traps: ecall -> handler adds 4 to mepc and returns; illegal instruction; timer interrupt
    sim = run("""
        la t0, handler
        csrw mtvec, t0
        li a0, 0
        ecall
        addi a0, a0, 100
        .word 0xffffffff
        addi a0, a0, 1000
        ebreak
    handler:
        csrr t1, mcause
        add a0, a0, t1
        csrr t2, mepc
        addi t2, t2, 4
        csrw mepc, t2
        mret""", traps=True)
    check(sim.x[10] == 11 + 100 + 2 + 1000, f"traps: a0 = {sim.x[10]}")
    sim = run("""
        la t0, handler
        csrw mtvec, t0
        li t0, 0x20000000
        li t1, 40
        sw t1, 8(t0)            # mtimecmp = 40
        sw zero, 12(t0)
        li t1, 0x80
        csrw mie, t1            # MTIE
        csrsi mstatus, 8        # MIE
        li a0, 0
    spin:
        addi a1, a1, 1
        beqz a0, spin
        ebreak
    handler:
        csrr a0, mcause
        li t1, -1
        sw t1, 8(t0)            # 把 mtimecmp 推到很远：清掉中断
        mret""", traps=True)
    check(sim.x[10] == 0x8000_0007 and 5 < sim.x[11] < 40, f"timer interrupt: a0 = {sim.x[10]:08x}, a1 = {sim.x[11]}")


def main() -> int:
    riscv_tests()
    round_trip()
    semantics()
    for f in failures[:20]:
        print("FAIL ", f)
    if failures:
        print(f"FAIL rvsim: {len(failures)} of {checks} checks")
        return 1
    print(f"PASS rvsim: {checks} checks")
    return 0


if __name__ == "__main__":
    sys.exit(main())

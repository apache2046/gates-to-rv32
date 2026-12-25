#!/usr/bin/env python3
"""rvsim.py 的测试：python3 -B tools/tests/test_rvsim.py

  1. 反汇编：每条指令（包括 A 扩展和全部 c.*）配上随机的操作数，汇编 → 反汇编 → 再汇编，要得到原来的机器码
     （汇编器本身由 test_rvasm.py 和 GNU as 核对过）；再拿全部 16 位编码和几万个 32 位编码，与 GNU objdump 比较：
     哪些合法，反汇编成什么（没有 GNU binutils 就跳过）
  2. 手算过答案的小程序：乘除法的角落、压缩指令、原子指令、trap、三种中断、用户态、关掉某个扩展
  3. 命令行：退出码和报错
官方的指令测试、和 C++ 模拟器的逐条比较，在 make -C cpu/tests check 和 make -C iss check 里。
"""
from __future__ import annotations

import random
import re
import subprocess
import sys
import tempfile
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "tools"))
import env  # noqa: E402
import rv_rvc  # noqa: E402
import rvasm  # noqa: E402
import rvsim  # noqa: E402

checks = 0
failures: list[str] = []


def check(ok: bool, what: str) -> None:
    global checks
    checks += 1
    if not ok:
        failures.append(what)


def run(text: str, map: str = "small", **kw) -> rvsim.Sim:
    sim = rvsim.Sim(map, **kw)
    sim.load_words(rvasm.assemble(text, sim.base).words)
    sim.run(100_000)
    return sim


# ------------------------------------------------------------------ 1. 反汇编
def round_trip() -> None:
    rng = random.Random(2026)
    reg = lambda: rng.choice(rvsim.ABI)                                     # noqa: E731
    imm = lambda: rng.choice([0, 1, -1, 2047, -2048, rng.randrange(-2048, 2048)])  # noqa: E731
    forms = {"R": lambda pc: f"{reg()}, {reg()}, {reg()}",
             "I": lambda pc: f"{reg()}, {reg()}, {imm()}",
             "SH": lambda pc: f"{reg()}, {reg()}, {rng.randrange(32)}",
             "L": lambda pc: f"{reg()}, {imm()}({reg()})",
             "S": lambda pc: f"{reg()}, {imm()}({reg()})",
             "U": lambda pc: f"{reg()}, {rng.randrange(1 << 20):#x}",
             "B": lambda pc: f"{reg()}, {reg()}, {pc + rng.randrange(-2048, 2048) * 2:#x}",
             "J": lambda pc: f"{reg()}, {pc + rng.randrange(-1 << 19, 1 << 19) * 2:#x}",
             "LR": lambda pc: f"{reg()}, ({reg()})",
             "AMO": lambda pc: f"{reg()}, {reg()}, ({reg()})",
             "CSR": lambda pc: f"{reg()}, {rng.choice(list(rvasm.CSRS))}, {reg()}",
             "CSRI": lambda pc: f"{reg()}, {rng.choice(list(rvasm.CSRS))}, {rng.randrange(32)}",
             "FENCE": lambda pc: "iorw, rw", "SYS": lambda pc: ""}
    for mn, (syntax, *_) in rvasm.OPCODES.items():
        for _ in range(60):
            pc = 0x200000 + 2 * rng.randrange(1 << 18)
            text = f"{mn} {forms[syntax](pc)}".strip()
            word = rvasm.encode_one(text, pc)
            shown = rvsim.disasm(word, pc)
            check(rvasm.encode_one(shown, pc) == word, f"{text} → {word:08x} → {shown}")
            check(rvsim.mnemonic(word) == re.sub(r"\.(aqrl|aq|rl)$", "", mn)
                  or mn in ("fence.tso", "pause"), f"{text}：助记符是 {rvsim.mnemonic(word)}")
    for code in range(65536):                              # 16 位的编码全部试一遍
        if code & 3 == 3 or rv_rvc.expand(code) is None:
            continue
        pc = 0x1000
        shown = rvsim.disasm(code, pc)
        check(rvasm.encode_one(shown, pc) == code
              or rv_rvc.expand(code) == rv_rvc.expand(rvasm.encode_one(shown, pc)),
              f"{code:04x} → {shown} → {rvasm.encode_one(shown, pc):04x}")
    for bad in (0x0000_0000, 0xFFFF_FFFF, 0x0200_1013, 0x4000_1033, 0x0000_2063, 0x0000_3003,
                0x1014_252F, 0x0000_B02F):
        check(rvsim.mnemonic(bad) is None, f"{bad:08x} 应当是非法指令，却认成了 {rvsim.mnemonic(bad)}")


def against_objdump() -> str:
    """两边的说法应当相同；objdump 不管 RV32 不允许的移位量，也认得 S 态的指令，这几处按手册来。"""
    prefix = env.riscv_prefix()
    if not prefix:
        return "（没有 GNU binutils，跳过了和 objdump 的比较）"
    rng = random.Random(7)
    codes, words = [c for c in range(65536) if c & 3 != 3], []
    while len(words) < 40000:                              # 合法的机器码，其中一半再翻转一两位
        kind, match = rng.choice(list(rvsim.INSNS.values()))
        w = match | rng.getrandbits(32) & ~rvsim.KINDS[kind][0]
        for _ in range(rng.choice([0, 0, 1, 2])):
            w ^= 1 << rng.randrange(2, 32)
        if w & 0x1F != 0x1F:                               # 最低 5 位全 1：留给比 32 位更长的指令
            words.append(w)
    with tempfile.TemporaryDirectory() as tmp:
        src, obj = Path(tmp) / "a.s", Path(tmp) / "a.o"
        src.write_text("".join(f".insn 2, {c:#x}\n" for c in codes) + "".join(f".insn 4, {w:#x}\n"
                                                                              for w in words))
        subprocess.run([prefix + "as", "-march=rv32imac_zicsr_zifencei_zicntr_zihintpause",
                        "-mabi=ilp32", str(src), "-o", str(obj)], check=True,
                       env=env.tool_env())
        text = subprocess.run([prefix + "objdump", "-d", "-M", "no-aliases", str(obj)], check=True,
                              env=env.tool_env(), capture_output=True,
                              text=True).stdout
    rows = re.findall(r"^\s*([0-9a-f]+):\t([0-9a-f]+)\s+\t(.*)$", text, re.M)
    check(len(rows) == len(codes) + len(words), f"objdump 只给出 {len(rows)} 行")

    def plain(line: str, target_is_hex: bool) -> list[str]:
        """拆成助记符和操作数，数一律写成十进制。"""
        text = re.sub(r"\s*(#|<).*$", "", line).strip()
        name, _, rest = text.partition("\t" if "\t" in line else " ")
        ops = [t.strip() for t in rest.split(",")] if rest.strip() else []
        jumps = name.lstrip("c.").startswith(("b", "j"))
        if target_is_hex and jumps and ops and "(" not in ops[-1] and ops[-1] not in rvsim.ABI:
            ops[-1] = "0x" + ops[-1].removeprefix("0x")
        if name in ("c.slli64", "c.srli64", "c.srai64"):
            name, ops = name[:-2], ops + ["0"]
        if name == "c.addi" and ops[0] == "zero":
            name, ops = "c.nop", [] if ops[1] == "0" else ops[1:]
        return [name] + [str(int(t, 16)) if t.startswith("0x") else t for t in ops]

    legal = 0
    for addr, raw, theirs in rows:
        pc, w = int(addr, 16), int(raw, 16)
        shown = rvsim.disasm(w, pc)
        bad, bad_there = shown.startswith("."), theirs.startswith(".insn")
        legal += not bad
        name = theirs.split("\t")[0]
        if bad and not bad_there:                          # 移位量的最高位是 1；S 态和虚拟化的指令；规定为非法的两个编码
            check(name.lstrip("c.") in ("slli", "srli", "srai")
                  and w >> (25 if w & 3 == 3 else 12) & 1
                  or name in ("sret", "uret", "hret", "sfence.vma", "c.unimp") or w == 0x6101,
                  f"{raw}：我们说非法，objdump 说是 {theirs}")
        elif bad_there and not bad:                        # fence 里没有用到的字段：手册要求忽略
            check(shown.startswith("fence"), f"{raw}：我们说是 {shown}，objdump 说非法")
        elif not bad:
            a, b = plain(shown, False), plain(theirs, True)
            named = rvsim.CSR_NAMES | rvsim.OTHER_CSRS
            if a[0].startswith("csr") and rvsim.decode(w).imm not in named:
                a[2] = b[2] = ""                           # 我们没有给它起名字的 CSR
            check(a == b, f"{raw}：我们写成 {shown}，objdump 写成 {theirs}")
    return f"（其中 {len(rows)} 个编码和 objdump 比较，合法的 {legal} 个）"


# ------------------------------------------------------------------ 2. 手算过答案的程序
def regs(name: str, sim: rvsim.Sim, **want: int) -> None:
    for r, v in want.items():
        got = sim.x[rvsim.REG_INDEX[r]]
        check(got == v & rvsim.MASK, f"{name}：{r} = {got:08x}，应为 {v & rvsim.MASK:08x}")


def semantics() -> None:
    regs("x0", run("li t0, 5\n addi x0, t0, 7\n mv a0, x0\n ebreak"), zero=0, a0=0)
    regs("RV32M", run("""
        li a0, -7
        li a1, 2
        div a2, a0, a1
        rem a3, a0, a1
        div a5, a0, x0
        remu a6, a0, x0
        lui t0, 0x80000
        li t1, -1
        div s0, t0, t1
        rem s1, t0, t1
        mulh s2, a0, a1
        mulhu s3, a0, a1
        mulhsu s4, a0, a1
        ebreak""", isa="rv32im"),
         a2=-3, a3=-1, a5=-1, a6=-7, s0=0x80000000, s1=0, s2=-1, s3=1, s4=-1)
    regs("压缩指令", run("""
        .option rvc
        c.li a0, 10
        c.addi a0, -3
        c.jal 1f                  # 返回地址是 pc + 2
        c.li a1, 1
        c.ebreak
1:      c.mv a2, ra
        c.jr ra""", isa="rv32ic"), a0=7, a1=1, a2=6)
    end = "li t0, 0x100000\n li t1, 0x5555\n sw t1, 0(t0)\n"
    regs("原子指令", run("""
        la s0, x
        lr.w a0, (s0)
        li t0, 9
        sc.w a1, t0, (s0)         # 成功
        sc.w a2, t0, (s0)         # 预约已经用掉
        amomaxu.w a3, s0, (s0)
        lw a4, 0(s0)              # 内存里现在是 x 的地址：它前面有 12 条指令
""" + end + " .data\nx: .word 5", "platform"), a0=5, a1=0, a2=1, a3=9, a4=0x80000000 + 4 * 12)
    sim = run("""
        la t0, handler
        csrw mtvec, t0
        li a0, 0
        ecall                     # 11
        addi a0, a0, 100
        .word 0xffffffff          # 2
        la t0, user
        csrw mepc, t0
        li t0, 0x1800
        csrc mstatus, t0
        mret
user:   csrr a1, mstatus          # 用户态读不到：2
        ecall                     # 8
        addi a0, a0, 1000
        j stop
handler:
        csrr t1, mcause
        add a0, a0, t1
        csrr t2, mepc
        addi t2, t2, 4
        csrw mepc, t2
        mret
stop:   """ + end, "platform")
    regs("异常", sim, a0=11 + 100 + 2 + 2 + 8 + 1000, a1=0)
    check(sim.dev.exit_code == 0 and sim.priv == rvsim.USER, "异常：最后应当停在用户态，代码 0")
    regs("中断", run("""
        la t0, handler
        csrw mtvec, t0
        la s0, log
        li t0, 0x02004000         # mtimecmp = 60
        sw zero, 4(t0)
        li t1, 60
        sw t1, 0(t0)
        li t0, 0x0c000000         # PLIC：10 号源，优先级 1
        li t1, 1
        sw t1, 40(t0)
        li t0, 0x0c002000
        li t1, 1 << 10
        sw t1, 0(t0)
        li t0, 0x10000000         # 串口：打开“发送空”中断
        li t1, 2
        sb t1, 1(t0)
        li t0, 0x02000000         # 软件中断
        li t1, 1
        sw t1, 0(t0)
        li t0, 0x888
        csrw mie, t0
1:      csrr t1, mip              # 等三个都到
        bne t1, t0, 1b
        csrsi mstatus, 8
        nop
        la a3, log
        lw a0, 0(a3)              # 先外部 11，再软件 3，再定时器 7
        lw a1, 4(a3)
        lw a2, 8(a3)
""" + end + """
        .align 2
handler:
        csrr t1, mcause
        sw t1, 0(s0)
        addi s0, s0, 4
        andi t1, t1, 15
        li t2, 1
        sll t2, t2, t1
        csrc mie, t2              # 这一种以后不再响应
        mret
        .data
log:    .zero 16""", "platform"), a0=0x8000000B, a1=0x80000003, a2=0x80000007)
    sim = run("li t0, 0x10000000\n li t1, 'O'\n sb t1, 0(t0)\n li t1, 'K'\n sb t1, 0(t0)\n"
              "lbu a0, 5(t0)\n ebreak")
    check(bytes(sim.uart) == b"OK" and sim.x[10] == 0x60,
          f"串口：{bytes(sim.uart)!r}，状态 {sim.x[10]:x}")
    for text, kw, says in [("ecall", {}, "ecall"), ("mul a0, a0, a0", {}, "非法指令"),
                           ("lw a0, 2(x0)", {}, "未对齐"),
                           (".insn 2, 0x0001", {}, "非法指令"),
                           ("li a0, 0x50000000\n sw a0, 0(a0)", {}, "写访问错误"),
                           ("csrr a0, mcycle", {"isa": "rv32im"}, "非法指令"),
                           ("j 0x10000", {}, "取指访问错误"),
                           ("wfi", {"map": "platform"}, "wfi"),
                           ("unimp", {"map": "platform"}, "死循环")]:
        try:
            run(text, **kw)
            check(False, f"{text}：应当停下报错")
        except rvsim.SimError as e:
            check(says in str(e), f"{text}：报错是“{e}”，里面没有“{says}”")
    for bad in ("rv64i", "rv32iq", "rv32i_zbb"):
        try:
            rvsim.Sim(isa=bad)
            check(False, f"--isa {bad} 应当拒绝")
        except ValueError:
            check(True, "")


# ------------------------------------------------------------------ 3. 命令行
def command_line() -> None:
    with tempfile.TemporaryDirectory() as tmp:
        f = Path(tmp) / "p.hex"

        def cli(text: str, *args: str, map: str = "small") -> tuple[int, str]:
            base = 0x8000_0000 if map == "platform" else 0
            f.write_text("".join(f"{w:08x}\n" for w in rvasm.assemble(text, base).words))
            p = subprocess.run([sys.executable, "-B", str(ROOT / "tools/rvsim.py"), str(f), "--map",
                                map, *args], capture_output=True, text=True)
            return p.returncode, p.stdout + p.stderr

        cases = [((), 0, "停机：ebreak"),
                 (("--expect", "a0=5,x11=-1"), 0, "PASS  a0=5,x11=-1"),
                 (("--expect", "a0=6"), 1, "FAIL  a0 = 0x00000005（5），应为 0x00000006（6）"),
                 (("--regs",), 0, "x10 a0   00000005"),
                 (("--trace",), 0,
                  "     1  00000000  00500513  addi a0, zero, 5             a0 = 00000005\n"
                  "     2  00000004  "),
                 (("--mem", "0:2"), 0, "mem[00000004] = fff00593"),
                 (("--max", "1"), 3, "没有停机")]
        for args, code, says in cases:
            got, out = cli("li a0, 5\n li a1, -1\n ebreak", *args)
            check(got == code and says in out, f"命令行 {args}：退出码 {got}（应为 {code}），输出 {out!r}")
        got, out = cli("li t0, 0x100000\n li t1, 7 << 16 | 0x3333\n sw t1, 0(t0)", map="platform")
        check(got == 7 and "代码 7" in out, f"关机口：退出码 {got}，{out!r}")
        got, out = cli(".word 0", "--quiet")
        check(got == 2 and "非法指令" in out, f"出错：退出码 {got}，{out!r}")
        f.write_text("@2\n00500513\n@4\n00100073\n")                          # 跳着放：中间补 0
        check(rvsim.read_hex(f) == [0, 0, 0x500513, 0, 0x100073], f"read_hex：{rvsim.read_hex(f)}")


def main() -> int:
    round_trip()
    note = against_objdump()
    semantics()
    command_line()
    for f in failures[:20]:
        print("FAIL ", f)
    print(f"FAIL  rvsim：{checks} 项检查，{len(failures)} 项不对" if failures
          else f"PASS  rvsim：{checks} 项检查{note}")
    return bool(failures)


if __name__ == "__main__":
    sys.exit(main())

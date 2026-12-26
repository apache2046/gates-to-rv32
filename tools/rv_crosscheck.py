#!/usr/bin/env python3
"""rv_crosscheck —— 拿 RISC-V 官方的 Sail 模型，核对课程自己写的模拟器。

    python3 tools/rv_sail.py --install           先装 Sail（只要一次）
    python3 tools/rv_crosscheck.py               每种配置 50 个随机程序，两边各跑一遍，逐条比较
      --count N  --seed S  --len L               程序的个数、起始种子、长度
      --only 名字,…                              只跑几种配置（见下面的 CONFIGS）
      --keep                                     留下全部文件（build/crosscheck-进程号/）
    python3 tools/rv_crosscheck.py --mutate      反过来检验这套比较：故意改错 iss 的源代码，看抓不抓得住

比什么：每条指令的地址、机器码、写了哪个寄存器、写了什么、写了内存的哪里、异常和中断的编号；最后再比数据区的内容。
CSR 的内容不单独比，但随机程序和它的 handler 不断地读它们，读出来的值都在比较之内。
两类程序：
  * 中断由程序自己引起的（写 msip，或者把 mtimecmp 写成 0），或者没有中断的：C++ 模拟器和 Sail 各跑各的，两份记录必须
    逐行相同。中断在哪条指令之前进来、先进来哪一种，由两边各自决定。
  * 定时器到点引起中断的：两边的时钟走法不同，所以让 C++ 版和 Python 版跟着 Sail 的记录走，像核对 RTL 那样。
"""
from __future__ import annotations

import argparse
import contextlib
import io
import os
import shutil
import subprocess
import sys
import time
from collections import Counter
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "tools"))
import rv_sail  # noqa: E402
import rvcheck  # noqa: E402
import rvgen  # noqa: E402

ISS_DIR = ROOT / "iss"
OUT = ROOT / "build" / f"crosscheck-{os.getpid()}"               # 每次运行用自己的目录：几个同时跑也不会互相删文件
JOBS = 4
CONFIGS = {
    "全部指令，有异常": dict(),
    "压缩指令多": dict(compress=1.0, near=0.6),
    "乘除法多": dict(mix={"muldiv": 40}),
    "原子指令多": dict(mix={"amo": 25, "lrsc": 20}, hot=0.7),
    "CSR 和异常多": dict(mix={"csr": 40, "illegal": 10, "misaligned": 8, "fault": 4, "ecall": 8,
                          "ebreak": 3}),
    "自己引起的中断": dict(self_irq=True, mix={"soft": 4}),
    "定时器中断": dict(irq=150, mix={"wfi": 5, "ecall": 3, "csr": 12}),
    "跳得很远，地址绕回来": dict(wide=True),
}


def show_diff(name: str, a: list[str], b: list[str]) -> str:
    """两份记录第一处不同的地方。"""
    i = next((i for i, (x, y) in enumerate(zip(a, b)) if x != y), min(len(a), len(b)))
    text = [f"{name}：第 {i + 1} 条不同（iss {len(a)} 条，Sail {len(b)} 条）"]
    text += [f"    一致  {rvcheck.describe(t)}" for t in a[max(0, i - 3):i]]
    text += [f"    iss   {rvcheck.describe(a[i]) if i < len(a) else '（没有了）'}",
             f"    Sail  {rvcheck.describe(b[i]) if i < len(b) else '（没有了）'}"]
    return "\n".join(text)


class Program:
    """一个随机程序，和 Sail 跑它的结果。"""

    def __init__(self, config: str, seed: int, length: int):
        self.k = rvgen.Knobs(length=length, map="platform", dummy_sc=True, **CONFIGS[config])
        self.name, self.irq = f"{config}，种子 {seed}", self.k.irq > 0
        stem = OUT / f"{list(CONFIGS).index(config)}-{seed}"
        img = rvgen.assemble(rvgen.generate(seed, self.k), self.k)
        self.hex, self.data = stem.with_suffix(".hex"), img.symbols["data"]
        self.hex.write_text("".join(f"{w:08x}\n" for w in img.words))
        elf, trace = stem.with_suffix(".elf"), stem.with_suffix(".sail")
        self.lines = stem.with_suffix(".lines")
        rv_sail.write_elf(elf, img.data)
        rv_sail.run(elf, img.symbols["stop"], trace)
        self.want = rv_sail.retire_lines(trace)
        self.lines.write_text("".join(t + "\n" for t in self.want))
        final = bytearray(img.data)                      # 按 Sail 的记录，最后内存里应当是什么
        for t in self.want:
            _, _, _, _, addr, mask, wdata, *_ = t.split()
            at, n = int(addr, 16) - rv_sail.BASE, int(mask, 16).bit_length()
            if n and 0 <= at < len(final):
                final[at:at + n] = int(wdata, 16).to_bytes(n, "little")
        at = self.data - rv_sail.BASE
        self.memory = [int.from_bytes(final[i:i + 4], "little")
                       for i in range(at, at + self.k.data, 4)]
        trace.unlink()

    def check(self, build: Path, tag: str = "iss") -> str:
        """用 build/ 里的模拟器核对；返回不同之处，没有就是空串。

        tag 决定记录写进哪个文件。几个模拟器同时跑同一个程序时必须各写各的，不然会读到别人写了一半的记录。
        """
        if self.irq:
            p = subprocess.run([str(build / "test_lockstep"), "follow", str(self.hex),
                                str(self.lines)],
                               capture_output=True, text=True, stdin=subprocess.DEVNULL)
            return "" if p.returncode == 0 else f"{self.name}：{p.stdout[-600:]}{p.stderr[-300:]}"
        mine = self.hex.with_suffix("." + tag)
        p = subprocess.run([str(build / "iss"), "--ram", "1M", "--max", "2000000", "--lines",
                            str(mine), "--quiet", "--mem",
                            f"{self.data:#x}:{len(self.memory)}", str(self.hex)],
                           capture_output=True, text=True, stdin=subprocess.DEVNULL)
        got = mine.read_text().splitlines() if mine.exists() else []
        mine.unlink(missing_ok=True)
        if got != self.want:
            return show_diff(self.name, got, self.want)
        if [int(t.split()[-1], 16) for t in p.stdout.splitlines()] != self.memory:
            return f"{self.name}：指令全都一致，但是最后数据区的内容不同"
        return ""

    def check_python(self) -> str:
        said = io.StringIO()
        with contextlib.redirect_stdout(said):
            code = rvcheck.main([str(self.hex), "--trace", str(self.lines), "--map", "platform",
                                 "--name", self.name, "--quiet"])
        return said.getvalue() if code else ""


def compare(a) -> int:
    names = a.only.split(",") if a.only else list(CONFIGS)
    build = ISS_DIR / "build"
    total, kinds, bad, t0 = 0, Counter(), [], time.time()
    for config in names:
        with ThreadPoolExecutor(JOBS) as pool:
            programs = list(pool.map(lambda s: Program(config, s, a.len),
                                     range(a.seed, a.seed + a.count)))
            results = list(pool.map(lambda p: p.check(build), programs))
        n, marks = sum(len(p.want) for p in programs), Counter(w for p in programs for t in p.want
                                                               for w in t.split()[7:])
        wrong = [r for r in results if r]
        if programs[0].irq or a.python:
            wrong += [r for r in map(Program.check_python, programs) if r]
        total, kinds, bad = total + n, kinds + marks, bad + wrong
        traps = sum(v for w, v in marks.items() if w[0] == "T")
        irqs = sum(v for w, v in marks.items() if w[0] == "I")
        print(f"  {'FAIL' if wrong else 'PASS'}  {config}：{len(programs)} 个程序，{n} 条指令，"
              f"异常 {traps} 次，中断 {irqs} 次", flush=True)
        for r in wrong[:3]:
            print("    " + r.replace("\n", "\n    "))
    seen = "、".join(f"{'异常' if w[0] == 'T' else '中断'} {int(w[1:], 16)}：{v}" for w,
                    v in sorted(kinds.items()) if len(w) > 1)
    print(f"  各种异常和中断的次数：{seen}")
    print(f"{'FAIL' if bad else 'PASS'}  与 Sail {rv_sail.VERSION} 逐条比较："
          f"{len(names) * a.count} 个程序，{total} 条指令，"
          f"{f'{len(bad)} 个程序里有不同' if bad else '没有不同'}（{time.time() - t0:.0f} 秒）")
    return bool(bad)


# 故意改错的地方：(文件, 原来的, 改成的, 说明)。每一处都要让某个随机程序和 Sail 对不上
MUTANTS = [
    ("hart.cpp", "case 2:  return int32_t(a) < int32_t(b);", "case 2:  return a < b;",
     "slt 当成无符号的"),
    ("hart.cpp", "alt ? uint32_t(int32_t(a) >> (b & 31))", "alt ? a >> (b & 31)", "sra 不带符号"),
    ("hart.cpp", "case 1:  return a << (b & 31);", "case 1:  return b & 32 ? 0 : a << (b & 31);",
     "移位量没有只取低 5 位"),
    ("hart.cpp", "uint64_t(sa * int64_t(b)) >> 32", "uint64_t(sa * sb) >> 32",
     "mulhsu 的第二个数当成有符号的"),
    ("hart.cpp", "case 6:  return b ? uint32_t(sa % sb) : a;",
     "case 6:  return b ? uint32_t(sa % sb) : 0;", "rem 除以 0 得 0"),
    ("hart.cpp", "case 4:  return b ? uint32_t(sa / sb) : ~0u;",
     "case 4:  return b ? a == 1u << 31 && b == ~0u ? 0 : uint32_t(sa / sb) : ~0u;",
     "0x80000000 / -1 得 0"),
    ("hart.cpp", "case 0x10: result = int32_t(m) < int32_t(b) ? m : b;",
     "case 0x10: result = m < b ? m : b;", "amomin 当成无符号的"),
    ("hart.cpp", "if (jump((a + imm_i(insn)) & ~1u)) set_rd(rd, link);",
     "if (jump(a + imm_i(insn))) set_rd(rd, link);", "jalr 没有清掉最低位"),
    ("hart.cpp", "set_rd(rd, f3 < 2 ? sext(v, 8 * size) : v);",
     "set_rd(rd, f3 < 1 ? sext(v, 8 * size) : v);", "lh 没有符号扩展"),
    ("hart.cpp", "bool ok = reserved && reserved_addr == addr;", "bool ok = reserved;",
     "sc 不看预约的地址"),
    ("hart.cpp", "reserved = false;                                        // 不管", "// 不管",
     "失败的 sc 留着预约"),
    ("hart.cpp",
     "raise(lr ? EXC_LOAD_MISALIGNED : EXC_STORE_MISALIGNED, addr);",
     "raise(EXC_LOAD_MISALIGNED, addr);", "不对齐的 amo 报成读的异常"),
    ("hart.cpp", "raise(EXC_BREAKPOINT, 0)", "raise(EXC_BREAKPOINT, pc)", "ebreak 的 mtval 不是 0"),
    ("hart.cpp", "return insn ? true : raise(EXC_ILLEGAL, low);",
     "return insn ? true : raise(EXC_ILLEGAL, 0);", "非法的压缩指令 mtval = 0"),
    ("hart.cpp", "if (!instret_written) minstret++;", "minstret++;", "写 minstret 的那条指令也让它加 1"),
    ("hart.cpp", "        r.next_pc = pc;\n    } else {",
     "        r.next_pc = pc;\n        minstret++;\n    } else {", "引发异常的指令也算退休"),
    ("hart.cpp", "op == 1 || rs1 != 0;", "true;", "csrrs 配 x0 也当成写"),
    ("hart.cpp", "case CSR_MTVEC:      mtvec = value & ~2u;",
     "case CSR_MTVEC:      mtvec = value & ~3u;", "mtvec 不支持向量模式"),
    ("hart.cpp", "case CSR_MEPC:       mepc = value & (cfg.c ? ~1u : ~3u);",
     "case CSR_MEPC:       mepc = value;", "mepc 的最低位写得进去"),
    ("hart.cpp", "case CSR_MCOUNTEREN: mcounteren = value & 7;",
     "case CSR_MCOUNTEREN: mcounteren = value;", "mcounteren 的高位写得进去"),
    ("hart.cpp", "if (bits(num, 9, 8) > priv) return false;", "", "用户态能读 M 态的 CSR"),
    ("hart.cpp", "(priv == PRIV_U && !(mcounteren >> (num & 3) & 1))", "false", "用户态总能读 instret"),
    ("hart.cpp", "| (mstatus & MSTATUS_MIE ? MSTATUS_MPIE : 0)", "| MSTATUS_MPIE",
     "进 trap 时 MPIE 总是 1"),
    ("hart.cpp", "            | (priv == PRIV_M ? MSTATUS_MPP : 0);", "            | MSTATUS_MPP;",
     "进 trap 时 MPP 总是 M"),
    ("hart.cpp", "(priv == PRIV_M ? MSTATUS_MPRV : 0)", "MSTATUS_MPRV", "mret 回 U 态没有清掉 MPRV"),
    ("hart.cpp", "| MSTATUS_MPIE\n                | (mstatus & MSTATUS_MPIE ? MSTATUS_MIE : 0)",
     "\n                | (mstatus & MSTATUS_MPIE ? MSTATUS_MIE : 0)",
     "mret 没有把 MPIE 置 1"),
    ("hart.cpp", "p & MIP_EXT ? IRQ_EXT : p & MIP_SOFT ? IRQ_SOFT : IRQ_TIMER;",
     "p & MIP_EXT ? IRQ_EXT : p & MIP_TIMER ? IRQ_TIMER : IRQ_SOFT;",
     "定时器中断先于软件中断"),
    ("hart.cpp", "if (p == 0 || (priv == PRIV_M && !(mstatus & MSTATUS_MIE))) return 0;",
     "if (p == 0 || !(mstatus & MSTATUS_MIE)) return 0;",
     "用户态也看 mstatus.MIE"),
    ("hart.cpp", "(cause & INTERRUPT) && (mtvec & 1)", "(mtvec & 1)", "向量模式下异常也按编号找入口"),
    ("hart.cpp", "(priv == PRIV_M || !(mstatus & MSTATUS_TW))", "true", "TW = 1 时用户态的 wfi 不引发异常"),
    ("hart.cpp", "op == 1 ? src : op == 2 ? old | src : old & ~src", "op == 1 ? src : old | src",
     "csrrc 当成 csrrs"),
    ("hart.cpp", "return set_rd(rd, pc + imm_u(insn));",
     "return set_rd(rd, r.next_pc + imm_u(insn));", "auipc 用了下一条指令的地址"),
    ("hart.cpp", "f3 < 6 ? int32_t(a) < int32_t(b) : a < b;", "int32_t(a) < int32_t(b);",
     "bltu、bgeu 当成有符号的"),
    ("hart.cpp", "else if (size == 2) std::memcpy(bus.at(addr), &value, 2);",
     "else if (size == 2) std::memcpy(bus.at(addr), &value, 4);",
     "sh 多写了两个字节（退休记录里看不出来）"),
    ("hart.cpp", "case 5:  return b ? a / b : ~0u; ", "case 5:  return b ? a / b : 0; ",
     "divu 除以 0 得 0"),
    ("hart.cpp", "case 3:  return uint64_t(a) * b >> 32;",
     "case 3:  return uint64_t(sa * sb) >> 32;", "mulhu 当成有符号的"),
    ("hart.cpp", "link = r.next_pc; ", "link = pc + 4; ", "压缩的跳转也把 pc + 4 当返回地址"),
    ("hart.cpp", "if (!bus.in_ram(pc, 2)) return raise(EXC_FETCH_FAULT, pc);",
     "if (!bus.in_ram(pc, 2)) return raise(EXC_FETCH_FAULT, 0);",
     "取指访问错误的 mtval = 0"),
    ("hart.cpp", "return (num & 31) >= 3 && (group == 0xb00 || group == 0xb80 || group == 0x320);",
     "return true;", "不存在的 CSR 读出 0"),
    ("hart.cpp", "(writes && num >> 10 == 3)", "false", "写只读的 CSR 不引发异常"),
    ("rvc.cpp", "bits(c, 5, 5) << 3\n                           | bits(c, 6, 6) << 2;",
     "bits(c, 6, 6) << 3\n                           | bits(c, 5, 5) << 2;",
     "c.addi4spn 的两位立即数放反"),
    ("rvc.cpp", 'is("c.jal", "j", enc_jal(1, imm))', 'is("c.jal", "j", enc_jal(5, imm))',
     "c.jal 的返回地址写进 x5"),
    ("rvc.cpp", 'return bit12 ? 0 : is("c.slli"', 'return is("c.slli"', "c.slli 接受 RV64 才有的移位量"),
    ("rvc.cpp", 'return rd ? is("c.lwsp", "d, i(s)", enc_i(OP_LOAD, rd, 2, 2, imm)) : 0;',
     'return is("c.lwsp", "d, i(s)", enc_i(OP_LOAD, rd, 2, 2, imm));',
     "c.lwsp 的 rd 是 x0 时没有当作非法"),
    ("rvc.cpp", "const uint32_t imm = sext(bit12 << 9 |", "const uint32_t imm = (bit12 << 9 |",
     "c.addi16sp 的立即数没有符号扩展"),
    ("rvc.cpp", "bits(c, 6, 6) << 7 | bits(c, 7, 7) << 6",
     "bits(c, 7, 7) << 7 | bits(c, 6, 6) << 6", "c.j 立即数的第 6、7 位接反"),
    # 下面四处，平常的随机程序抓不住：它们的分支都跳得很近，jal 从不往回跳
    ("rv32.h", "i >> 31 << 12 | bits(i, 7, 7) << 11", "i >> 31 << 12 | bits(i, 31, 31) << 11",
     "分支立即数的第 11 位接成了符号位"),
    ("rv32.h", " | bits(i, 20, 20) << 11", "", "jal 立即数漏了第 11 位"),
    ("rv32.h", "bits(i, 19, 12) << 12 | ", "", "jal 立即数漏了第 12 – 19 位"),
    ("rv32.h", "bits(i, 30, 21) << 1, 21)", "bits(i, 30, 21) << 1, 32)", "jal 立即数没有符号扩展"),
]


CONTROL = ("hart.cpp", "", "", "没有改动")               # 对照组：什么也没改，不应当被抓住


def mutate(a) -> int:
    for file, old, new, what in MUTANTS:                 # 源代码改过以后，这里的片段可能对不上了：先查一遍，别跑到一半才发现
        if (ISS_DIR / file).read_text(encoding="utf-8").count(old) != 1:
            print(f"FAIL  {file} 里应当恰好有一处（{what}）：\n{old}")
            return 1
    programs = []
    with ThreadPoolExecutor(JOBS) as pool:
        for config in CONFIGS:
            programs += list(pool.map(lambda s: Program(config, s, a.len),
                                      range(a.seed, a.seed + max(a.count // 5, 4))))
    total = sum(len(p.want) for p in programs)
    print(f"用 {len(programs)} 个随机程序、{total} 条指令检验 {len(MUTANTS)} 处故意的错误", flush=True)

    def one(item) -> tuple[str, int]:
        i, (file, old, new, what) = item
        d = OUT / f"mutant{i}"
        shutil.rmtree(d, ignore_errors=True)
        shutil.copytree(ISS_DIR, d, ignore=shutil.ignore_patterns("build"))
        (d / file).write_text((d / file).read_text(encoding="utf-8").replace(old, new),
                              encoding="utf-8")
        p = subprocess.run(["make", "-s", "CXXFLAGS=-O1", "all", "build/test_lockstep"], cwd=d,
                           capture_output=True, text=True)
        if p.returncode:
            sys.exit(f"FAIL  改错之后编译不过（{what}）：\n{p.stderr[-800:]}")
        caught = next((k for k, prog in enumerate(programs, 1)
                       if prog.check(d / "build", f"m{i}")), 0)
        shutil.rmtree(d)
        return what, caught

    # 每 9 个错误的版本里混进一个没有改动的，和它们同时跑。它要是也被“抓住”，毛病就出在检验的办法上
    items = [m for i, m in enumerate(MUTANTS) for m in ([CONTROL, m] if i % 9 == 0 else [m])]
    with ThreadPoolExecutor(JOBS) as pool:
        results = list(pool.map(one, enumerate(items)))
    for what, caught in results:
        print(f"  {f'第 {caught:2d} 个程序抓住' if caught else '没有抓住      '}  {what}")
    controls = [caught for what, caught in results if what == CONTROL[3]]
    missed = sum(not caught for what, caught in results if what != CONTROL[3])
    if any(controls):
        print(f"FAIL  {len(controls)} 份没有改动的模拟器，有 {sum(map(bool, controls))} 份也被“抓住”："
              "检验的办法有毛病，上面的结果都不算数")
        return 1
    print(f"{'FAIL' if missed else 'PASS'}  故意改错 {len(MUTANTS)} 处，抓住 {len(MUTANTS) - missed} 处；"
          f"没有改动的 {len(controls)} 份，一份也没有误报")
    return bool(missed)


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description=__doc__, usage=argparse.SUPPRESS,
                                 formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--count", type=int, default=50)
    ap.add_argument("--seed", type=int, default=1)
    ap.add_argument("--len", type=int, default=500)
    ap.add_argument("--only", default="")
    ap.add_argument("--python", action="store_true", help="没有中断的程序也用 Python 版再核对一遍")
    ap.add_argument("--keep", action="store_true")
    ap.add_argument("--mutate", action="store_true")
    a = ap.parse_args(argv)
    if rv_sail.simulator() is None:
        print("跳过  没有安装 Sail（python3 tools/rv_sail.py --install）")
        return 0
    if not (ISS_DIR / "build/test_lockstep").exists():                    # 没有编译过就先编译，几秒钟
        subprocess.run(["make", "-s", "-C", str(ISS_DIR), "all", "build/test_lockstep"], stdout=subprocess.DEVNULL)
    if not (ISS_DIR / "build/test_lockstep").exists():
        print("FAIL  先编译模拟器：make -C iss check")
        return 1
    OUT.mkdir(parents=True, exist_ok=True)
    try:
        return mutate(a) if a.mutate else compare(a)
    finally:
        if not a.keep:
            shutil.rmtree(OUT, ignore_errors=True)


if __name__ == "__main__":
    sys.exit(main())

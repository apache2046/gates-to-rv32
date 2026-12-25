"""故意把参考答案改错一处，看哪一种检查抓得住：每一步的小检查、41 个官方测试、随机程序逐条对照。

    python3 mutants.py            打印一张表
    python3 mutants.py --json     给画图脚本用
"""
from __future__ import annotations

import json
import sys

from check import HERE, Build, SimError, check_step, official_tests, rvsim
from lockstep import compare, program

# (第几步, 原来的, 改成的, 说明)
MUTANTS = [
    (1, "bits(insn, 7, 7) << 11", "bits(insn, 31, 31) << 11", "B 型立即数的第 11 位接成了符号位"),
    (1, "| bits(insn, 20, 20) << 11 ", "", "J 型立即数漏了第 11 位"),
    (2, "    if rd != 0:\n        cpu.x[rd]", "    if True:\n        cpu.x[rd]", "写 x0 生效了"),
    (2, "int(signed(a) < signed(b))", "int(a < b)", "slt 按无符号数比较"),
    (2, "signed(a) >> (b & 31) if alt", "a >> (b & 31) if alt", "sra 高位补 0"),
    (2, "a << (b & 31) ", "(a << b if b < 32 else 0) ", "左移没有只看低 5 位"),
    (2, "alt = funct3 == 5 and bits(insn, 30, 30)", "alt = bits(insn, 30, 30)", "addi 也拿第 30 位当开关"),
    (2, "cpu.pc + imm_u(insn)", "cpu.pc + 4 + imm_u(insn)", "auipc 从下一条的地址算起"),
    (3, "    else:\n        yes = a < b", "    else:\n        yes = signed(a) < signed(b)", "bltu、bgeu 按有符号数比较"),
    (3, "& ~1    #", "    #", "jalr 的目标没有清最低位"),
    (3, "    target = (cpu.x[rs1] + imm_i(insn)) & ~1    # 先算目标，再写 rd：两者可能是同一个寄存器\n    set_reg(cpu, rd, cpu.pc + 4)\n",
     "    set_reg(cpu, rd, cpu.pc + 4)\n    target = (cpu.x[rs1] + imm_i(insn)) & ~1\n", "jalr 先写 rd，再算目标"),
    (4, "    if funct3 < 4:\n", "    if funct3 in (1, 2):\n", "lb 高位补 0"),
    (4, "    if funct3 < 4:\n", "    if funct3 != 4:\n", "lhu 做了符号扩展"),
    (4, "store(cpu, addr, 1 << funct3, cpu.x[rs2])", "store(cpu, addr, 1 << funct3 if addr % 4 else 4, cpu.x[rs2])", "sb、sh 在字的开头写了 4 个字节"),
    (4, "(cpu.x[rs1] + imm_i(insn)) & MASK", "cpu.x[rs1] + imm_i(insn)", "取数的地址没有截成 32 位"),
    (4, "    if addr % size != 0:\n", "    if False:\n", "不对齐的地址照样读写"),
    (5, "return funct7 == 0 or funct7 == 0b0100000 and funct3 in (0, 5)", "return True", "把 mul 当成 add 执行"),
    (5, "return funct3 not in (2, 3)", "return True", "不存在的分支也照跳"),
]
RANDOM = 12                      # 每个错误最多用这么多个随机程序去试


def judge(build: Build, step: int) -> list[str]:
    """三种检查各自的结论：空串表示没有发现。"""
    small = "发现" if check_step(step, build, loud=False) else ""
    failed = 0
    for f in TESTS:
        try:
            failed += build.m.run_test(TESTS[f]) != 0
        except SimError:
            failed += 1
    official = f"{failed} 个没过" if failed else ""
    lock = ""
    for k, words in enumerate(PROGRAMS, 1):
        if compare(build.m, words)[1]:
            lock = f"第 {k} 个程序"
            break
    return [small, official, lock]


TESTS = {f.stem: rvsim.read_hex(f) for f in official_tests()}
PROGRAMS = [program(s) for s in range(1, RANDOM + 1)]


def main() -> int:
    good = judge(Build(HERE / "sol"), 6)
    if any(good):
        print(f"FAIL  没有改错的版本也被判为有错：{good}")
        return 1
    rows = [[what, *judge(Build(HERE / "sol", edit=(step, old, new)), step)] for step, old, new, what in MUTANTS]
    if "--json" in sys.argv:
        print(json.dumps(rows, ensure_ascii=False))
        return 0
    for what, *seen in rows:
        print(f"  小检查 {'✓' if seen[0] else '·'}   官方测试 {'✓' if seen[1] else '·'}   随机程序 {'✓' if seen[2] else '·'}   {what}")
    n = [sum(bool(r[k]) for r in rows) for k in (1, 2, 3)]
    print(f"{'PASS' if n[0] == len(rows) else 'FAIL'}  改错 {len(rows)} 处：小检查抓住 {n[0]} 处，41 个官方测试 {n[1]} 处，{RANDOM} 个随机程序 {n[2]} 处")
    return n[0] != len(rows)


if __name__ == "__main__":
    sys.exit(main())

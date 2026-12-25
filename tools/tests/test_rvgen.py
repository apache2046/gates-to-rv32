#!/usr/bin/env python3
"""rvgen.py 和 rvcover.py 的测试：python3 -B tools/tests/test_rvgen.py

  1. 同一个种子、同样的旋钮，两次生成的程序一字不差；默认旋钮的程序和写书时的完全相同
  2. 十六种配置各生成几个程序：都能停机；C++ 模拟器和 Python 模拟器的退休记录逐行相同
  3. 覆盖：一批程序里，rvcover 列出的每一种情形、每一种指令都出现过；--wide 的三类也是
  4. 旋钮真的起作用：调大某个旋钮，对应的情形就变多
  5. rvcover 数得对：手写的小程序，次数是数得出来的
  6. 自检：故意改错 Python 模拟器的一条指令，第 2 项的比较能发现
没有编译过 iss 时跳过和它的比较。
"""
from __future__ import annotations

import hashlib
import subprocess
import sys
import tempfile
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "tools"))
import rvasm  # noqa: E402
import rvcover  # noqa: E402
import rvgen  # noqa: E402
import rvsim  # noqa: E402

ISS = ROOT / "iss/build/iss"
FULL = dict(map="platform")
CONFIGS = [dict(), dict(isa="rv32im"), dict(isa="rv32imc", compress=1.0),
           dict(isa="rv32i_zicsr", traps=True), dict(FULL), dict(FULL, irq=200, plic=True),
           dict(FULL, isa="rv32i_zicsr", irq=300), dict(FULL, isa="rv32imu_zicsr_zicntr"),
           dict(FULL, data=65536, hot=0.6, near=0.8), dict(data=32768, mix={"window": 10}),
           dict(wide=True), dict(wide=True, isa="rv32imc", compress=1.0),
           dict(wide=True, data=40960), dict(wide=True, isa="rv32imc", compress=0.0),
           dict(FULL, wide=True, irq=200), dict(FULL, wide=True, isa="rv32im_zicsr")]
# 默认旋钮生成的程序一个字也不能变：好几章引用了在它们上面数出来的数字。每种旋钮取种子 1 – 20，机器码的 sha256
PINNED = [(dict(), "e0a3cbbf8665ea3b"), (dict(x0=0.1), "6e12155cf0f9937f"),
          (dict(isa="rv32i_zicsr", inject=37), "bd205617a12d33d9"),
          (dict(isa="rv32imc", compress=1.0), "f8e1af19dfe6e2ef"),
          (dict(FULL, irq=200, plic=True), "ec10638e36193b21")]
checks = 0
failures: list[str] = []


def check(ok: bool, what: str) -> None:
    global checks
    checks += 1
    if not ok:
        failures.append(what)


def words(seed: int, **change) -> list[int]:
    k = rvgen.Knobs(**change)
    return rvgen.assemble(rvgen.generate(seed, k), k).words


def lines(program: list[int], change: dict) -> list[str]:
    sim, out = rvsim.Sim(change.get("map", "small"), change.get("isa") or None), []
    sim.load_words(program)
    sim.run(500_000, lambda r: out.append(r.line()))
    check(sim.done, f"{change}：程序没有停机")
    return out


def both_simulators(seeds: range, configs: list[dict]) -> int:
    """返回两个模拟器不一致的程序有几个。"""
    differ = 0
    with tempfile.TemporaryDirectory() as tmp:
        for change in configs:
            for seed in seeds:
                program = words(seed, length=400, **change)
                mine = lines(program, change)
                if not ISS.exists():
                    continue
                f, out = Path(tmp) / "p.hex", Path(tmp) / "p.lines"
                f.write_text("".join(f"{w:08x}\n" for w in program))
                isa = ["--isa", change["isa"]] if "isa" in change else []
                p = subprocess.run([str(ISS), "--map", change.get("map", "small"), *isa, "--lines",
                                    str(out), "--max", "500000", str(f)],
                                   stdin=subprocess.DEVNULL, capture_output=True, text=True)
                differ += p.returncode != 0 or out.read_text().splitlines() != mine
    return differ


def coverage() -> None:
    batch = [words(s, length=1000, irq=200, plic=True, **FULL) for s in range(1, 17)]
    missing = [n for n,
               v in rvcover.count(batch, "basic,m,a,c,sys", map="platform").items() if v == 0]
    check(missing == ["异常：取指地址未对齐"], f"有压缩指令的一批程序里没有出现：{missing}")          # 有 C 时不可能出现
    missing = [n for n, v in rvcover.count_insns(batch, map="platform").items() if v == 0]
    check(not missing, f"这些指令一次也没有执行：{missing}")
    plain = [words(s, length=1000, isa="rv32imau_zicsr_zifencei_zicntr", **FULL)
             for s in range(1, 9)]
    isa = dict(map="platform", isa="rv32imau_zicsr_zifencei_zicntr")
    check(rvcover.count(plain, "sys", **isa)["异常：取指地址未对齐"] > 0, "没有压缩指令时，应当出现取指地址未对齐的异常")
    programs = [words(s, length=1000, x0=0.1) for s in range(1, 9)]
    missing = [n for n, v in rvcover.count_pipe(programs).items() if v == 0]
    check(not missing, f"流水线的这些情形没有出现：{missing}")


def pinned() -> None:
    for change, want in PINNED:
        h = hashlib.sha256()
        for seed in range(1, 21):
            h.update(b"".join(w.to_bytes(4, "little") for w in words(seed, **change)))
        check(h.hexdigest()[:16] == want, f"{change}：同一个种子生成的程序和从前不同了（{h.hexdigest()[:16]}）")


def wide() -> None:
    """--wide：往回跳的 jal、贴着上限的距离、绕回来的地址。"""
    plain = [words(s) for s in range(1, 21)]
    c = rvcover.count(plain, "wide")
    check(not any(c.values()), f"平常的程序里本来没有这些情形；有了的话，说明文字要改：{c}")
    for isa, change in (("rv32i", {}), ("rv32imc", {}), ("rv32imacu_zicsr_zifencei_zicntr", FULL)):
        run = dict(change, isa=isa)
        batch = [words(s, wide=True, **run) for s in range(1, 21)]
        check(max(map(len, batch)) * 4 <= 32768, f"{isa}：--wide 的程序太长了")
        missing = [n for n, v in rvcover.count(batch, "wide,widec" if "c" in isa[5:].split("_")[0]
                                               else "wide", **run).items() if v == 0]
        check(not missing, f"{isa} 加上 --wide，还是没有出现：{missing}")
        ways = {"基址接近 2^32": 0, "基址很小": 0}
        for s in (s for p in batch for s in rvcover.steps(p, **run)):
            if s.name in rvsim.LOADS + rvsim.STORES:
                ways["基址接近 2^32"] += s.a + s.i.imm > rvsim.MASK
                ways["基址很小"] += s.a + s.i.imm < 0
        want = ways if change else ["基址接近 2^32"]             # 小地图的 RAM 到不了地址的最高处
        check(all(ways[n] for n in want), f"{isa}：绕回来的方向不全：{ways}")
    # 数据区很大、程序很长的时候：空白放不下就缩短，照样要能放进 RAM、能停机
    for change in (dict(data=57344), dict(length=3000, data=32768), dict(length=9000),
                   dict(length=400, isa="rv32imc", mix={"far": 500})):
        program = words(2, wide=True, **change)
        check(len(program) * 4 <= 65536, f"{change}：程序有 {len(program) * 4} 字节，RAM 放不下")
        lines(program, change)


def knobs() -> None:
    def share(event: str, groups: str = "basic", **change) -> float:
        change = dict(length=1500, **change)
        run = {n: change[n] for n in ("map", "isa") if n in change}
        c = rvcover.count([words(s, **change) for s in range(1, 5)], groups + ",basic", **run)
        return c[event] / c["执行的指令总数"]

    more = [("--near", "下一条指令就读刚写的寄存器", "basic", dict(near=0.0), dict(near=1.0, dist=1)),
            ("--hot", "存数后下一条指令从同一地址取数", "basic", dict(hot=0.0, mix={"load": 40, "store": 40}),
             dict(hot=1.0, mix={"load": 40, "store": 40})),
            ("--x0", "目的寄存器是 x0（写入应被丢弃）", "basic", dict(x0=0.0), dict(x0=0.3)),
            ("--compress", "16 位指令", "c", dict(isa="rv32imc", compress=0.1),
             dict(isa="rv32imc", compress=1.0)),
            ("--mix muldiv", "两条乘除法紧挨着", "m", dict(isa="rv32im"),
             dict(isa="rv32im", mix={"muldiv": 100})),
            ("--mix ecall", "U 态执行的指令", "sys", dict(FULL, mix={"ecall": 0}),
             dict(FULL, mix={"ecall": 5}))]
    for name, event, group, low, high in more:
        a, b = share(event, group, **low), share(event, group, **high)
        check(b > 1.5 * a and b > 0.005, f"{name}：“{event}”从 {a:.2%} 到 {b:.2%}，没有明显变多")
    check(share("16 位指令", "c", isa="rv32imc", compress=0.0) == 0, "--compress 0 时不应当有 16 位指令")
    quiet = [words(s, length=1000, traps=False, **FULL) for s in range(1, 5)]
    c = rvcover.count(quiet, "sys", map="platform")
    check(not any(v for n, v in c.items() if n.startswith(("异常", "中断"))), f"--no-traps 的程序里有异常：{c}")
    for bad in (dict(mix={"nothing": 1}), dict(data=100)):
        try:
            words(1, **bad)
            check(False, f"{bad} 应当拒绝")
        except ValueError:
            check(True, "")


def exact_counts() -> None:
    program = rvasm.assemble("""
        li s0, 0x100
        li a0, 0x80000000
        li a1, -1
        div a2, a0, a1              # 放不下的商
        div a3, a0, x0              # 除以 0
        rem a4, a0, x0              # 除以 0
        sb a1, 3(s0)                # 高位字节
        lb a5, 3(s0)                # 存了马上取；负数
        add a6, a5, a5              # 取了马上用
        slli a6, a6, 31
        li s1, 3
1:      addi s1, s1, -1
        bnez s1, 1b                 # 往回跳两次，再有一次不成立
        beqz x0, 2f                 # 往前跳
        nop
2:      la t0, 3f + 1
        jalr t0, 0(t0)              # 目标的最低位是 1；rd = rs1
3:      ebreak""").words
    c = rvcover.count([program], "basic,m", isa="rv32im")
    want = {"执行的指令总数": 22, "0x80000000 除以 -1（商放不下）": 1, "除以 0": 2,
            "sb / sh 写在一个字的高位字节（偏移 1 – 3）": 1,
            "lb / lh 读到负数（需要符号扩展）": 1, "存数后下一条指令从同一地址取数": 1, "取数后下一条指令就用它": 1, "移位量是 31": 1,
            "分支成立，往回跳": 2, "分支不成立": 1, "分支成立，往前跳": 1, "jalr 的目标地址最低位是 1": 1,
            "jalr 的 rd 和 rs1 是同一个寄存器": 1}
    for name, n in want.items():
        check(c[name] == n, f"rvcover：“{name}”数出 {c[name]} 次，应为 {n} 次")


def exact_distances() -> None:
    program = rvasm.assemble("""
        beq  zero, zero, 1f         # 地址 0，往前 4092
2:      jal  a0, 3f                 # 地址 4，往前 4100
        .zero 4084
1:      nop                         # 地址 4092
        nop
        beq  zero, zero, 2b         # 地址 4100，往回 4096
3:      li   t0, -8
        lw   t1, 12(t0)             # 地址是 4
        lw   t1, 8(t0)              # 正好是 0：也绕了
        lw   t1, 4(zero)            # 没有绕
        j    5f
4:      ebreak
5:      j    4b""").words
    c = rvcover.count([program], "wide")
    want = {"往回跳的 jal": 1, "jal 跳过 4 KiB 以上": 1, "成立的分支往前跳过 2 KiB 以上": 1,
            "成立的分支往回跳过 2 KiB 以上": 1, "成立的分支往前贴着上限（+4092、+4094）": 1,
            "成立的分支往回贴着上限（-4096）": 1, "基址加偏移越过 2^32，绕到另一头": 2}
    check(c == want, f"rvcover 的 wide 这一组数出 {c}")


def main() -> int:
    check(rvgen.generate(5, map="platform", irq=99) == rvgen.generate(5, map="platform", irq=99),
          "同一个种子生成了不同的程序")
    check(rvgen.generate(5) != rvgen.generate(6), "不同的种子生成了相同的程序")
    check(both_simulators(range(1, 5), CONFIGS) == 0, "两个模拟器跑随机程序的结果不同")
    coverage()
    pinned()
    wide()
    knobs()
    exact_counts()
    exact_distances()
    if ISS.exists():
        # 自检：相等时也算小于
        good, rvsim.ALU["sltu"] = rvsim.ALU["sltu"], lambda a, b: int(a <= b)
        check(both_simulators(range(1, 5), [dict()]) > 0, "自检：改错了 sltu，两个模拟器的比较却没有发现")
        rvsim.ALU["sltu"] = good
    for f in failures[:20]:
        print("FAIL ", f)
    note = "" if ISS.exists() else "（没有编译 iss，跳过了和它的比较）"
    print(f"FAIL  rvgen、rvcover：{checks} 项检查，{len(failures)} 项不对" if failures
          else f"PASS  rvgen、rvcover：{checks} 项检查{note}")
    return bool(failures)


if __name__ == "__main__":
    sys.exit(main())

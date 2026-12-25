#!/usr/bin/env python3
"""检查这一章的练习。平时通过 make ex-名字 或 tools/grade.py 使用：python3 judge.py 名字 ex|sol"""
from __future__ import annotations

import json
import re
import subprocess
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[1]
sys.path[:0] = [str(HERE), str(ROOT / "tools"), str(ROOT / "cpu/bench")]
import build as bench  # noqa: E402
import sysview  # noqa: E402
from env import tool_env  # noqa: E402

B = Path("build")


def fail(why: str) -> None:
    print(f"FAIL  {why}")
    sys.exit(1)


def run(cmd: list[str]) -> tuple[int, str]:
    p = subprocess.run(cmd, cwd=HERE, env=tool_env(), stdout=subprocess.PIPE, stderr=subprocess.STDOUT, text=True, errors="replace")
    return p.returncode, "\n".join(t for t in p.stdout.splitlines() if "sorry: constant selects in always_" not in t)


# ───────────────────────── 边角：十二个结果 ─────────────────────────
def edges(d: Path) -> str:
    rows = []
    for n, line in enumerate((d / "edges.txt").read_text(encoding="utf-8").splitlines(), 1):
        t = line.split("#")[0].split()
        if not t:
            continue
        if len(t) != 5 or t[3] != "=":
            fail(f"edges.txt 第 {n} 行看不懂：{line.strip()}（写成 “指令 操作数 操作数 = 结果”，都是十六进制）")
        rows.append(t)
    asked = [t for t in (line.split("#")[0].split()[:3] for line in (HERE / "sol/edges.txt").read_text(encoding="utf-8").splitlines()) if t]
    if sorted(t[:3] for t in rows) != sorted(asked):
        fail(f"edges.txt 应当还是原来的 {len(asked)} 行：等号左边的不要改，也不要删掉或者注释掉哪一行")
    # 标准答案由 ISS 现算：把这些指令拼成一个程序，跑完把结果从存储器里取出来
    asm = ["    la   s0, out"]
    for k, (op, a, b, _, _) in enumerate(rows):
        asm += [f"    li   t0, 0x{a}", f"    li   t1, 0x{b}", f"    {op} t2, t0, t1", f"    sw   t2, {4 * k}(s0)"]
    asm += ["    li   t0, 0x5555", "    li   t1, 0x100000", "    sw   t0, 0(t1)", "    .align 4", "out:", f"    .space {4 * len(rows)}"]
    (B / "edges.s").write_text("\n".join(asm) + "\n")
    hexfile, symbols = sysview.assemble(B / "edges.s", B)
    rc, out = run([str(ROOT / "iss/build/iss"), "--quiet", "--mem", f"{symbols['out']:#x}:{len(rows)}", str(hexfile)])
    words = re.findall(r"^mem\[[0-9a-f]+\] = ([0-9a-f]{8})", out, re.M)
    if rc or len(words) != len(rows):
        fail(f"ISS 没有给出标准答案：\n{out}")
    bad = [f"{op} {a} {b}" for (op, a, b, _, got), want in zip(rows, words) if not re.fullmatch(r"(0x)?[0-9a-fA-F]{1,8}", got) or int(got, 16) != int(want, 16)]
    if bad:
        fail(f"{len(rows)} 行里有 {len(bad)} 行不对：{'；'.join(bad)}")
    return f"edges：{len(rows)} 个结果都和 ISS 一致"


# ───────────────────────── 先算账，再开机 ─────────────────────────
def ledger(d: Path) -> str:
    mine = dict(re.findall(r"^\s*(q\d)\s*=\s*(\S+)", (d / "ledger.txt").read_text(encoding="utf-8"), re.M))
    hexfile, sym = sysview.assemble(HERE / "prog/ledger.s", B)
    log, _ = sysview.simulate(hexfile, "ideal", B, [])
    got = sysview.analyse(log)
    bad = []
    for q in sorted(k for k in sym if re.fullmatch(r"q\d", k)):
        want = sysview.extra(got, sym[q], sym[q + "_end"], 2)
        if mine.get(q) != str(want):
            bad.append(q)
    if bad:
        fail(f"和处理器实际空等的周期数不一致：{'、'.join(bad)}。用 make view-ledger AT={bad[0]}:2 看它到底怎么走的")
    return "ledger：六段都和处理器实际空等的周期数一致"


# ───────────────────────── 改乘除单元 ─────────────────────────
def unit(dut: Path) -> dict[int, int]:
    """先单独测；通过之后返回 {被除数的位数: 除法用几个周期}"""
    out = B / f"judge_{dut.parent.name}_{dut.stem}.vvp"
    rc, text = run(["iverilog", "-g2012", "-DNOWAVE", "-Wall", "-Wno-timescale", "-s", "tb_muldiv", "-o", str(out), str(dut), "tb_muldiv.sv"])
    if rc:
        fail(f"编译不过：\n{text}")
    rc, text = run(["vvp", "-n", str(out)])
    if rc:
        fail("单独测乘除单元就不对：\n" + "\n".join(t for t in text.splitlines() if "FAIL" in t))
    return {int(w): int(c) for w, c in re.findall(r"^TIME divu (\d+) (\d+)", run(["vvp", "-n", str(out), "+time"])[1], re.M)}


def cycles(program: Path, swap: tuple[str, Path] | None) -> int:
    """在接着理想存储器的 core_sys 上跑一个程序，逐条和 ISS 对照，返回周期数"""
    sim = sysview.build("ideal", B, monitor=False, fast=True, swap=swap)
    rc, text = run([str(sim), "--quiet", "--json", str(B / "judge.json"), str(program)])
    if rc:
        fail(f"换上这份乘除单元之后，处理器跑 {program.name} 时和 ISS 不一致：\n{text}")
    return json.loads((B / "judge.json").read_text())["cycles"]


def randoms(swap: tuple[str, Path], n: int) -> None:
    sim = sysview.build("off_fastmul", B, monitor=False, swap=swap)
    rc, text = run([str(sim), "--random", str(n)])
    if rc:
        fail("随机程序和 ISS 不一致：\n" + "\n".join(text.splitlines()[-12:]))


def skip(d: Path) -> str:
    dut, plain = d / "skip.sv", ROOT / "cpu/sys/rtl/muldiv.sv"
    before, after = unit(plain), unit(dut)
    print(f"被除数 0 – 32 位，33 次除法一共：原来 {sum(before.values())} 个周期，现在 {sum(after.values())} 个")
    worse = [w for w in before if after[w] > before[w]]
    if worse:
        fail(f"被除数是 {worse[0]} 位时反而变慢了：{before[worse[0]]} → {after[worse[0]]} 个周期")
    if sum(after.values()) > 720:
        fail("还不够快：一共不能超过 720 个周期")
    program = bench.build("divide", "rv32im")
    a, b = cycles(program, None), cycles(program, ("muldiv", dut))
    print(f"程序 divide 在处理器上：原来 {a} 个周期，现在 {b} 个，快到 {a / b:.2f} 倍")
    if b >= a:
        fail("真实的程序没有变快")
    return "skip：结果全对，而且更快"


def fuse(d: Path) -> str:
    dut, plain = d / "fuse.sv", ROOT / "cpu/sys/rtl/muldiv.sv"
    unit(dut)
    hexfile, _ = sysview.assemble(HERE / "prog/itoa.s", B)
    a, b = cycles(hexfile, None), cycles(hexfile, ("muldiv", dut))
    print(f"程序 itoa 在处理器上：原来 {a} 个周期，现在 {b} 个，快到 {a / b:.2f} 倍")
    if b > a * 0.65:
        fail("还不够快：itoa 里每个商后面都跟着同一对操作数的余数，第二次应当马上就有结果")
    # 随机程序很难凑出“同一对操作数，中间夹着别的”，另外专门测
    out = B / f"judge_{dut.parent.name}_again.vvp"
    rc, text = run(["iverilog", "-g2012", "-Wall", "-Wno-timescale", "-s", "tb_fuse", "-o", str(out), str(dut), "ex/tb_fuse.sv"])
    if rc:
        fail(f"编译不过：\n{text}")
    rc, text = run(["vvp", "-n", str(out)])
    if rc:
        fail("同一对操作数隔一会儿再来，结果不对（没有流水线乘法器的那种配置）：\n" + "\n".join(t for t in text.splitlines() if "FAIL" in t))
    randoms(("muldiv", dut), 200)
    return "fuse：200 个随机程序和 ISS 一致，itoa 快了一大截"


# ───────────────────────── 用一个程序抓四个错误 ─────────────────────────
HUNT = ["muldiv__midsign", "core_sys__mulready", "core_sys__refresh", "muldiv__nokill"]


def hunt(d: Path) -> str:
    text = (d / "hunt.s").read_text(encoding="utf-8")
    hexfile, sym = sysview.assemble(d / "hunt.s", B)
    if "begin" not in sym or "end" not in sym:
        fail("标号 begin 和 end 要留着：检查脚本用它们数你写了几条指令")
    n = (sym["end"] - sym["begin"]) // 4
    if n > 40:
        fail(f"begin 和 end 之间有 {n} 条指令，最多 40 条")
    good = sysview.build("ideal", B, monitor=False)
    rc, out = run([str(good), "--quiet", str(hexfile)])
    if rc:
        fail(f"正确的处理器也没有跑通（程序自己有问题，多半是读了没有赋过初值的寄存器）：\n{out}")
    missed = []
    for k, bug in enumerate(HUNT, 1):
        sim = sysview.build("ideal", B, monitor=False, bug=bug)
        rc, _ = run([str(sim), "--quiet", str(hexfile)])
        print(f"错误 {k}：{'抓住了' if rc else '放过了'}")
        if not rc:
            missed.append(str(k))
    if missed:
        fail(f"还有 {len(missed)} 个没抓住：{'、'.join(missed)}")
    return f"hunt：{n} 条指令，四个错误全部抓住"


def main() -> int:
    name, folder = sys.argv[1], HERE / sys.argv[2]
    B.mkdir(exist_ok=True)
    said = {"edges": edges, "ledger": ledger, "skip": skip, "fuse": fuse, "hunt": hunt}[name](folder)
    print(f"PASS  {said}")
    return 0


if __name__ == "__main__":
    sys.exit(main())

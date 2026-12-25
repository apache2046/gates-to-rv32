#!/usr/bin/env python3
"""检查这一章的练习。平时通过 make ex-名字 或 tools/grade.py 使用：python3 judge.py 名字 ex|sol"""
from __future__ import annotations

import re
import subprocess
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[1]
sys.path[:0] = [str(HERE), str(ROOT / "labs/mext"), str(ROOT / "tools")]
import rv_rvc  # noqa: E402
import rvasm  # noqa: E402
import rvsim  # noqa: E402
import sysview  # noqa: E402
from env import riscv_prefix, tool_env  # noqa: E402

B = Path("build")
PKG = "../../cpu/sys/rtl/sys_pkg.sv"


def complete(d: Path, name: str, mark: str) -> None:
    """题目一行都不能少：删掉或者注释掉做不出来的，不算做完。mark 左边是题目，右边是答案"""
    def questions(p: Path) -> list[str]:
        return sorted(" ".join(line.split("#")[0].split(mark)[0].split()) for line in p.read_text(encoding="utf-8").splitlines() if mark in line.split("#")[0])
    want = questions(HERE / "sol" / name)
    if questions(d / name) != want:
        fail(f"{name} 应当还是原来的 {len(want)} 行：“{mark}”左边的不要改，也不要删掉或者注释掉哪一行")


def fail(why: str) -> None:
    print(f"FAIL  {why}")
    sys.exit(1)


def run(cmd: list[str]) -> tuple[int, str]:
    p = subprocess.run(cmd, cwd=HERE, env=tool_env(), stdout=subprocess.PIPE, stderr=subprocess.STDOUT, text=True, errors="replace")
    return p.returncode, p.stdout


def simulate(tb: str, *sources: str) -> tuple[int, str]:
    out = f"build/judge_{tb}.vvp"
    rc, text = run(["iverilog", "-g2012", "-Wall", "-Wno-timescale", "-s", tb, "-o", out, *sources, f"{tb}.sv"])
    if rc:
        fail(f"编译不过：\n{text}")
    return run(["vvp", "-n", out])


# ───────────────────────── 手工展开 ─────────────────────────
def hand(d: Path) -> str:
    bad, n = [], 0
    for line in (d / "hand.txt").read_text(encoding="utf-8").splitlines():
        code, eq, answer = line.split("#")[0].partition("=")
        if not eq:
            continue
        n += 1
        want = int(code, 16)
        try:
            got = rvasm.encode_one(answer.strip())
            if got & 3 == 3:                                        # 写成了 32 位的样子：再压缩回去
                i = rvsim.decode(got)
                kind = rvsim.INSNS[i.name][0]
                got = rv_rvc.compress(i.name, 0 if kind in "SB" else i.rd, i.rs1, i.rs2 if kind in ("R", "S", "B") else 0, i.imm if kind != "R" else 0)
        except (Exception, SystemExit):                             # 看不懂的写法，和写错了一样处理
            got = None
        if got != want:
            bad.append(code.strip())
    if bad:
        fail(f"{n} 行里有 {len(bad)} 行不对：{'、'.join(bad)}")
    complete(d, "hand.txt", "=")
    return f"hand：{n} 种编码都认对了"


# ───────────────────────── 哪些能压缩 ─────────────────────────
def fits(d: Path) -> str:
    rows = [[t.strip() for t in line.split("#")[0].split(":")] for line in (d / "fits.txt").read_text(encoding="utf-8").splitlines() if ":" in line.split("#")[0]]
    # 标准答案由 GNU 的汇编器给：它把每条指令写成了几个字节
    prefix = riscv_prefix() or sys.exit("没有找到 RISC-V 编译器；运行 python3 tools/setup.py --riscv 安装")
    (B / "fits.s").write_text(".option rvc\n" + "\n".join(t for t, _ in rows) + "\n")
    rc, text = run([prefix + "as", "-march=rv32imc", "-mabi=ilp32", "-o", "build/fits.o", "build/fits.s"])
    if rc:
        fail(f"冒号左边的指令不要改动：\n{text}")
    size = [len(c) // 2 for c in re.findall(r"^\s*[0-9a-f]+:\t([0-9a-f]+)\s", run([prefix + "objdump", "-d", "build/fits.o"])[1], re.M)]
    bad = [t for (t, a), s in zip(rows, size) if a.lower() != ("y" if s == 2 else "n")]
    if len(size) != len(rows) or bad:
        fail(f"{len(rows)} 行里有 {len(bad)} 行不对：{'；'.join(bad)}")
    complete(d, "fits.txt", ":")
    return f"fits：{len(rows)} 行都和 GNU 的汇编器一致"


# ───────────────────────── 展开器 ─────────────────────────
def expander(source: Path, *extra: str) -> None:
    rc, text = simulate("tb_rvc", PKG, str(source))
    if rc:
        fail(text)
    rc, text = run([sys.executable, "-B", "rvctable.py", "judge", "build/rvc.out", *extra])
    print(text.rstrip())
    if rc:
        sys.exit(1)


def rvc(d: Path) -> str:
    expander(d / "rvc.sv")
    return "rvc：展开器补全了"


def zcb(d: Path) -> str:
    expander(d / "zcb.sv", "--zcb")
    return "zcb：八条新指令都对，别的一种也没有碰坏"


# ───────────────────────── 对齐 ─────────────────────────
def align(d: Path) -> str:
    rc, text = simulate("tb_align", str(d / "align.sv"))
    print("\n".join(t for t in text.splitlines() if t.startswith(("全速", "FAIL", "PASS"))))
    if rc:
        sys.exit(1)
    used, least = (int(re.search(rx, text)[1]) for rx in (r"用了 (\d+) 个周期", r"最少要 (\d+) 个"))
    if used > least:
        fail(f"指令全对，但是还多花了 {used - least} 个周期")
    return f"align：{used} 个周期，不能再少了"


# ───────────────────────── 用一个程序抓四个错误 ─────────────────────────
# 写错的处理器在检查的时候才从 cpu/sys/rtl/ 现做：哪个文件，原文，改成什么
HUNT = [("fetch", "at_half ? q1.word[15:0] : q0.word[31:16];", "at_half ? q1.word[31:16] : q0.word[31:16];"),
        ("fetch", "d.fault_hi  = !q0.err;", "d.fault_hi  = 1'b0;"),
        ("core_sys", "m.result    <= (x.ctrl.jal || x.ctrl.jalr) ? x_seq", "m.result    <= (x.ctrl.jal || x.ctrl.jalr) ? x.pc + 32'd4"),
        ("rvc", "assign imm_lwsp = {4'b0, c[3:2],", "assign imm_lwsp = {4'b0, c[2], c[3],")]
CONFIG = "off_fastmul,C_EXT=1"


def hunt(d: Path) -> str:
    hexfile, sym = sysview.assemble(d / "hunt.s", B)
    if "begin" not in sym or "end" not in sym:
        fail("标号 begin 和 end 要留着：检查脚本用它们数你写了几条指令")
    text = subprocess.run([sys.executable, "-B", str(ROOT / "tools/rvasm.py"), str(d / "hunt.s"), "--base", hex(sysview.BASE), "-o", str(B / "hunt.lst.hex"), "--listing"],
                          stdout=subprocess.PIPE, stderr=subprocess.STDOUT, text=True).stdout
    n = sum(sym["begin"] <= int(a, 16) < sym["end"] for a in re.findall(r"^\s*(?:0x)?([0-9a-f]{8})[: ]", text, re.M))
    if n > 40:
        fail(f"begin 和 end 之间有 {n} 条指令，最多 40 条")
    options = ["--quiet", "--ram", "1M", str(hexfile)]
    rc, out = run([str(sysview.build(CONFIG, B, monitor=False)), *options])
    if rc:
        fail(f"正确的处理器也没有跑通（程序自己有问题，多半是读了没有赋过初值的寄存器）：\n{out}")
    missed = []
    for k, (module, old, new) in enumerate(HUNT, 1):
        source = (ROOT / f"cpu/sys/rtl/{module}.sv").read_text(encoding="utf-8")
        if source.count(old) != 1:
            raise SystemExit(f"错误 {k} 的原文在 {module}.sv 里出现了 {source.count(old)} 次，judge.py 的清单要跟着改")
        swap = B / f"hunt{k}/{module}.sv"
        swap.parent.mkdir(exist_ok=True)
        if not swap.exists() or swap.read_text(encoding="utf-8") != source.replace(old, new):
            swap.write_text(source.replace(old, new), encoding="utf-8")
        rc, _ = run([str(sysview.build(CONFIG, B, monitor=False, swap=(module, swap))), *options])
        print(f"错误 {k}：{'抓住了' if rc else '放过了'}")
        if not rc:
            missed.append(str(k))
    if missed:
        fail(f"还有 {len(missed)} 个没抓住：{'、'.join(missed)}")
    return f"hunt：{n} 条指令，四个错误全部抓住"


def main() -> int:
    name, folder = sys.argv[1], HERE / sys.argv[2]
    B.mkdir(exist_ok=True)
    said = {"hand": hand, "fits": fits, "rvc": rvc, "zcb": zcb, "align": align, "hunt": hunt}[name](folder)
    print(f"PASS  {said}")
    return 0


if __name__ == "__main__":
    sys.exit(main())

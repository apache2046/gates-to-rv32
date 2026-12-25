#!/usr/bin/env python3
"""rvtests —— 运行 cpu/tests/hex 里的指令测试（官方的 riscv-tests 和课程自己写的），在模拟器或 RTL 上。

用法：
  python3 tools/rvtests.py --iss                      在 C++ 模拟器 iss/build/iss 上跑两种地图的全部测试
  python3 tools/rvtests.py --py                       在 Python 模拟器 rvsim 上跑
  python3 tools/rvtests.py --vvp tb.vvp --out 目录     在 Icarus 编译好的 testbench 上跑，再逐条和 rvsim 对照
  python3 tools/rvtests.py --cmd "sim {hex} …" --out 目录   别的仿真程序；{hex} {trace} {regs} 会换成文件名
选哪些测试：
  --map small|platform    --suite rv32ui,rv32um       不给就是全部（RTL 默认 small 的 rv32ui）
  --isa rv32im_zicsr      按被测处理器的指令集挑选；给 RTL 时，模拟器也按它配置
  名字 …                  只跑这几个，例如 add lw
  --skip irq_plic,…       不跑这几个，例如测试台里没有 PLIC 的时候
其余：
  --self-check            只看测试程序自己的结论（gp = 1），不和模拟器逐条对照
  --max N                 每个测试最多多少条指令 / 多少个周期（模拟器默认一百万）
  -v                      通过的也打印

testbench 要认得的参数：+hex=文件 +trace=文件（退休记录，格式见 rvcheck.py）+regs=文件（停机时的 32 个寄存器）。
每个测试自己判对错：停机时 gp = 1 是通过，否则 gp >> 1 是出错的那一小项的编号（在同名的 .dump 里找标号 test_n）。
和模拟器逐条对照是为了抓住另一类错误：结论对了，中间却多走、少走了指令。
"""
from __future__ import annotations

import argparse
import contextlib
import io
import re
import shlex
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "tools"))
import rvcheck  # noqa: E402
import rvsim  # noqa: E402
from env import tool_env  # noqa: E402

HEX = ROOT / "cpu" / "tests" / "hex"
ISS = ROOT / "iss" / "build" / "iss"
NEEDS = {"rv32ui": "", "rv32um": "m", "rv32ua": "a", "rv32uc": "c"}


def selected(a) -> list[Path]:
    files = []
    everything = {"m", "a", "c", "u", "zicsr", "zifencei", "zicntr"}
    ext = rvsim.Sim("platform", a.isa).ext if a.isa else everything
    for f in sorted(HEX.glob("*/*/*.hex")):
        kind, suite = f.parts[-3:-1]
        if a.map and kind != a.map or a.suite and suite not in a.suite.split(","):
            continue
        if a.names and f.stem not in a.names:
            continue
        if f.stem in a.skip.split(","):
            continue
        if kind == "platform" and "zicsr" not in ext or NEEDS.get(suite, "") not in ext | {""}:
            continue
        if f.stem == "fence_i" and "zifencei" not in ext or f.stem == "atomics" and "a" not in ext:
            continue
        if f.stem == "csr_map" and not {"zicntr", "zifencei"} <= ext:
            continue
        if f.stem == "zicntr" and "zicntr" not in ext:
            continue
        if f.stem == "ma_data" and not a.iss:              # 要求硬件直接完成不对齐的访存
            continue
        files.append(f)
    return files


def on_iss(f: Path, kind: str, a) -> tuple[str, int]:
    cmd = [str(ISS), "--map", kind, *(["--isa", a.isa] if a.isa else []), "--max",
           str(a.max or 1_000_000), "--expect", "gp=1",
           *(["--misaligned"] if f.stem == "ma_data" else []), str(f)]
    p = subprocess.run(cmd, stdin=subprocess.DEVNULL, stdout=subprocess.PIPE,
                       stderr=subprocess.STDOUT, text=True)
    count = re.search(r"共执行 (\d+) 条指令", p.stdout)
    gp = re.search(r"gp = 0x([0-9a-f]+)", p.stdout)
    why = f"第 {int(gp.group(1), 16) >> 1} 小项不对" if gp else p.stdout.strip()[-200:]
    return "" if p.returncode == 0 else why, int(count.group(1)) if count else 0


def on_py(f: Path, kind: str, a) -> tuple[str, int]:
    sim = rvsim.Sim(kind, a.isa)
    sim.load_hex(f)
    try:
        sim.run(a.max or 1_000_000)
    except rvsim.SimError as e:
        return str(e), sim.count
    if not sim.done:
        return "没有停机", sim.count
    return "" if sim.x[3] == 1 else f"第 {sim.x[3] >> 1} 小项不对", sim.count


def on_rtl(f: Path, kind: str, a) -> tuple[str, int]:
    out = Path(a.out)
    out.mkdir(parents=True, exist_ok=True)
    regs, trace = out / f"{f.parent.name}-{f.stem}.regs", out / f"{f.parent.name}-{f.stem}.trace"
    for p in (regs, trace):
        p.unlink(missing_ok=True)
    if a.vvp:
        cmd = ["vvp", "-n", a.vvp, f"+hex={f}", f"+regs={regs}",
               f"+trace={trace}"] + ([f"+max={a.max}"] if a.max else [])
    else:
        cmd = shlex.split(a.cmd.format(hex=f, regs=regs, trace=trace))
    run = subprocess.run(cmd, capture_output=True, text=True, env=tool_env(),
                         stdin=subprocess.DEVNULL)
    m = re.search(r"共 (\d+) 个周期", run.stdout)
    a.cycles += int(m.group(1)) if m else 0
    if not regs.exists() or not trace.exists():
        return ((run.stdout + run.stderr).strip().split("\n") or ["没有输出"])[-1], 0
    insns = sum(1 for _ in trace.open())
    gp = regs.read_text().split()[3]
    if gp != "00000001":
        return ("gp 是 x" if not re.fullmatch("[0-9a-fA-F]+", gp)
                else f"第 {int(gp, 16) >> 1} 小项不对（gp = {gp}）"), insns
    if a.self_check:
        return "", insns
    said = io.StringIO()
    with contextlib.redirect_stdout(said):                 # 程序说自己通过了：再逐条和模拟器对照
        code = rvcheck.main([str(f), "--trace", str(trace), "--map", kind, "--name",
                             f.stem] + (["--isa", a.isa] if a.isa else []))
    return said.getvalue().strip() if code else "", insns


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description=__doc__, usage=argparse.SUPPRESS,
                                 formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("names", nargs="*")
    ap.add_argument("--iss", action="store_true")
    ap.add_argument("--py", action="store_true")
    ap.add_argument("--vvp")
    ap.add_argument("--cmd")
    ap.add_argument("--out", default="build/rvtests")
    ap.add_argument("--map", choices=["small", "platform"])
    ap.add_argument("--suite")
    ap.add_argument("--isa")
    ap.add_argument("--skip", default="")
    ap.add_argument("--self-check", action="store_true")
    ap.add_argument("--max", type=int)
    ap.add_argument("-v", "--verbose", action="store_true")
    a = ap.parse_args(argv)
    if sum(map(bool, (a.iss, a.py, a.vvp, a.cmd))) != 1:
        ap.error("--iss、--py、--vvp、--cmd 要给且只给一个")
    if a.iss and not ISS.exists():
        print("FAIL  还没有编译 iss：先运行 make -C iss")
        return 1
    if (a.vvp or a.cmd) and not a.map:
        a.map = "small"
    a.cycles = 0
    runner = on_iss if a.iss else on_py if a.py else on_rtl
    files, failed, total = selected(a), [], 0
    if not files:
        print("FAIL  没有符合条件的测试")
        return 1
    for f in files:
        kind, suite = f.parts[-3:-1]
        why, insns = runner(f, kind, a)
        total += insns
        if why:
            failed.append(f.stem)
            print(f"FAIL  {kind}/{suite}/{f.stem}  {why}")
        elif a.verbose:
            print(f"PASS  {kind}/{suite}/{f.stem}  {insns} 条指令")
    where = "C++ 模拟器" if a.iss else "Python 模拟器" if a.py else "RTL"
    if failed:
        print(f"FAIL  指令测试（{where}）：{len(files) - len(failed)} / {len(files)} 通过，"
              f"失败的是 {' '.join(failed)}")
        return 1
    how = "，逐条与 rvsim 一致" if (a.vvp or a.cmd) and not a.self_check else ""
    cycles = f"（{a.cycles} 个周期）" if a.cycles else ""
    print(f"PASS  指令测试（{where}）：{len(files)} / {len(files)} 通过，共 {total} 条指令{cycles}{how}")
    return 0


if __name__ == "__main__":
    sys.exit(main())

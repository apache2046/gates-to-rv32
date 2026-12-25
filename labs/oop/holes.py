#!/usr/bin/env python3
"""覆盖率有洞的时候，是不是真的漏掉了错误？

    python3 -B holes.py [+list] [+why]     make holes；+list 把每一次运行都列出来，+why 查一查例外的原因

均匀随机的 base 测试，笔数取 100 到 1000，每种换 12 个种子。每一次都做两件事：
  1. 拿正确的 FIFO 跑，数一数 40 个仓碰到了几个（第 41 个 blocked+idle 不可能出现，不算）；
  2. 同样的笔数、同样的种子，拿六个有错的 FIFO 各跑一遍，数一数抓住了几个。
最后再挑三对来看：某一个仓碰到没碰到，和某一个错误抓住没抓住，是不是一回事。
"""
from __future__ import annotations

import concurrent.futures as cf
import subprocess
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[1]
sys.path[:0] = [str(ROOT / "tools"), str(ROOT / "tools/book")]
from env import tool_env  # noqa: E402
from covlist import read  # noqa: E402
import wave  # noqa: E402  读波形文件

BUGS = [("A", "lap"), ("B", "full32"), ("C", "push"), ("D", "elseif"), ("E", "zero"), ("F", "timeout")]
PAIRS = [("cg.level_in", "<full,blocked>", "满了还想写", "C"), ("cg_data.cp_data", "zero", "写过 00", "E"), ("cg_stall.cp_stall", "huge_", "等过 12 个周期以上", "F")]
SIZES, SEEDS = (100, 200, 300, 500, 1000), range(1, 13)
WORKERS = 6


def sim(dut: str, n: int, seed: int) -> tuple[bool, str]:
    dat = f"build/holes_{dut}_{n}_{seed}.dat"
    r = subprocess.run([f"build/class_{dut}/sim", "+verilator+quiet", f"+verilator+seed+{seed}", f"+verilator+coverage+file+{dat}", "+test=base", f"+n={n}"],
                       cwd=HERE, env=tool_env(), stdout=subprocess.PIPE, stderr=subprocess.STDOUT)
    return r.returncode == 0, dat


def one(job: tuple[int, int]) -> tuple[int, int, int, str, list[bool]]:
    n, seed = job
    ok, dat = sim("fifo", n, seed)
    if not ok:
        sys.exit(f"FAIL  holes：正确的 FIFO 没有通过，{n} 笔，种子 {seed}")
    bins = read([HERE / dat])
    (HERE / dat).unlink()
    hit = sum(1 for c in bins.values() if c)
    seen = [bins[(point, name)] > 0 for point, name, _, _ in PAIRS]
    missed = ""
    for no, name in BUGS:
        passed, dat = sim(f"fifo_{name}", n, seed)
        (HERE / dat).unlink(missing_ok=True)
        missed += no if passed else ""
    return n, seed, hit, missed, seen


def why(n: int, seed: int, no: str) -> str:
    """仓碰到了，错误却漏掉：拿正确的 FIFO 按原样再跑一遍，从波形里看差在哪里。"""
    subprocess.run(["make", "-s", "class", "WAVE=1", f"N={n}", f"SEED={seed}"], cwd=HERE, env=tool_env(), check=True, stdout=subprocess.DEVNULL)
    vcd = wave.Vcd(HERE / "build/class.vcd")
    stall = longest = count = 0
    used, zeros = set(), []
    for t in vcd.edges("tb_class.clk", 1, vcd.end):
        now = {s: vcd.get(f"tb_class.bus.{s}").at(t - 1) for s in ("rst", "in_valid", "in_ready", "in_data", "out_valid", "out_ready")}      # 沿之前的值
        if now["rst"] != "0":
            continue
        stall = stall + 1 if now["out_valid"] == "1" and now["out_ready"] == "0" else 0
        longest = max(longest, stall)
        if now["in_valid"] == "1" and now["in_ready"] == "1":
            if int(now["in_data"], 2) == 0:
                zeros.append(f"第 {count + 1} 笔，写进{'用过的' if count % 16 in used else '还没有用过的'}格子")
            used.add(count % 16)
            count += 1
    return f"队首最长等了 {longest} 个周期" if no == "F" else "写过 00 的是：" + "；".join(zeros)


def main() -> int:
    for dut in ["fifo.sv"] + [f"bugs/fifo_{b}.sv" for _, b in BUGS]:
        subprocess.run(["make", "-s", f"build/class_{Path(dut).stem}/sim", f"DUT={dut}"], cwd=HERE, env=tool_env(), check=True, stdout=subprocess.DEVNULL,
                       stderr=subprocess.STDOUT)
    with cf.ThreadPoolExecutor(WORKERS) as pool:
        rows = list(pool.map(one, [(n, s) for n in SIZES for s in SEEDS]))
    if "+list" in sys.argv:
        for n, seed, hit, missed, _ in rows:
            print(f"  {n:5} 笔  种子 {seed:<3} 碰到 {hit} 个仓  " + (f"漏掉 {'、'.join(missed)}" if missed else "全部抓住"))
    print(f"{len(rows)} 次运行，按碰到了几个仓分组：")
    print("  碰到几个仓   运行了几次   六个错误全部抓住   漏掉一个以上")
    for hit in sorted({r[2] for r in rows}):
        mine = [r for r in rows if r[2] == hit]
        full = sum(1 for r in mine if not r[3])
        print(f"  {hit:>6} {len(mine):>12} {full:>14} {len(mine) - full:>16}")
    print("一个仓对一个错误：          这个仓碰到了：抓住 / 漏掉   空着：抓住 / 漏掉")
    for k, (_, _, what, no) in enumerate(PAIRS):
        cell = [sum(1 for r in rows if r[4][k] is seen and (no in r[3]) is miss) for seen in (True, False) for miss in (False, True)]
        name = f"{what}，错误 {no}"
        print("  " + name + " " * (26 - sum(2 if ord(c) > 0x2E7F else 1 for c in name)) + f"{cell[0]:>14} / {cell[1]:<4}{cell[2]:>18} / {cell[3]}")
    if "+why" in sys.argv:
        for k, (_, _, _, no) in enumerate(PAIRS):
            for n, seed, _, missed, seen in rows:
                if seen[k] and no in missed:
                    print(f"例外  {n} 笔，种子 {seed}，漏掉错误 {no}：{why(n, seed, no)}")
    return 0


if __name__ == "__main__":
    sys.exit(main())

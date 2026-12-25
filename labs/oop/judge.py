#!/usr/bin/env python3
"""练习 pressure 的裁判：把你写的测试编译进分层环境，换着种子、换着有错的 FIFO 跑。

    python3 -B judge.py ex|sol [种子的个数，默认 3]

要求：每次只许 300 笔。正确的 FIFO 必须通过，并且 40 个仓全部命中；六个有错的都要抓住。每个种子都要做到。
"""
from __future__ import annotations

import concurrent.futures as cf
import re
import subprocess
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[1]
sys.path.insert(0, str(ROOT / "tools"))
from env import tool_env  # noqa: E402

BUGS = ["lap", "full32", "push", "elseif", "zero", "timeout"]
FLAGS = ("--binary --timing --assert --coverage-user -j 2 -Wno-fatal -Wno-lint -Wno-TIMESCALEMOD --quiet -CFLAGS -O0 -Itb "
         "+define+CLOSED --top-module tb_pressure -o sim").split()


def build(src: str, dut: str) -> tuple[str, str]:
    """编译一份，返回（目录，出错信息）。"""
    d = f"build/pr_{src}_{Path(dut).stem}"
    r = subprocess.run(["verilator", *FLAGS, "-Mdir", d, dut, "tb/fifo_if.sv", "tb/fifo_pkg.sv", f"{src}/pressure.sv", "ex/tb_pressure.sv"],
                       cwd=HERE, env=tool_env(), stdout=subprocess.PIPE, stderr=subprocess.STDOUT)
    return d, "" if r.returncode == 0 else r.stdout.decode("utf-8", "replace")


def run(d: str, seed: int) -> tuple[bool, int, str]:
    """跑一次，返回（通过了没有，命中几个仓，没通过时的第一句话）。"""
    try:
        r = subprocess.run([f"{d}/sim", "+verilator+quiet", f"+verilator+seed+{seed}", f"+verilator+coverage+file+{d}/cov{seed}.dat"],
                           cwd=HERE, env=tool_env(), stdout=subprocess.PIPE, stderr=subprocess.STDOUT, timeout=120)
        text = r.stdout.decode("utf-8", "replace")
    except subprocess.TimeoutExpired:
        text = "FAIL  120 s 没有结束"
    hit = re.search(r"覆盖 (\d+) / 40", text)
    why = re.search(r"FAIL  (.*)", text)
    return re.search(r"^PASS", text, re.M) is not None, int(hit.group(1)) if hit else 0, why.group(1) if why else text.strip()[:80]


def main() -> int:
    src = sys.argv[1] if len(sys.argv) > 1 else "ex"
    seeds = range(1, 1 + int(sys.argv[2] if len(sys.argv) > 2 else 3))
    duts = ["fifo.sv"] + [f"bugs/fifo_{b}.sv" for b in BUGS]
    with cf.ThreadPoolExecutor(4) as pool:
        built = list(pool.map(lambda d: build(src, d), duts))
        for (_, err), dut in zip(built, duts):
            if err:
                print("\n".join(err.split("\n")[:12]))
                print(f"FAIL  pressure：编译不过（{dut}）")
                return 1
        jobs = [(d, s) for d, _ in built for s in seeds]
        res = dict(zip(jobs, pool.map(lambda j: run(*j), jobs)))
    good_dir = built[0][0]
    todo = 0
    for s in seeds:
        passed, hit, why = res[(good_dir, s)]
        missed = [b for (d, _), b in zip(built[1:], BUGS) if res[(d, s)][0]]
        ok = passed and hit == 40 and not missed
        todo += not ok
        print(f"  种子 {s:<3} 正确的 FIFO {'通过' if passed else '误报：' + why}，覆盖 {hit} / 40；"
              + (f"漏掉 {'、'.join(missed)}" if missed else "六个错误全部抓住"))
    print("PASS  pressure" if not todo else f"FAIL  pressure：{len(seeds)} 个种子里有 {todo} 个没有达到要求")
    return 1 if todo else 0


if __name__ == "__main__":
    sys.exit(main())

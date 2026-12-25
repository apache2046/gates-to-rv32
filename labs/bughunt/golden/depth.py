#!/usr/bin/env python3
"""【先别看】每个错误版本离复位最少几个时钟沿就能露馅：让求解器一步一步加深，第一次找到反例的深度就是答案。

    python3 -B golden/depth.py          12 个版本，从复位出发，查到 12 个沿

用的是参考答案 sol/bughunt/hunt.sby 里的 reset 任务。有界检查从浅到深，所以找到的反例一定是最短的。
"""
from __future__ import annotations

import concurrent.futures as cf
import re
import shutil
import subprocess
import sys
from pathlib import Path

LAB = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(LAB.parents[1] / "tools"))
from env import tool_env  # noqa: E402

DEPTH = 13                                             # 和 hunt.sby 里一样：13 步，也就是 0 到 12 个时钟沿


def one(dut: Path) -> tuple[str, int | None]:
    d = LAB / "build" / "depth" / dut.stem
    shutil.rmtree(d, ignore_errors=True)
    d.mkdir(parents=True)
    shutil.copyfile(dut, d / "ptimer.sv")
    for f in ("ref_model.sv", "fv_hunt.sv", "hunt.sby"):
        shutil.copyfile(LAB / "sol" / "bughunt" / f, d / f)
    r = subprocess.run(["sby", "-f", "hunt.sby", "reset"], cwd=d, env=tool_env(), stdin=subprocess.DEVNULL, stdout=subprocess.PIPE, stderr=subprocess.STDOUT, text=True)
    m = re.search(r"failed assertion \S+ at \S+ step (\d+)", r.stdout)
    if "DONE (FAIL" in r.stdout and m:
        return dut.stem, int(m.group(1))
    if "DONE (PASS" in r.stdout:
        return dut.stem, None
    sys.exit(f"{dut.stem}：sby 没有给出结论\n{r.stdout[-1500:]}")


def main() -> int:
    with cf.ThreadPoolExecutor(3) as pool:
        for no, n in pool.map(one, sorted((LAB / "bugs").glob("[0-9][0-9].sv"))):
            print(f"  {no} 号  " + (f"{n:2} 个时钟沿" if n else f"{DEPTH - 1} 个时钟沿以内没有办法"))
    return 0


if __name__ == "__main__":
    sys.exit(main())

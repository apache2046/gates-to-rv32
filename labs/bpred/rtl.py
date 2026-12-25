#!/usr/bin/env python3
"""在 core_sys 上实测：同一批程序，预测器从 KIND 0 换到 KIND 3，猜错几次、花了多少周期。

    python3 rtl.py [程序 …]            每次运行都逐条和 ISS 对照；cache 给得足够大，差别只来自预测
    python3 rtl.py --compare           和 front.py 算出来的次数并排放
    python3 rtl.py --kinds 2,3         只要这几种
    --set BTB_ENTRIES=16               再改别的参数
    --json                             输出给画图脚本用的数据
"""
from __future__ import annotations

import argparse
import json
import subprocess
import sys
import tempfile
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[1]
sys.path[:0] = [str(HERE), str(ROOT / "labs/mext"), str(ROOT / "cpu/bench")]
import brtrace  # noqa: E402
import build as bench  # noqa: E402
import front  # noqa: E402
import sysview  # noqa: E402

B = Path("build")


def config(kind: int, more: str = "") -> str:
    return f"ideal,BPRED={kind}" + (f",{more}" if more else "")


def run(name: str, conf: str, swap=None) -> dict:
    sim = sysview.build(conf, B, monitor=False, fast=True, swap=swap)
    with tempfile.TemporaryDirectory(dir=B) as d:
        out = Path(d) / "perf.json"
        p = subprocess.run([str(sim), "--quiet", "--json", str(out), str(bench.build(name, "rv32im"))], stdout=subprocess.PIPE, stderr=subprocess.STDOUT, text=True)
        if p.returncode:
            raise SystemExit(p.stdout[-3000:].replace(str(ROOT) + "/", ""))
        return json.loads(out.read_text())


def wrong(r: dict) -> int:
    return r["branch_wrong"] + r["jump_wrong"] + r["ret_wrong"]


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("names", nargs="*")
    ap.add_argument("--kinds", default="0,1,2,3")
    ap.add_argument("--set", default="")
    ap.add_argument("--compare", action="store_true")
    ap.add_argument("--json", action="store_true")
    a = ap.parse_args()
    names, kinds = a.names or brtrace.PROGRAMS, [int(k) for k in a.kinds.split(",")]
    B.mkdir(exist_ok=True)
    for k in kinds:                                                 # 先一份一份编译好，再并行地跑
        sysview.build(config(k, a.set), B, monitor=False, fast=True)
    jobs = [(n, k) for n in names for k in kinds]
    with ThreadPoolExecutor(3) as pool:
        got = dict(zip(jobs, pool.map(lambda j: run(j[0], config(j[1], a.set)), jobs)))
    if a.json:
        print(json.dumps([{"name": n, "kind": k, **got[(n, k)]} for n, k in jobs]))
        return 0
    if a.compare:
        print("             种类    分支：Python    电路      返回：Python    电路      别的跳转：Python    电路")
        for n in names:
            trace = brtrace.load(n)[1]
            for k in kinds:
                m, r = front.run(front.Front(k), trace), got[(n, k)]
                print(f"{n:<14}{k:>3}{m['b'][1]:>14,}{r['branch_wrong']:>9,}{m['r'][1]:>15,}{r['ret_wrong']:>9,}{m['j'][1]:>17,}{r['jump_wrong']:>9,}")
        return 0
    print("            " + "".join(f"{f'KIND {k}':>20}" for k in kinds))
    print("            " + f"{'MPKI   CPI':>20}" * len(kinds))
    for n in names:
        print(f"{n:<12}" + "".join(f"{1000 * wrong(r) / r['instructions']:>13.1f}{r['cycles'] / r['instructions']:>7.3f}" for r in (got[(n, k)] for k in kinds)))
    return 0


if __name__ == "__main__":
    sys.exit(main())

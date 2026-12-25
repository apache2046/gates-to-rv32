#!/usr/bin/env python3
"""把 cpu/bench 里的程序放到不同配置的 core_sys 上跑，数周期。每一次运行都逐条和 ISS 对照。

    python3 worth.py speed [程序 …]        三种核：没有 M 扩展、乘除都逐位算、流水线乘法器 + 逐位除法。存储器是理想的
    python3 worth.py latency [程序 …]      不带 cache，存储器的 latency 从 1 到 30
    加 --json 输出给画图脚本用的数据
"""
from __future__ import annotations

import json
import subprocess
import sys
import tempfile
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[1]
sys.path[:0] = [str(HERE), str(ROOT / "cpu/bench")]
import build as bench  # noqa: E402
import sysview  # noqa: E402

B = Path("build")
CORES = [("没有 M 扩展", "ideal_no_m", "rv32i"), ("逐位乘除", "ideal_slowmul", "rv32im"), ("流水线乘法 + 逐位除法", "ideal", "rv32im")]
LATENCY = [1, 5, 10, 15, 20, 25, 30]                          # 间隔相等，画出来的线才看得出直不直


def run(config: str, isa: str, name: str, lat: int = 1) -> dict:
    sim = sysview.build(config, B, monitor=False, fast=True)
    with tempfile.TemporaryDirectory(dir=B) as d:
        out = Path(d) / "perf.json"
        p = subprocess.run([str(sim), "--quiet", "--lat", str(lat), "--json", str(out), str(bench.build(name, isa))], stdout=subprocess.PIPE, stderr=subprocess.STDOUT, text=True)
        if p.returncode:
            raise SystemExit(p.stdout[-3000:])
        return json.loads(out.read_text())


def main() -> int:
    mode, names = sys.argv[1], [a for a in sys.argv[2:] if not a.startswith("-")]
    B.mkdir(exist_ok=True)
    if mode == "speed":
        names = names or ["matmul", "divide", "coremark", "dhrystone", "sort", "crc"]
        jobs = [(config, isa, n, 1) for n in names for _, config, isa in CORES]
        for _, config, _ in CORES:
            sysview.build(config, B, monitor=False, fast=True)
    else:
        names = names or ["crc", "matmul", "coremark"]
        jobs = [("off_fastmul", "rv32im", n, lat) for n in names for lat in LATENCY]
        sysview.build("off_fastmul", B, monitor=False, fast=True)
    with ThreadPoolExecutor(3) as pool:
        got = list(pool.map(lambda j: run(*j), jobs))
    k = len(jobs) // len(names)
    rows = [{"name": n, "runs": got[i * k:(i + 1) * k]} for i, n in enumerate(names)]
    if "--json" in sys.argv:
        print(json.dumps(rows))
        return 0
    if mode == "speed":
        print("            没有 M 扩展            逐位乘除                 流水线乘法 + 逐位除法")
        for r in rows:
            a, b, c = (x["cycles"] for x in r["runs"])
            print(f"{r['name']:<12}{a:>10,} 个周期  {b:>10,}（{a / b:5.2f} 倍）  {c:>10,}（{a / c:5.2f} 倍）")
    else:
        print("latency     " + "".join(f"{lat:>8}" for lat in LATENCY) + "      （CPI）")
        for r in rows:
            print(f"{r['name']:<12}" + "".join(f"{x['cycles'] / x['instructions']:8.2f}" for x in r["runs"]))
    return 0


if __name__ == "__main__":
    sys.exit(main())

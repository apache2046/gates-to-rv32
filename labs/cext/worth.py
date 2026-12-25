#!/usr/bin/env python3
"""同样的源文件编译成 rv32im 和 rv32imc，放到同一颗核上跑：I-cache 的 miss 少了多少，周期省了多少。

    python3 worth.py [程序 …]          I-cache 从 256 字节到 8 KB，存储器的 latency 是 20
    --lat N                            换一个 latency
    --json                             输出给画图脚本用的数据

两种核只差一个参数 C_EXT；数据 cache 给得足够大，好让差别只来自取指。每次运行都逐条和 ISS 对照。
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
sys.path[:0] = [str(ROOT / "labs/mext"), str(ROOT / "cpu/bench")]
import build as bench  # noqa: E402
import sysview  # noqa: E402

B = Path("build")
SIZES = [256, 512, 1024, 2048, 4096, 8192]


def config(size: int, c: int) -> str:
    return f"off_fastmul,C_EXT={c},IC_BYTES={size},DC_BYTES=16384"


def run(name: str, size: int, c: int, lat: int) -> dict:
    sim = sysview.build(config(size, c), B, monitor=False, fast=True)
    with tempfile.TemporaryDirectory(dir=B) as d:
        out = Path(d) / "perf.json"
        p = subprocess.run([str(sim), "--quiet", "--lat", str(lat), "--json", str(out), str(bench.build(name, "rv32imc" if c else "rv32im"))],
                           stdout=subprocess.PIPE, stderr=subprocess.STDOUT, text=True)
        if p.returncode:
            raise SystemExit(p.stdout[-3000:])
        return json.loads(out.read_text())


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("names", nargs="*", default=["coremark", "dhrystone"])
    ap.add_argument("--lat", type=int, default=20)
    ap.add_argument("--json", action="store_true")
    a = ap.parse_args()
    B.mkdir(exist_ok=True)
    for size in SIZES:                                          # 先一份一份编译好，再并行地跑
        for c in (0, 1):
            sysview.build(config(size, c), B, monitor=False, fast=True)
    jobs = [(n, s, c, a.lat) for n in a.names for s in SIZES for c in (0, 1)]
    with ThreadPoolExecutor(3) as pool:
        got = dict(zip(jobs, pool.map(lambda j: run(*j), jobs)))
    if a.json:
        print(json.dumps([{"name": n, "size": s, "c": c, **got[(n, s, c, lat)]} for n, s, c, lat in jobs]))
        return 0
    print("              I-cache    每千条指令的 miss         周期")
    print("              字节       rv32im   rv32imc    rv32im       rv32imc     省了")
    for n in a.names:
        for s in SIZES:
            x, y = got[(n, s, 0, a.lat)], got[(n, s, 1, a.lat)]
            miss = [1000 * r["ic_miss"] / r["instructions"] for r in (x, y)]
            print(f"{n:<12}{s:>8}{miss[0]:>12.1f}{miss[1]:>10.1f}{x['cycles']:>12,}{y['cycles']:>13,}{100 * (1 - y['cycles'] / x['cycles']):>8.1f}%")
    return 0


if __name__ == "__main__":
    sys.exit(main())

#!/usr/bin/env python3
"""流水线关心的情形，在几组程序里各出现了多少次（make cover 调用）。

用法：python3 -B cover.py 示例程序.hex … [--json]
用 tools/rvcover.py --pipe 的办法：在模拟器上逐条执行，按“每条指令走到 EX 段时，前面几段里各是谁”来数。
四组程序：官方指令测试、示例程序、随机程序（默认旋钮）20 个、随机程序（--x0 0.1）20 个。
"""
import json
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "tools"))
import rvcover  # noqa: E402

files = [Path(a) for a in sys.argv[1:] if not a.startswith("--")]
groups = {"官方测试": sorted((ROOT / "cpu/tests/hex/small/rv32ui").glob("*.hex")), "示例程序": files}
for name, folder, knobs in (("随机，默认旋钮", "cov_default", []), ("随机，--x0 0.1", "cov_x0", ["--x0", "0.1"])):
    out = Path("build") / folder
    subprocess.run([sys.executable, "-B", str(ROOT / "tools/rvgen.py"), "--emit", str(out), "--count", "20", *knobs], check=True, stdout=subprocess.DEVNULL)
    groups[name] = [out / f"r{k}.hex" for k in range(1, 21)]
counts = {name: rvcover.count_pipe([str(p) for p in paths]) for name, paths in groups.items()}
if "--json" in sys.argv:
    print(json.dumps({"groups": {n: len(p) for n, p in groups.items()}, "counts": counts}, ensure_ascii=False))
    sys.exit(0)
print("".join(f"{n:>9}" for n in ("官方", "示例", "随机", "x0")) + "   （各 41、" + f"{len(files)}、20、20 个程序）")
for event in rvcover.PIPE_EVENTS:
    print("".join(f"{counts[g][event]:>11,}" for g in groups) + "   " + event)

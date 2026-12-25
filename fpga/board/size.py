"""整个系统的位流：时序过了没有，还剩多少余量，用了多少。结果记进 results.json，交进仓库（大的要跑一两分钟）。

    python3 size.py soc-ulx3s soc-icesugar       生成位流，记下来
    python3 size.py --show                       只看记下来的
"""
import json
import re
import subprocess
import sys
import time
from pathlib import Path

OUT = Path("results.json")
NEED = {"soc-ulx3s": 40.0, "soc-icesugar": 12.0}


def main() -> int:
    d = json.loads(OUT.read_text(encoding="utf-8")) if OUT.exists() else {}
    for name in [a for a in sys.argv[1:] if not a.startswith("--")]:
        t = time.time()
        p = subprocess.run(["make", "-s", name], stdout=subprocess.PIPE, stderr=subprocess.STDOUT, text=True)
        if p.returncode:
            print(p.stdout[-1200:])
            return 1
        log = Path(f"build/{name}.pnr").read_text(encoding="utf-8")
        used = {k: [int(a), int(b)] for k, a, b in re.findall(r"^Info:\s+(\w+): +(\d+)/ *(\d+) +\d+%", log, re.M) if int(a)}
        size = next(Path("build").glob(f"{name}.b*"))
        d[name] = {"fmax": float(re.findall(r"Max frequency for clock[^:]*: ([\d.]+) MHz", log)[-1]), "need": NEED[name], "used": used, "bytes": size.stat().st_size, "secs": round(time.time() - t)}
        OUT.write_text(json.dumps(d, ensure_ascii=False, indent=1) + "\n", encoding="utf-8")
    for name, r in d.items():
        print(f"{name}：最高 {r['fmax']:.1f} MHz，要求 {r['need']:.0f} MHz，余量 {100 * (r['fmax'] / r['need'] - 1):.0f}%；位流 {r['bytes']} 个字节。没有上板试过")
    if not d:
        print("还没有结果")
    return 0


if __name__ == "__main__":
    sys.exit(main())

"""几种核对方式各有多快（make speed 调用）。

同一批随机程序，每种办法跑一遍，按 CPU 时间算每秒多少条指令。CPU 时间只数程序自己占用处理器的时间，
电脑上同时开着别的东西，影响也不大。
用法：python3 verif/speed.py [--json]
"""
import json
import resource
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[3]
sys.path.insert(0, str(ROOT / "tools"))
import rvsim  # noqa: E402
from env import tool_env  # noqa: E402

B = Path("build/speed")
T = str(ROOT / "tools")
PY = [sys.executable, "-B"]
VVP, SIM = "build/tb_core_single.vvp", "build/v_core_single/sim"
PROGRAMS, LENGTH, REPEAT = 8, 6000, 60


def sh(*cmd: str) -> None:
    p = subprocess.run(cmd, stdout=subprocess.PIPE, stderr=subprocess.STDOUT, text=True, env=tool_env())
    if p.returncode or "FAIL" in p.stdout:
        sys.exit(f"{' '.join(cmd[:6])} …\n{p.stdout[-1200:]}")


def cpu() -> float:
    r = resource.getrusage(resource.RUSAGE_CHILDREN)
    return r.ru_utime + r.ru_stime


def icarus(trace: bool) -> None:
    for p in hexes:
        out = [f"+trace={B}/t", f"+regs={B}/r"] if trace else []
        sh("vvp", "-n", VVP, f"+hex={p}", "+max=1000000", *out)
        if trace:
            sh(*PY, f"{T}/rvcheck.py", p, "--trace", f"{B}/t", "--regs", f"{B}/r")


def python_sim() -> None:
    for p in hexes:
        sh(*PY, f"{T}/rvsim.py", p, "--quiet")


sh("make", "-s", VVP, SIM)
sh(*PY, f"{T}/rvgen.py", "--emit", str(B), "--count", str(PROGRAMS), "--len", str(LENGTH), "--seed", "1")
hexes = [str(p) for p in sorted(B.glob("*.hex"))]
total = 0
for h in hexes:
    s = rvsim.Sim("small")
    s.load_hex(h)
    total += s.run()
WAYS = [
    ("Icarus，只仿真，不核对", 1, lambda: icarus(False)),
    ("Icarus 写成文本，跑完用 Python 比", 1, lambda: icarus(True)),
    ("Verilator，只仿真，不核对", REPEAT, lambda: sh(SIM, "--quiet", "--free", *hexes * REPEAT)),
    ("Verilator，只比停机状态", REPEAT, lambda: sh(SIM, "--quiet", "--final", *hexes * REPEAT)),
    ("Verilator，同步推进，逐条比", REPEAT, lambda: sh(SIM, "--quiet", *hexes * REPEAT)),
]
rows = []
for name, times, work in WAYS:
    t = cpu()
    work()
    rows.append((name, total * times / (cpu() - t)))
if "--json" in sys.argv:
    print(json.dumps({"insns": total, "programs": len(hexes), "rows": rows}, ensure_ascii=False))
else:
    print(f"{len(hexes)} 个随机程序，共 {total:,} 条指令。每秒 CPU 时间执行多少条：")
    for name, v in rows:
        print(f"{v:>14,.0f}  {name}")

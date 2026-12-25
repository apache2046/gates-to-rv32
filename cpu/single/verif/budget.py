"""每一种检查要花多少 CPU 时间（make budget 调用）：各跑一遍，编译也算在内。

用法：python3 verif/budget.py [--json]
"""
import json
import resource
import shutil
import subprocess
import sys

ITEMS = [("lint", []), ("cosim-all", []), ("rvtests", []), ("vsim-rvtests", []), ("vsim-random", ["N=200"]), ("vsim-wide", []), ("fv", [])]


def cpu() -> float:
    r = resource.getrusage(resource.RUSAGE_CHILDREN)
    return r.ru_utime + r.ru_stime


rows = []
shutil.rmtree("build/v_core_single", ignore_errors=True)          # 第一个用到 Verilator 的，把编译的时间也算上
for target, more in ITEMS:
    t = cpu()
    p = subprocess.run(["make", "-s", target, *more], stdout=subprocess.PIPE, stderr=subprocess.STDOUT, text=True)
    if p.returncode:
        sys.exit(f"make {target} 没有通过\n{p.stdout[-1500:]}")
    rows.append([" ".join([f"make {target}", *more]), round(cpu() - t, 1)])
if "--json" in sys.argv:
    print(json.dumps(rows, ensure_ascii=False))
else:
    for name, s in rows:
        print(f"{s:8.1f} s  {name}")

#!/usr/bin/env python3
"""同一个问题换几个求解引擎：正确的设计和参考模型从复位起 12 个沿以内有没有不同，各要多久。

    python3 -B golden/engines.py [每个引擎最多用几秒，默认 30]

逐个运行，互不抢处理器。量的是处理器时间，不是墙上的钟：机器再忙，结果也差不多。
"""
import re
import resource
import shutil
import subprocess
import sys
from pathlib import Path

LAB = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(LAB.parents[1] / "tools"))
from env import tool_env  # noqa: E402

ENGINES = ["smtbmc bitwuzla", "btor btormc", "smtbmc yices"]


def cpu() -> float:
    """到现在为止，全部结束了的子进程一共用了多少处理器时间。"""
    u = resource.getrusage(resource.RUSAGE_CHILDREN)
    return u.ru_utime + u.ru_stime


def main() -> int:
    limit = int(sys.argv[1]) if len(sys.argv) > 1 else 30
    text = (LAB / "sol" / "bughunt" / "hunt.sby").read_text(encoding="utf-8")
    for e in ENGINES:
        d = LAB / "build" / "engines" / e.replace(" ", "_")
        shutil.rmtree(d, ignore_errors=True)
        d.mkdir(parents=True)
        shutil.copyfile(LAB / "golden" / "ptimer.sv", d / "ptimer.sv")
        for f in ("ref_model.sv", "fv_hunt.sv"):
            shutil.copyfile(LAB / "sol" / "bughunt" / f, d / f)
        (d / "hunt.sby").write_text(text.replace("smtbmc bitwuzla", e), encoding="utf-8")
        t0 = cpu()
        r = subprocess.run(["sby", "-f", "hunt.sby", "reset"], cwd=d, env=tool_env(), stdin=subprocess.DEVNULL, stdout=subprocess.PIPE, stderr=subprocess.STDOUT, text=True,
                           preexec_fn=lambda: resource.setrlimit(resource.RLIMIT_CPU, (limit, limit)))
        m = re.search(r"DONE \((PASS|FAIL)", r.stdout)
        if m:
            print(f"  {e:<16} {m.group(1)}，{cpu() - t0:.1f} s", flush=True)
        else:                                          # 求解器用满了时间，被系统停掉
            steps = re.findall(r"Checking assertions in step (\d+)", r.stdout)
            print(f"  {e:<16} {limit} s 还没有做完" + (f"，做到第 {steps[-1]} 步" if steps else ""), flush=True)
    return 0


if __name__ == "__main__":
    sys.exit(main())

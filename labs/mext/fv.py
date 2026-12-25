#!/usr/bin/env python3
"""除法器的两种证法各要多久。

    python3 fv.py direct 4 5 6 7 8         直接问 a = q × b + r，位宽一个个加上去；每个最多等 --limit 秒
    python3 fv.py step 8 16 32             逐步的不变式，用归纳法证明
    加 --dut 文件 换一份除法器；加 --json 输出给画图脚本用的数据
"""
from __future__ import annotations

import argparse
import json
import shutil
import subprocess
import sys
import time
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[2] / "tools"))
from env import tool_env  # noqa: E402

SBY = """[options]
mode {mode}
depth {depth}
timeout {limit}
[engines]
smtbmc {solver}
[script]
read_slang --no-synthesis-define --top div_fv -G N={n} -G HOW={how} {dut} div_fv.sv
prep -top div_fv
[files]
{path}
div_fv.sv
"""


def prove(how: str, n: int, limit: int, dut: Path) -> dict:
    """返回 {n, ok, secs, fail}；ok 是 None 表示到时间还没有结论"""
    work = Path("build") / f"fv_{how}_{n}_{dut.stem}"
    shutil.rmtree(work, ignore_errors=True)
    # 直接问：从复位开始，看到第一次除法算完为止。逐步：归纳法，往前看一步就够
    text = SBY.format(mode="bmc" if how == "direct" else "prove", depth=n + 4 if how == "direct" else 2, limit=limit,
                      solver="bitwuzla" if how == "direct" else "yices", n=n, how=int(how == "direct"), dut=dut.name, path=dut)
    t0 = time.time()
    p = subprocess.run(["sby", "-f", "-d", str(work)], input=text, env=tool_env(), text=True, stdout=subprocess.PIPE, stderr=subprocess.STDOUT)
    secs = time.time() - t0
    if "ERROR" in p.stdout and "TIMEOUT" not in p.stdout:
        raise SystemExit(p.stdout[-2000:])
    bad = [t.split("Assert failed in ", 1)[1] for t in p.stdout.splitlines() if "Assert failed in " in t]
    ok = True if "DONE (PASS" in p.stdout else False if "DONE (FAIL" in p.stdout or bad else None
    return {"n": n, "ok": ok, "secs": round(secs, 1), "fail": bad[0] if bad else ""}


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("how", choices=["direct", "step"])
    ap.add_argument("widths", type=int, nargs="+")
    ap.add_argument("--limit", type=int, default=120)
    ap.add_argument("--dut", type=Path, default=Path("../fsmd/divseq.sv"))
    ap.add_argument("--json", action="store_true")
    a = ap.parse_args()
    Path("build").mkdir(exist_ok=True)
    rows = []
    for n in a.widths:
        rows.append(prove(a.how, n, a.limit, a.dut))
        if not a.json:
            r = rows[-1]
            print(f"{n:>3} 位：" + ("证明了" if r["ok"] else f"找到反例，{r['fail']}" if r["ok"] is False else "到时间还没有结论") + f"，{r['secs']:.1f} 秒", flush=True)
        if rows[-1]["ok"] is None:
            break
    if a.json:
        print(json.dumps(rows))
    return 0 if a.json or all(r["ok"] for r in rows) else 1


if __name__ == "__main__":
    sys.exit(main())

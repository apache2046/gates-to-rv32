#!/usr/bin/env python3
"""植入十一个和乘除、等待有关的错误，看哪一道防线抓得住哪一个。

    python3 matrix.py            打印对照表（第一次要编译十一份处理器，几分钟）
    加 --json 输出给画图脚本用的数据

错误版本来自 cpu/sys/bugs/，清单和说明在 cpu/sys/bugs/make.py。三道防线：
    单元    只测乘除单元（make sim-muldiv）；错误不在 muldiv.sv 里的，这一道帮不上忙
    官方    riscv-tests 里基础指令、M 扩展和特权指令的测试，存储器 latency 固定为 1；再换成随机的 1 – 12 跑一遍
    随机    400 个随机程序，存储器的快慢、反压、中断都随机；表里记的是第几个程序抓住的
"""
from __future__ import annotations

import json
import re
import subprocess
import sys
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[1]
sys.path[:0] = [str(ROOT / "cpu/sys"), str(ROOT / "cpu/sys/bugs"), str(ROOT / "tools"), str(HERE)]
import flow  # noqa: E402
import make as bugs  # noqa: E402
import sysview  # noqa: E402
from env import tool_env  # noqa: E402

PICK = ["muldiv__mulh", "muldiv__hsu", "muldiv__midsign", "muldiv__negquot", "muldiv__onemore", "muldiv__stale", "muldiv__stuck", "muldiv__nokill",
        "core_sys__mulready", "core_sys__refresh", "core_sys__irqmid"]
SLOW = {"muldiv__stale", "muldiv__stuck"}                     # 只有逐位乘法才走得到的


def run(cmd: list[str], cwd: Path = HERE) -> tuple[int, str]:
    p = subprocess.run(cmd, cwd=cwd, env=tool_env(), stdout=subprocess.PIPE, stderr=subprocess.STDOUT, text=True, errors="replace")
    return p.returncode, p.stdout


def unit(name: str) -> str:
    if not name.startswith("muldiv"):
        return "-"
    out = f"build/unit_{name}.vvp"
    rc, text = run(["iverilog", "-g2012", "-DNOWAVE", "-s", "tb_muldiv", "-o", out, f"../../cpu/sys/bugs/{name}.sv", "tb_muldiv.sv"])
    if rc:
        raise SystemExit(text)
    rc, text = run(["vvp", "-n", out])
    return "" if rc == 0 else next(t for t in text.splitlines() if "FAIL" in t).split("：", 1)[1]


def one(name: str) -> dict:
    config = "off_m" if name in SLOW else "off_fastmul"
    sim = str(sysview.build(config, Path("build"), monitor=False, bug=name))
    files = [str(f) for f in flow.tests_for(flow.parse(config)[1])]
    row = {"name": name, "why": next(b[4] for b in bugs.BUGS if b[1] == name), "unit": unit(name)}
    for key, options in (("official", ["--lat", "1"]), ("official_random", ["--lat", "1-12", "--busy", "0.3", "--gap", "0.3"])):
        rc, text = run([sim, "--quiet", *options, *files])
        m = re.search(r"FAIL  \S*/(\w+)\.hex", text)
        row[key] = "" if rc == 0 else m.group(1) if m else "抓住"
    rc, text = run([sim, "--random", "400"])
    m = re.search(r"FAIL  种子 (\d+)", text)
    row["random"] = 0 if rc == 0 else int(m.group(1)) if m else -1
    return row


def main() -> int:
    (HERE / "build").mkdir(exist_ok=True)
    with ThreadPoolExecutor(3) as pool:
        rows = list(pool.map(one, PICK))
    if "--json" in sys.argv:
        print(json.dumps(rows, ensure_ascii=False))
        return 0
    for r in rows:
        print(f"{r['name']:<20} 单元：{r['unit'] or '没抓住'}\n{'':<20} 官方：{r['official'] or '没抓住'} / {r['official_random'] or '没抓住'}   随机：{r['random'] or '没抓住'}   {r['why']}")
    return 0


if __name__ == "__main__":
    sys.exit(main())

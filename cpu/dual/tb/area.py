#!/usr/bin/env python3
"""make area：每个模块各要多少个晶体管。数法和 ../../tb/area.py 一样，多了两件事：
退休记录夹在级间寄存器的结构体里，跨过好几个模块，要让综合工具沿着层次把没人用的位去掉（opt_hier）；参数可以从命令行给。

用法：python3 tb/area.py --top core_dual --files "a.sv …" [--set DUAL=0] [--json]
"""
from __future__ import annotations

import argparse
import json
import re
import subprocess
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[2] / "tb"))
from area import pad, short, tool_env  # noqa: E402  （cpu/tb/area.py）

UNUSED = "ret0 ret1 perf"                        # 只给测试台看的输出口


def measure(top: str, files: str, params: list[str]) -> list[dict]:
    """返回每种模块一行：transistors、ff 是它自己的（不含里面的模块），几份合在一起；count 是份数。"""
    chparam = "".join(f" -chparam {k} {v}" for k, v in (p.split("=") for p in params))
    drop = "".join(f"delete -output {top}/w:{n}; " for n in UNUSED.split())
    script = (f"read_verilog -sv {files}; hierarchy -check -top {top}{chparam}; rename -top {top}; proc; {drop}opt_hier; opt_clean -purge; opt_hier; opt_clean -purge; "
              f"synth -top {top}; opt_hier; opt_clean -purge; dfflegalize -cell $_DFF_P_ x; abc -g cmos; opt_clean -purge; stat -tech cmos")
    p = subprocess.run(["yosys", "-p", script], stdout=subprocess.PIPE, stderr=subprocess.STDOUT, text=True, env=tool_env())
    if p.returncode:
        sys.exit(p.stdout[-2000:])
    text = p.stdout[p.stdout.rindex("Printing statistics"):]
    mods = {}                                    # 名字 → (包含下层的晶体管数, 自己的触发器, {下层模块: 例化几次})
    for name, body in re.findall(r"^=== (\S+) ===$(.*?)(?=^===|\Z)", text, re.M | re.S):
        m = re.search(r"transistors.*?:\s*(\d+)", body)
        ff = re.search(r"^\s*(\d+)\s+\$_DFF_P_\s*$", body, re.M)
        subs = body.split(" submodules\n")[1].split("\n\n")[0] if " submodules\n" in body else ""
        mods[name] = (int(m.group(1)), int(ff.group(1)) if ff else 0, {n: int(k) for k, n in re.findall(r"^\s*(\d+)\s+(\S+)\s*$", subs, re.M)})
    uses: dict[str, int] = {}

    def walk(name: str, times: int) -> None:
        uses[name] = uses.get(name, 0) + times
        for sub, k in mods[name][2].items():
            walk(sub, times * k)
    walk(top, 1)
    out: dict[str, dict] = {}
    for name, times in uses.items():
        total, ff, subs = mods[name]
        r = out.setdefault(short(name), {"module": short(name), "transistors": 0, "ff": 0, "count": 0})
        r["transistors"] += times * (total - sum(k * mods[s][0] for s, k in subs.items()))
        r["ff"] += times * ff
        r["count"] += times
    return sorted(out.values(), key=lambda r: -r["transistors"])


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--top", required=True)
    ap.add_argument("--files", required=True)
    ap.add_argument("--set", action="append", default=[])
    ap.add_argument("--json", action="store_true")
    a = ap.parse_args()
    rows = measure(a.top, a.files, a.set)
    if a.json:
        print(json.dumps(rows))
        return 0
    total = sum(r["transistors"] for r in rows)
    print(pad("模块", 18) + pad("晶体管", 10) + pad("占比", 9) + "其中的触发器")
    for r in rows:
        name = "其余" if r["module"] == a.top else r["module"] + (f" × {r['count']}" if r["count"] > 1 else "")
        print(pad(name, 18) + pad(str(r["transistors"]), 10) + pad(f"{100 * r['transistors'] / total:.1f}%", 9) + (str(r["ff"]) if r["ff"] else ""))
    print(pad("合计", 18) + pad(str(total), 19) + str(sum(r["ff"] for r in rows)))
    return 0


if __name__ == "__main__":
    sys.exit(main())

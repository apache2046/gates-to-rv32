#!/usr/bin/env python3
"""处理器的面积花在哪里：每个模块单独综合成 CMOS 的标准门，按每种门的管子数加起来（不算连线）。

用法（由 make area 调用，在处理器自己的目录里运行）：
  python3 ../tb/area.py --top core_single --files "a.sv b.sv …" [--json]
数法和《比较、移位与 ALU》一章相同（Yosys 的 stat -tech cmos）。带使能的触发器拆成“触发器 + 一个选择器”来数。
退休口 ret 只为验证服务，综合之前先把它从端口里去掉，只给它用的逻辑会跟着消失。
"""
from __future__ import annotations

import argparse
import json
import re
import subprocess
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[2] / "tools"))
from env import tool_env  # noqa: E402


def pad(s: str, w: int) -> str:
    return s + " " * max(0, w - sum(2 if ord(c) > 0x2e80 else 1 for c in s))


def measure(top: str, files: str) -> list[dict]:
    script = (f"read_verilog -sv {files}; hierarchy -check -top {top}; proc; delete -output {top}/w:ret; opt_clean -purge; "
              f"synth -top {top}; dfflegalize -cell $_DFF_P_ x; abc -g cmos; opt_clean -purge; stat -tech cmos")
    p = subprocess.run(["yosys", "-p", script], stdout=subprocess.PIPE, stderr=subprocess.STDOUT, text=True, env=tool_env())
    if p.returncode:
        sys.exit(p.stdout[-2000:])
    text = p.stdout[p.stdout.rindex("Printing statistics"):]
    mods = {}                                  # 名字 → (包含下层的晶体管数, 自己的触发器, {下层模块: 例化几次})
    for name, body in re.findall(r"^=== (\S+) ===$(.*?)(?=^===|\Z)", text, re.M | re.S):
        m = re.search(r"transistors.*?:\s*(\d+)", body)
        ff = re.search(r"^\s*(\d+)\s+\$_DFF_P_\s*$", body, re.M)
        subs = body.split(" submodules\n")[1].split("\n\n")[0] if " submodules\n" in body else ""
        mods[name] = (int(m.group(1)), int(ff.group(1)) if ff else 0, {n: int(k) for k, n in re.findall(r"^\s*(\d+)\s+(\S+)\s*$", subs, re.M)})
    # 每个模块一共用了几次：从顶层往下数
    uses: dict[str, int] = {}

    def walk(name: str, times: int) -> None:
        uses[name] = uses.get(name, 0) + times
        for sub, k in mods[name][2].items():
            walk(sub, times * k)
    walk(top, 1)
    # 报告里每个模块的数包含它下面的模块，减掉以后才是自己的；同一个模块带不同参数的几种版本加在一起
    out: dict[str, dict] = {}
    for name, times in uses.items():
        total, ff, subs = mods[name]
        r = out.setdefault(short(name), {"module": short(name), "transistors": 0, "ff": 0, "count": 0})
        r["transistors"] += times * (total - sum(k * mods[s][0] for s, k in subs.items()))
        r["ff"] += times * ff
        r["count"] += times
    return sorted(out.values(), key=lambda r: -r["transistors"])


def short(name: str) -> str:
    """带参数的模块在报告里叫 $paramod\\regfile\\BYPASS=1'1 或 $paramod$<散列>\\regfile，取出原来的名字。"""
    if not name.startswith("$paramod"):
        return name
    part = name.split("\\")
    return part[-1] if name.startswith("$paramod$") else part[1]


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--top", required=True)
    ap.add_argument("--files", required=True)
    ap.add_argument("--json", action="store_true")
    a = ap.parse_args()
    rows = measure(a.top, a.files)
    if a.json:
        print(json.dumps(rows))
        return 0
    total = sum(r["transistors"] for r in rows)
    print(pad("模块", 16) + pad("晶体管", 10) + pad("占比", 9) + "其中的触发器")
    for r in rows:
        name = "其余" if r["module"] == a.top else r["module"] + (f" × {r['count']}" if r["count"] > 1 else "")
        print(pad(name, 16) + pad(str(r["transistors"]), 10) + pad(f"{100 * r['transistors'] / total:.1f}%", 9) + (str(r["ff"]) if r["ff"] else ""))
    print(pad("合计", 16) + pad(str(total), 19) + str(sum(r["ff"] for r in rows)))
    return 0


if __name__ == "__main__":
    sys.exit(main())

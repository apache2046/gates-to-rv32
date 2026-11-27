#!/usr/bin/env python3
"""svcells —— 一个模块被 Yosys 变成了哪些元件。

用法：python3 tools/svcells.py 文件.sv [模块名 …] [--deps a.sv,b.sv] [--json] [--yosys] [--strict]
    不给模块名      文件里的每个模块各算一次
    --deps          还要一起读入的源文件
    --yosys         只看一个模块时用：以“Yosys：…”开头打印，并附上 Yosys 的警告
    --strict        有模块综合不了就以非零状态退出
    --json          给脚本用

做法：只做到“字级”为止（proc + opt + memory），不往下拆成门，这样看到的还是加法器、选择器、触发器这些大块头。
"""
from __future__ import annotations

import json
import re
import subprocess
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from env import tool_env  # noqa: E402

NAMES = {
    "$mux": "二选一", "$pmux": "多选一", "$add": "加法器", "$sub": "减法器", "$alu": "加减法器", "$and": "按位与", "$or": "按位或",
    "$xor": "按位异或", "$xnor": "按位同或", "$not": "取反", "$eq": "相等比较", "$ne": "不等比较", "$lt": "小于比较", "$le": "不大于比较",
    "$gt": "大于比较", "$ge": "不小于比较", "$shl": "左移", "$shr": "右移", "$sshr": "算术右移", "$sshl": "左移", "$shiftx": "按变量取一段",
    "$shift": "移位", "$reduce_or": "全部相或", "$reduce_and": "全部相与", "$reduce_bool": "是否非零", "$reduce_xor": "全部异或",
    "$logic_not": "是否为零", "$logic_and": "逻辑与", "$logic_or": "逻辑或", "$neg": "取负", "$mul": "乘法器",
    "$dff": "触发器", "$dffe": "带使能的触发器", "$sdff": "同步复位的触发器", "$sdffe": "同步复位、带使能的触发器",
    "$sdffce": "同步复位、带使能的触发器", "$adff": "异步复位的触发器", "$adffe": "异步复位、带使能的触发器",
    "$dffsr": "带异步置位和复位的触发器", "$dffsre": "带异步置位和复位、带使能的触发器", "$aldff": "异步置数的触发器",
    "$dlatch": "锁存器", "$adlatch": "带异步复位的锁存器", "$sr": "SR 锁存器",
    "$mem_v2": "存储器", "$memrd_v2": "存储器读口", "$memwr_v2": "存储器写口",
}


def modules(path: Path) -> list[str]:
    return re.findall(r"^module (\w+)", path.read_text(encoding="utf-8"), re.M)


def cells(path: Path, top: str, deps: list[str]) -> dict:
    files = " ".join([*deps, path.name])
    script = f"read_verilog -sv {files}; hierarchy -top {top}; proc; flatten; opt; memory -nomap; opt -mux_undef; check; stat -width"
    r = subprocess.run(["yosys", "-p", script], cwd=path.parent, env=tool_env(), capture_output=True, text=True, timeout=120)
    out = r.stdout + r.stderr
    if r.returncode != 0:
        err = next((t.strip() for t in out.splitlines() if "ERROR" in t), out.strip().splitlines()[-1] if out.strip() else "")
        return {"module": top, "error": err, "cells": []}
    stat = out[out.rindex("Printing statistics"):]
    found = []
    for count, name in re.findall(r"^\s+(\d+)\s+(\$[\w.]+)\s*$", stat, re.M):
        m = re.match(r"(\$[a-z_]+?(?:_v2)?)_(\d+)(?:_(\d+))?$", name)        # $add_8, $pmux_8_4（8 位、4 路）
        kind, width, ways = (m.group(1), int(m.group(2)), int(m.group(3) or 0)) if m else (name, 0, 0)
        if kind == "$scopeinfo":                    # bookkeeping left by flatten, not hardware
            continue
        if kind in ("$shiftx", "$shift"):            # the reported width is that of the index expression: not helpful
            width = 0
        found.append({"type": kind, "width": width, "ways": ways, "count": int(count), "name": NAMES.get(kind, kind)})
    warn = list(dict.fromkeys(t.strip() for t in out.splitlines() if t.startswith("Warning:")))
    return {"module": top, "cells": found, "warnings": warn}


def text(c: dict) -> str:
    if c.get("error"):
        return c["error"]
    if not c["cells"]:
        return "只有连线，没有任何元件"

    def one(x):
        dims = [f"{x['width']} 位"] if x["width"] else []
        if x.get("ways"):
            dims.append(f"{x['ways']} 路")
        return x["name"] + (f"（{'，'.join(dims)}）" if dims else "") + f" × {x['count']}"
    return "，".join(one(x) for x in c["cells"])


def main(argv: list[str]) -> int:
    deps: list[str] = []
    if "--deps" in argv:
        k = argv.index("--deps")
        deps = [d for d in argv[k + 1].split(",") if d]
        del argv[k:k + 2]
    args = [a for a in argv if not a.startswith("--")]
    if not args:
        print(__doc__)
        return 2
    path = Path(args[0]).resolve()
    want = args[1:] or modules(path)
    rows = [cells(path, m, deps) for m in want]
    if "--json" in argv:
        print(json.dumps(rows, ensure_ascii=False))
        return 0
    width = max(len(m) for m in want)
    for c in rows:
        if "--yosys" in argv:              # one module, labelled by the tool instead of the module name
            print("Yosys：" + text(c))
            for w in c.get("warnings", []):
                print("  " + w)
        else:
            print(f"{c['module']:<{width}}  {text(c)}")
    return 1 if "--strict" in argv and any(c.get("error") for c in rows) else 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))

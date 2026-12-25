#!/usr/bin/env python3
"""pipestat —— 流水线的账本：每个程序用了多少个周期，多出来的每一个周期花在了哪里（cpu/pipe 的 make cpi、make perf 调用）。

用法：python3 tools/pipestat.py --vvp build/pv_core_pipe.vvp --out build/cpi [选项] 程序.hex … [--group 名字 a.hex b.hex …]
  --group 名字 …   后面的一批程序合成一行
  --max N          每个程序最多跑多少个周期（默认 200000）
  --save 文件      把这次的账本存下来
  --base 文件      和存下来的那一次逐项比较：周期多了就报 FAIL（性能回归）
  --json           给脚本用
每个程序都要验算：
    周期数 = 指令数 + 4（第一条指令走到 WB 之前的 4 个周期）+ stall 次数 + 2 × 改向次数
（分支提前到 ID 段判定的那颗核，一次改向只赔 1 个周期；这一点从记录里看得出来。）
对不上就报错：说明有周期花在了没想到的地方。
"""
from __future__ import annotations

import json
import subprocess
import sys
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "tools"))
import pipeview  # noqa: E402
import rvsim  # noqa: E402
from env import tool_env  # noqa: E402

KEYS = ("insns", "cycles", "stalls", "redirects")
ZH = {"insns": "指令", "cycles": "周期", "stalls": "stall", "redirects": "改向"}


def measure(opt: dict, hexf: Path) -> dict:
    log = Path(opt["--out"]) / f"{hexf.parent.name}-{hexf.stem}.pipe"
    log.unlink(missing_ok=True)
    subprocess.run(["vvp", "-n", opt["--vvp"], f"+hex={hexf}", f"+pipe={log}", f"+max={opt['--max']}"], capture_output=True, env=tool_env(), stdin=subprocess.DEVNULL)
    d = pipeview.analyse(log.read_text(encoding="utf-8"), rvsim.read_hex(hexf))
    log.unlink()
    insns = sum(1 for r in d["rows"] if "WB" in r["stages"].values())
    return {"insns": insns, "cycles": d["cycles"], "stalls": len(d["stalls"]), "redirects": len(d["redirects"]), "slots": d["slots"]}


def groups_of(args: list[str]) -> list[tuple[str, list[Path]]]:
    groups: list[tuple[str, list[Path]]] = []
    i = 0
    while i < len(args):
        if args[i] == "--group":
            name, files, i = args[i + 1], [], i + 2
            while i < len(args) and args[i] != "--group":
                files.append(Path(args[i]))
                i += 1
            groups.append((name, files))
        else:
            groups.append((Path(args[i]).stem, [Path(args[i])]))
            i += 1
    return groups


def account(opt: dict, rest: list[str]) -> tuple[list[dict], list[str]]:
    """每一组一行账，外加对不上的地方。"""
    rows, bad, slots = [], [], 1

    def one(f: Path):
        try:
            return measure(opt, f)
        except ValueError as exc:
            return str(exc)
    with ThreadPoolExecutor(2) as pool:
        for name, files in groups_of(rest):
            tot = {"name": name, "n": len(files), **dict.fromkeys(KEYS, 0)}
            for f, m in zip(files, pool.map(one, files)):
                if isinstance(m, str):
                    bad.append(f"FAIL  {f.stem}：指令没有照流水线的规则移动。{m}")
                    continue
                slots = m["slots"] if m["redirects"] else slots
                if m["cycles"] != m["insns"] + 4 + m["stalls"] + m["slots"] * m["redirects"]:
                    bad.append(f"FAIL  {f.stem}：{m['cycles']} 个周期 ≠ {m['insns']} + 4 + {m['stalls']} + {m['slots']} × {m['redirects']}")
                for k in KEYS:
                    tot[k] += m[k]
            tot["slots"] = slots
            tot["cpi"] = round(tot["cycles"] / tot["insns"], 3) if tot["insns"] else 0
            rows.append(tot)
    return rows, bad


def label(r: dict) -> str:
    return r["name"] + (f" ×{r['n']}" if r["n"] > 1 else "")


def compare(rows: list[dict], base: list[dict]) -> list[str]:
    """周期变多就算回归；变少了也说一声（该把基准更新了）。"""
    old, out = {r["name"]: r for r in base}, []
    for r in rows:
        b = old.get(r["name"])
        if b is None or b["cycles"] == r["cycles"] and b["insns"] == r["insns"]:
            continue
        why = "、".join(f"{ZH[k]} {b[k]:,} → {r[k]:,}" for k in KEYS if b[k] != r[k])
        out.append(("FAIL  变慢了  " if r["cycles"] > b["cycles"] or r["insns"] != b["insns"] else "变快了  ") + f"{label(r)}：{why}")
    return out


def main(argv: list[str]) -> int:
    opt = {"--vvp": "", "--out": "build/cpi", "--max": "200000", "--save": "", "--base": ""}
    rest, i = [], 0
    while i < len(argv):
        if argv[i] in opt:
            opt[argv[i]] = argv[i + 1]
            i += 1
        elif argv[i] != "--json":
            rest.append(argv[i])
        i += 1
    Path(opt["--out"]).mkdir(parents=True, exist_ok=True)
    rows, bad = account(opt, rest)
    if opt["--save"]:
        Path(opt["--save"]).write_text("[" + ",\n ".join(json.dumps(r, ensure_ascii=False) for r in rows) + "]\n", encoding="utf-8")
    if "--json" in argv:
        print(json.dumps(rows, ensure_ascii=False))
    elif opt["--base"]:
        diff = compare(rows, json.loads(Path(opt["--base"]).read_text(encoding="utf-8")))
        bad += [t for t in diff if t.startswith("FAIL")]
        print("\n".join(t for t in diff if not t.startswith("FAIL")) or f"和 {opt['--base']} 里存着的那次比：" + ("有变化" if bad else "每个程序的周期数都没有变"))
        if not bad:
            print("PASS  性能没有退步")
    else:
        print("程序" + " " * 15 + "指令" + " " * 5 + "周期" + " " * 3 + "stall" + " " * 4 + "改向" + " " * 5 + "CPI")
        for r in rows:
            name = label(r)
            pad = 16 - sum(2 if ord(ch) > 255 else 1 for ch in name)
            print(f"{name}{' ' * max(pad, 1)}{r['insns']:>7}{r['cycles']:>9}{r['stalls']:>8}{r['redirects']:>8}{r['cpi']:>8.2f}")
        if not bad:
            print(f"每一行都满足：周期 = 指令 + 4 × 程序数 + stall + {rows[-1]['slots']} × 改向")
    for line in bad:
        print(line)
    return 1 if bad else 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))

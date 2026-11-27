#!/usr/bin/env python3
"""pipestat —— 流水线的账本：每个程序用了多少个周期，多出来的每一个周期花在了哪里（make cpi 调用）。

用法：python3 tools/pipestat.py --vvp build/tb_pipeview.vvp --out build/cpi [--json] 程序.hex … [--group 名字 a.hex b.hex …]
--group 后面的一批程序合成一行。每个程序都要验算：
    周期数 = 指令数 + 4（第一条指令走到 WB 之前的 4 拍）+ 停顿次数 + 2 × 改向次数
对不上就报错：说明有周期花在了我们没想到的地方。
"""
from __future__ import annotations

import json
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "tools"))
sys.path.insert(0, str(ROOT / "tools" / "book"))
import pipeview  # noqa: E402
from env import tool_env  # noqa: E402


def measure(vvp: str, hexf: Path, out: Path) -> dict:
    log = out / (hexf.stem + ".pipe")
    log.unlink(missing_ok=True)
    subprocess.run(["vvp", "-n", vvp, f"+hex={hexf}", f"+pipe={log}"], capture_output=True, text=True, env=tool_env())
    words = [int(t, 16) for t in hexf.read_text().split()]
    d = pipeview.analyse(log.read_text(), words)
    insns = sum(1 for r in d["rows"] if "WB" in r["stages"].values())
    return {"insns": insns, "cycles": d["cycles"], "stalls": len(d["stalls"]), "redirects": len(d["redirects"])}


def main(argv: list[str]) -> int:
    vvp = argv[argv.index("--vvp") + 1]
    out = Path(argv[argv.index("--out") + 1])
    out.mkdir(parents=True, exist_ok=True)
    as_json = "--json" in argv
    rest = [a for i, a in enumerate(argv) if a not in ("--vvp", "--out", "--json") and argv[i - 1] not in ("--vvp", "--out")]
    groups: list[tuple[str, list[Path]]] = []
    i = 0
    while i < len(rest):
        if rest[i] == "--group":
            name, files, i = rest[i + 1], [], i + 2
            while i < len(rest) and rest[i] != "--group":
                files.append(Path(rest[i]))
                i += 1
            groups.append((name, files))
        else:
            groups.append((Path(rest[i]).stem, [Path(rest[i])]))
            i += 1
    rows, bad = [], 0
    for name, files in groups:
        tot = {"name": name, "n": len(files), "insns": 0, "cycles": 0, "stalls": 0, "redirects": 0}
        for f in files:
            m = measure(vvp, f, out)
            if m["cycles"] != m["insns"] + 4 + m["stalls"] + 2 * m["redirects"]:
                print(f"对不上  {f.stem}：{m['cycles']} 个周期 ≠ {m['insns']} + 4 + {m['stalls']} + 2 × {m['redirects']}")
                bad += 1
            for k in ("insns", "cycles", "stalls", "redirects"):
                tot[k] += m[k]
        tot["cpi"] = round(tot["cycles"] / tot["insns"], 3) if tot["insns"] else 0
        rows.append(tot)
    if as_json:
        print(json.dumps(rows, ensure_ascii=False))
        return 1 if bad else 0
    print("程序" + " " * 15 + "指令" + " " * 5 + "周期" + " " * 4 + "停顿" + " " * 4 + "改向" + " " * 5 + "CPI")
    for r in rows:
        name = r["name"] + (f" ×{r['n']}" if r["n"] > 1 else "")
        pad = 16 - sum(2 if ord(ch) > 255 else 1 for ch in name)
        print(f"{name}{' ' * max(pad, 1)}{r['insns']:>7}{r['cycles']:>9}{r['stalls']:>8}{r['redirects']:>8}{r['cpi']:>8.2f}")
    if not bad:
        print("每一行都满足：周期 = 指令 + 4 × 程序数 + 停顿 + 2 × 改向")
    return 1 if bad else 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))

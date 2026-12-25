#!/usr/bin/env python3
"""八种常犯的错，交给四道防线各跑一遍，看谁抓得到谁（make defences 调用）。

用法：python3 judge/defences.py [--json] [--jobs 2]     填满整张表：8 × 4 格，再加没有改坏的一行
      python3 judge/defences.py --quick                 只看最快的两道：每个错误至少要被一道抓到
改坏的版本在 bugs/，由 bugs/make.py 从参考答案生成；电路其余部分和规范都用参考答案。
"""
from __future__ import annotations

import argparse
import json
import re
import sys
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import judge  # noqa: E402

LAB = judge.LAB
BUGS = [
    ("", "—", "没有改坏的处理器"),
    ("alu__clz0", "Z1", "`clz` 忘了全是 0 的情形"),
    ("alu__minsign", "Z2", "`min`、`max` 只看差的符号位"),
    ("alu__orcb", "Z3", "`orc.b` 的最高字节只看了一位"),
    ("alu__cpop5", "Z4", "`cpop` 的计数器只有 5 位"),
    ("decoder__uses2", "Z5", "`rol`、`ror` 忘了声明要读 rs2"),
    ("decoder__pack", "Z6", "`zext.h` 没有检查 rs2 那一格"),
    ("decoder__rori", "Z7", "`rori` 放行了 6 位的移位量"),
    ("decoder__idle2", "Z8", "`zext.h` 多声明了要读 rs2"),
]
CHECKS = {"official": "官方的 18 个测试", "random": "20 个随机程序", "sweep": "逐条试（65 536 种编码）", "proof": "证明"}


def sources(bug: str) -> list[str]:
    src = {m: f"sol/rtl/{m}.sv" for m in ("alu_pkg", "rv_pkg", "alu", "decoder")}
    if bug:
        src[bug.split("__")[0]] = f"bugs/{bug}.sv"
    return list(src.values())


def cell(job: tuple[str, str]) -> dict:
    """→ {"caught": 真假, "how": 在哪里露的馅}"""
    bug, check = job
    build = LAB / f"build/d_{bug or 'good'}_{check}"                # 每一格各用各的目录：两格同时写一个文件，会互相弄坏
    build.mkdir(parents=True, exist_ok=True)
    if check == "sweep":
        vecs = judge.sweep()
        bad, passed = judge.compare(vecs, judge.exec_answers(sources(bug), build, vecs))
        how = f"放行了 {len(passed)} 种非法编码" if passed else re.sub(r"[：:].*", "", next(iter(bad.values()))) if bad else ""
        if bad and not passed:
            first = next(n for n in bad if n in judge.REF)
            m = re.match(r"(rs1 = \w+)", bad[first])
            how = f"`{first}` 的 {m.group(1)}" if m else "uses_rs2 不对"
        return {"caught": bool(bad or passed), "how": how}
    if check == "proof":
        (build / "rv32i_spec.sv").write_text((judge.ROOT / "cpu/tb/rv_spec.sv").read_text(encoding="utf-8").replace("module rv_spec (", "module rv32i_spec ("), encoding="utf-8")
        ok, folder, _ = judge.sby("exec", "fv_exec", [*sources(bug), f"{build.relative_to(LAB)}/rv32i_spec.sv", "sol/prove/zbb_spec.sv", "judge/fv/rv_spec.sv",
                                                      "judge/exec_path.sv", "judge/fv/fv_exec.sv"], build)
        log = (folder / "logfile.txt").read_text(encoding="utf-8")
        m = re.search(r"Assert failed in fv_exec: (\w+)", log)
        return {"caught": not ok, "how": f"`{m.group(1)}`" if m else ""}
    args = ["zbbtests"] if check == "official" else ["zrandom", "N=20", "SEED=1", "GENFLAGS=--inject 37"]
    r = judge.make(*args, "SOL=1", f"B={build.relative_to(LAB)}", *([f"BUG={bug}"] if bug else []))
    how = ""
    if r.code:
        m = re.search(r"失败的是 (.+)", r.out) or re.search(r"种子 (\d+)：", r.out)
        how = (f"第 {m.group(1)} 个程序" if check == "random" else f"`{'` `'.join(m.group(1).split()[:2])}`") if m else r.last[:40]
    return {"caught": bool(r.code), "how": how}


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--json", action="store_true")
    ap.add_argument("--quick", action="store_true")
    ap.add_argument("--jobs", type=int, default=2)
    a = ap.parse_args()
    checks = ["sweep", "proof"] if a.quick else list(CHECKS)
    jobs = [(b[0], c) for b in BUGS for c in checks]
    with ThreadPoolExecutor(a.jobs) as pool:
        got = dict(zip(jobs, pool.map(cell, jobs)))
    rows = [{"bug": b, "no": no, "what": what, "cells": {c: got[b, c] for c in checks}} for b, no, what in BUGS]
    false = [CHECKS[c] for c in checks if got["", c]["caught"]]
    if a.json:
        print(json.dumps({"checks": {c: CHECKS[c] for c in checks}, "rows": rows}, ensure_ascii=False))
        return 1 if false else 0
    for r in rows[1:]:
        print(f"{r['no']}  {r['what'].replace('`', '')}")
        for c in checks:
            x = r["cells"][c]
            print(f"      {'抓到' if x['caught'] else '漏掉'}  {CHECKS[c]}" + (f"：{x['how'].replace('`', '')}" if x["how"] else ""))
    lost = [r["no"] for r in rows[1:] if not any(x["caught"] for x in r["cells"].values())]
    if false or lost:
        print("FAIL  " + (f"没有改坏的处理器被误报：{'、'.join(false)}　" if false else "") + (f"谁也没抓到：{' '.join(lost)}" if lost else ""))
        return 1
    print(f"PASS  {len(rows) - 1} 个错误都有人抓到；没有改坏的处理器全部通过")
    return 0


if __name__ == "__main__":
    sys.exit(main())

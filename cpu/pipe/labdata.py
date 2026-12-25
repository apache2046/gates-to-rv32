#!/usr/bin/env python3
"""网页部件 pipelab 的数据（make -s labdata 调用）：几个短程序 × 三个开关的八种组合，每一种都真的仿真一遍，打印一行 JSON。

    {"progs": [{id, want: {寄存器: 停机时应有的值}, insns: 应当执行几条}],
     "runs": {程序: {"FSL" 三位的组合: {c 周期数, halt 有没有停下来, n 走完 WB 的条数, s / k / r stall、作废、改向各在哪几个周期,
              rows: [[pc, 指令, 第一次出现的周期, 每个周期在哪一段 "FDXMW", 被作废的周期或 0, 是不是不该执行,
                      [[周期, 第几个操作数, 寄存器, 用的值, 来自, 生产者是第几行, 应当是多少, 对不对], …], 写回的寄存器, 写回的值], …],
              regs: {寄存器: 停机时的值}}}}
“应有的值”由指令集模拟器 rvsim 算，和处理器无关。--check：再用逐条对照（make cosim）核对每一种组合是对是错，两条路的结论必须一致。
"""
import json
import re
import subprocess
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[1]
sys.path.insert(0, str(ROOT / "tools"))
import rvasm  # noqa: E402
import rvsim  # noqa: E402
from env import tool_env  # noqa: E402

PROGS = ["hz_data", "pl_two", "pl_load", "pl_loop", "pl_call"]
LETTER = {"IF": "F", "ID": "D", "EX": "X", "MEM": "M", "WB": "W"}
MAX = 60                                                        # 跑飞的程序看这么多个周期就够了


def make(*args: str) -> subprocess.CompletedProcess:
    return subprocess.run(["make", "-s", *args], cwd=HERE, env=tool_env(), stdin=subprocess.DEVNULL, stdout=subprocess.PIPE, stderr=subprocess.STDOUT, text=True)


def compact(d: dict) -> dict:
    rows = []
    for r in d["rows"]:
        ts = sorted(int(t) for t in r["stages"])
        rows.append([r["pc"], r["text"], ts[0], "".join(LETTER[r["stages"][str(t)]] for t in ts), r["killed"] or 0, int(r["shadow"] and "EX" in r["stages"].values()),
                     [[o["t"], o["k"], rvsim.ABI[o["reg"]], o["val"], o["from"], -1 if o["row"] is None else o["row"], o["want"], int(o["ok"])] for o in r["ops"]],
                     rvsim.ABI[r["rd"]] if r["rd"] else "", r["wb"] or ""])
    return {"c": d["cycles"], "halt": d["cycles"] < MAX, "n": sum(1 for r in rows if "W" in r[3]), "s": d["stalls"], "k": d["kills"], "r": d["redirects"], "rows": rows,
            "regs": {rvsim.ABI[int(k)]: v for k, v in d["regs"].items()}}


progs, runs = [], {p: {} for p in PROGS}
for p in PROGS:
    src = next(f for f in (HERE / f"prog/{p}.s", ROOT / f"cpu/prog/{p}.s") if f.exists())
    sim = rvsim.Sim()
    sim.load_words(rvasm.assemble(src.read_text(encoding="utf-8")).words)
    sim.run(1000)
    progs.append({"id": p, "insns": sim.count, "want": {rvsim.ABI[k]: f"{sim.x[k]:08x}" for k in range(1, 32) if sim.x[k]}})
for combo in range(8):
    f, s, k = combo >> 2 & 1, combo >> 1 & 1, combo & 1
    flags = [f"FORWARD={f}", f"STALL={s}", f"FLUSH={k}"]
    out = make(*(f"pipe-{p}" for p in PROGS), "VIEW=--json", f"PLUS=+max={MAX}", *flags)
    lines = [t for t in out.stdout.split("\n") if t.startswith("{")]
    if len(lines) != len(PROGS):
        sys.exit(f"{flags}：应当有 {len(PROGS)} 份记录，得到 {len(lines)} 份\n{out.stdout[-800:]}")
    for p, line in zip(PROGS, lines):
        runs[p][f"{f}{s}{k}"] = compact(json.loads(line))

if "--check" in sys.argv:
    bad = 0
    for p in PROGS:
        want = next(q["want"] for q in progs if q["id"] == p)
        for combo, run in runs[p].items():
            right = run["halt"] and all(run["regs"].get(r) == v for r, v in want.items()) and all(want.get(r, "00000000") == v for r, v in run["regs"].items())
            res = make(f"run-{p}", f"PLUS=+max={MAX}", *(f"{n}={v}" for n, v in zip(("FORWARD", "STALL", "FLUSH"), combo)))
            passed = res.returncode == 0
            bad += passed != right
            print(f"{'一致  ' if passed == right else '不一致'}  {p:<8} {combo}  部件说{'对' if right else '错'}，make run-{p} 说{'对' if passed else '错'}" + ("" if right else "　" + (re.findall(r"FAIL.*|超时.*|非法指令.*", res.stdout) or [""])[0][:70]))
    print(f"{'FAIL' if bad else 'PASS'}  {len(PROGS) * 8} 种组合，{bad} 种结论不一致")
    sys.exit(1 if bad else 0)
print(json.dumps({"progs": progs, "runs": runs}, ensure_ascii=False, separators=(",", ":")))

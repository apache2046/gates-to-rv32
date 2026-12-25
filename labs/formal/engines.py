"""同一道题交给不同的求解引擎，各要多少处理器时间。

    python3 -B engines.py            真的跑一遍（空闲的机器上几分钟），结果写进 engines.json
    python3 -B engines.py --quick    少查几步，各跑一遍，先量个大概
    python3 -B engines.py --show     只打印 engines.json 里存着的结果
每一格都是单独运行的 sby。不到 10 秒的跑三遍取中位数，更长的只跑一遍；用掉 LIMIT 秒处理器时间还没有答案，就不再等。
"""
from __future__ import annotations

import json
import re
import sys
from pathlib import Path
from statistics import median

import cputime

HERE = Path(__file__).resolve().parent
WORK = HERE / "build" / "engines"
STORE = HERE / "engines.json"
LIMIT = 60
STEPS = 12 if "--quick" in sys.argv else 16
READ = "read_verilog -formal -sv fifo.sv fifo_chk.sv fifo_fv.sv"
READ_INV = "read_slang -D FORMAL -D INVARIANT --no-synthesis-define --top fifo_fv fifo.sv fifo_chk.sv fifo_fv.sv"
BMC = [(e, READ, "") for e in ("smtbmc yices", "smtbmc bitwuzla", "smtbmc boolector", "smtbmc z3", "btor btormc", "abc bmc3")]
JOBS = [  # 题目，模式，深度，设计文件，正确的答案，[(引擎, 读设计的命令, 备注)]
    (f"查 {STEPS} 步，FIFO 是对的", "bmc", STEPS, "fifo.sv", "PASS", BMC),
    ("找错，要走 10 步", "bmc", STEPS, "bugs/fifo_lap.sv", "FAIL", BMC),
    ("证明永远成立", "prove", 6, "fifo.sv", "PASS", [("abc pdr", READ, ""), ("aiger rIC3", READ, ""), ("smtbmc yices", READ_INV, "k 归纳，给了四条不变式")]),
]


def one(job, engine: str, read: str) -> dict:
    title, mode, depth, dut, want, _ = job
    d = WORK / re.sub(r"\W+", "_", f"{mode}_{Path(dut).stem}_{engine}")
    d.mkdir(parents=True, exist_ok=True)
    (d / "x.sby").write_text(f"[options]\nmode {mode}\ndepth {depth}\n[engines]\n{engine}\n[script]\n{read}\nprep -top fifo_fv\n"
                             f"[files]\nfifo.sv {HERE / dut}\n{HERE / 'fifo_chk.sv'}\n{HERE / 'fifo_fv.sv'}\n")
    rc, out, cpu = cputime.run(["sby", "-f", "x.sby"], d, LIMIT)
    m = re.search(r"DONE \((\w+)", out)
    got = "TIMEOUT" if rc is None else m.group(1) if m else "ERROR"
    if got not in (want, "TIMEOUT"):
        sys.exit(f"{title} {engine}：得到 {got}，应当是 {want}\n{out[-1500:]}")
    return {"cpu": cpu, "got": got}


def measure() -> None:
    data = {"limit": LIMIT, "jobs": []}
    for job in JOBS:
        rows = []
        for e, read, note in job[5]:
            runs = [one(job, e, read)]
            while len(runs) < 3 and runs[0]["cpu"] < 10 and "--quick" not in sys.argv:
                runs.append(one(job, e, read))
            rows.append({"engine": e, "note": note, "cpu": round(median(r["cpu"] for r in runs), 2), "ok": runs[0]["got"] == job[4]})
            print(job[0], e, [r["cpu"] for r in runs], runs[0]["got"], file=sys.stderr, flush=True)
        data["jobs"].append({"title": job[0], "rows": rows})
    STORE.write_text(json.dumps(data, ensure_ascii=False, indent=1) + "\n", encoding="utf-8")


def main() -> int:
    if "--show" not in sys.argv:
        measure()
    data = json.loads(STORE.read_text(encoding="utf-8"))
    for job in data["jobs"]:
        print(job["title"])
        for r in sorted(job["rows"], key=lambda r: (not r["ok"], r["cpu"])):
            note = f"  （{r['note']}）" if r["note"] else ""
            print(f"  {r['engine']:<18}" + (f"{r['cpu']:>6.1f} s{note}" if r["ok"] else f"{data['limit']:>4} 秒还没有答案"))
    return 0


if __name__ == "__main__":
    sys.exit(main())

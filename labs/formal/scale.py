"""设计变大一点，求解时间怎么涨？七组题目，每组只变一个参数。

    python3 -B scale.py            真的跑一遍（空闲的机器上十几分钟），结果写进 scale.json
    python3 -B scale.py --quick    每组只试小的几个，各跑一遍，先量个大概
    python3 -B scale.py mul uart   只重新量这几组，其余的保留 scale.json 里原来的
    python3 -B scale.py --show     只打印 scale.json 里存着的结果
不到 10 秒的跑三遍取中位数，更长的只跑一遍；用掉 LIMIT 秒处理器时间还没有答案，就不再等，这一组更大的也不再试。
"""
from __future__ import annotations

import json
import re
import sys
from pathlib import Path
from statistics import median

import cputime

HERE = Path(__file__).resolve().parent
WORK = HERE / "build" / "scale"
STORE = HERE / "scale.json"
QUICK = "--quick" in sys.argv
LIMIT = 20 if QUICK else 120
FV = ["fifo.sv", "fifo_chk.sv", "fifo_fv.sv"]
# 名字: (说明, 参数名, 各个取值, --quick 时取前几个, 顶层, 文件, 模式, 由参数算出深度, 引擎)
SETS = {
    "uart": ("串口发送器，有界检查，看完一整帧", "CPB", [2, 4, 8, 16, 32], 3, "uart_tx", ["uart_tx.sv"], "bmc", lambda n: 10 * n + 4, "smtbmc yices"),
    "width": ("4 深的 FIFO，有界检查 12 步，数据越来越宽", "WIDTH", [1, 8, 32, 128], 3, "fifo_fv", FV, "bmc", lambda n: 12, "smtbmc yices"),
    "depth": ("8 位的 FIFO，有界检查，深到能写满再多几步", "DEPTH", [2, 4, 8, 16], 2, "fifo_fv", FV, "bmc", lambda n: 2 * n + 4, "smtbmc yices"),
    "ram": ("8 位的存储器，归纳证明，只盯任意一个地址", "AW", [4, 8, 12, 16], 3, "ram", ["ram.sv"], "prove", lambda n: 3, "smtbmc yices"),
    "mul": ("进位保存阵列和一个乘号，等价吗", "N", [4, 6, 8, 9, 10, 11, 12], 5, "mul_eq", ["mul_eq.sv"], "bmc", lambda n: 1, "smtbmc bitwuzla"),
    "shift": ("移位相加和一个乘号，bitwuzla", "N", [6, 8, 9, 10, 32], 5, "mul_eq", ["mul_eq.sv"], "bmc", lambda n: 1, "smtbmc bitwuzla"),
    "shifty": ("移位相加和一个乘号，yices", "N", [6, 8, 9, 10, 32], 5, "mul_eq", ["mul_eq.sv"], "bmc", lambda n: 1, "smtbmc yices"),
}


def one(key: str, n: int) -> dict:
    _, param, _, _, top, files, mode, depth, engine = SETS[key]
    more = " -set ARRAY 0" if key.startswith("shift") else ""
    d = WORK / f"{key}_{n}"
    d.mkdir(parents=True, exist_ok=True)
    (d / "x.sby").write_text(f"[options]\nmode {mode}\ndepth {depth(n)}\n[engines]\n{engine}\n[script]\nread_verilog -formal -sv {' '.join(files)}\n"
                             f"chparam -set {param} {n}{more} {top}\nprep -top {top}\n[files]\n" + "".join(f"{HERE / f}\n" for f in files))
    rc, out, cpu = cputime.run(["sby", "-f", "x.sby"], d, LIMIT)
    m = re.search(r"DONE \((\w+)", out)
    got = "TIMEOUT" if rc is None else m.group(1) if m else "ERROR"
    if got not in ("PASS", "TIMEOUT"):
        sys.exit(f"{key} {param}={n}：{got}\n{out[-1500:]}")
    return {"cpu": cpu, "got": got}


def measure() -> None:
    chosen = [k for k in SETS if k in sys.argv[1:]] or list(SETS)
    data = json.loads(STORE.read_text(encoding="utf-8")) if STORE.exists() and len(chosen) < len(SETS) else {"sets": {}}
    for key in chosen:
        title, param, ns, few, _, _, _, depth, _ = SETS[key]
        rows = []
        for n in ns[:few] if QUICK else ns:
            runs = [one(key, n)]
            while len(runs) < 3 and runs[0]["cpu"] < 10 and not QUICK:
                runs.append(one(key, n))
            rows.append({"n": n, "steps": depth(n), "cpu": round(median(r["cpu"] for r in runs), 2), "ok": runs[0]["got"] == "PASS"})
            print(key, param, n, [r["cpu"] for r in runs], runs[0]["got"], file=sys.stderr, flush=True)
            if not rows[-1]["ok"]:
                break
        data["sets"][key] = {"title": title, "param": param, "limit": LIMIT, "rows": rows}
        STORE.write_text(json.dumps(data, ensure_ascii=False, indent=1) + "\n", encoding="utf-8")


def main() -> int:
    if "--show" not in sys.argv:
        measure()
    data = json.loads(STORE.read_text(encoding="utf-8"))
    for key, s in data["sets"].items():
        print(s["title"])
        for r in s["rows"]:
            steps = f"{r['steps']:>4} 步" if key in ("uart", "depth") else ""
            print(f"  {s['param']} = {r['n']:<4}{steps}" + (f"{r['cpu']:>9.1f} s" if r["ok"] else f"   {s['limit']} 秒还没有答案"))
    return 0


if __name__ == "__main__":
    sys.exit(main())

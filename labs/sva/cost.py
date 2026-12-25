"""断言让仿真慢多少：几种配置各跑几遍，取处理器时间最短的一次。

    python3 -B cost.py            量一遍，结果写进 cost.json（make cost 会先编译好 build/v_cost_*）
    python3 -B cost.py --show     只打印上次量的结果
"""
import json
import os
import subprocess
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
STORE = HERE / "cost.json"
N, REPEAT = 4_000_000, 7
RUNS = [("什么都不挂", "none", []), ("7 条并发断言", "sva", []), ("2 个 hs_checker 加 fifo_chk（11 条断言）", "reg", []),
        ("同上，运行时用 +verilator+noassert 关掉", "reg", ["+verilator+noassert"]), ("同上，编译时用 --no-assert 去掉", "off", [])]


def cpu(cmd: list[str]) -> float:
    a = os.times()
    subprocess.run(cmd, cwd=HERE, check=True, stdout=subprocess.DEVNULL)
    b = os.times()
    return b.children_user - a.children_user


def main() -> int:
    if "--show" not in sys.argv:
        best = [min(cpu([f"build/v_cost_{tag}/sim", f"+n={N}", *extra]) for _ in range(REPEAT)) for _, tag, extra in RUNS]
        STORE.write_text(json.dumps([{"name": name, "ns": round(t / N * 1e9, 1)} for (name, _, _), t in zip(RUNS, best)], ensure_ascii=False, indent=1) + "\n",
                         encoding="utf-8")
    rows = json.loads(STORE.read_text(encoding="utf-8"))
    base = rows[0]["ns"]
    print("一个 16 深的 FIFO，每仿真一个时钟周期用多少处理器时间（Verilator，跑 7 遍取最短）")
    for r in rows:
        print(f"{r['ns']:>8.1f} ns   {r['ns'] / base:4.2f} 倍   {r['name']}")
    return 0


if __name__ == "__main__":
    sys.exit(main())

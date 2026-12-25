"""几组对照实验。每个设计先仿真确认是对的，再布 5 颗种子，取中位数。

    python3 study.py mac       同一个 a × b + c 的四个版本：不切、切两段、切三段、两份并排
    python3 study.py ways      五种提速办法，每种一对“改之前、改之后”
    python3 study.py cuts      同一个乘法切成 1 到 5 段
    python3 study.py share     几个设计里最慢的那条路，时间各花在哪

每行的意思：最高频率 · latency（周期数，折合多少 ns）· 每秒做完多少组 · 逻辑单元数 · 用到的触发器数。
"""
import re
import subprocess
import sys

import pnr

SEEDS = 5

# 源文件, 顶层, 仿真命令, 每个周期进几组
MAC = {
    "不切":     (["mac1.sv"], "mac", ["sim-mac", "DUT=mac1.sv"], 1),
    "切两段":   (["mac2.sv"], "mac", ["sim-mac", "DUT=mac2.sv"], 1),
    "切三段":   (["mac3.sv"], "mac", ["sim-mac", "DUT=mac3.sv"], 1),
    "两份并排": (["mac1.sv", "mac_x2.sv"], "mac_x2", ["sim-mac_x2"], 2),
}
WAYS = [
    ("换结构", "八个数里最大的：一个接一个比", (["max8_chain.sv"], "max8", ["sim-max8", "DUT=max8_chain.sv"], 1),
     "淘汰赛，两两比", (["max2.sv", "max8_tree.sv"], "max8", ["sim-max8", "DUT=max8_tree.sv"], 1)),
    ("平衡", "淘汰赛切两段，三轮都在第一段", (["max2.sv", "max8_lop.sv"], "max8", ["sim-max8", "DUT=max8_lop.sv"], 1),
     "第一段两轮，第二段一轮", (["max2.sv", "max8_bal.sv"], "max8", ["sim-max8", "DUT=max8_bal.sv"], 1)),
    ("插流水", "a × b + c，不切", MAC["不切"], "切三段", MAC["切三段"]),
    ("并行", "a × b + c，一份", MAC["不切"], "两份并排", MAC["两份并排"]),
    ("放宽功能", "64 位计数器，一次加完", (["cnt64.sv"], "cnt64", ["sim-cnt64"], 1),
     "高一半晚一个周期", (["cnt64_late.sv"], "cnt64", ["sim-cnt64", "DUT=cnt64_late.sv", "PLUS=+late"], 1)),
]
SHARE = [("8 位计数器", ["../clocked/counter.sv"], "counter", "-set W 8"), ("32 位计数器", ["../clocked/counter.sv"], "counter", "-set W 32"),
         ("八选最大，淘汰赛", ["max2.sv", "max8_tree.sv"], "max8", ""), ("16 位乘法", ["mulreg.sv"], "mulreg", ""),
         ("16 位乘法，切一刀", ["mulpipe.sv"], "mulpipe", "")]
cache: dict[tuple, dict] = {}


def simulate(args: list[str]) -> int:
    """仿真，确认功能对，顺便取出测试台量到的 latency；测试台没有报 latency 的（计数器）返回 0。"""
    p = subprocess.run(["make", "-s", *args], stdout=subprocess.PIPE, stderr=subprocess.STDOUT, text=True)
    if p.returncode or "PASS" not in p.stdout:
        sys.exit(f"仿真没有通过：make {' '.join(args)}\n{p.stdout}")
    m = re.search(r"latency (\d+) 个周期", p.stdout)
    return int(m.group(1)) if m else 0


def measure(d: tuple) -> dict:
    files, top, sim, per_cycle = d
    if tuple(files) not in cache:
        r = dict(pnr.median(pnr.run(files, top, seeds=SEEDS)))
        r["lat"] = simulate(sim)
        r["rate"] = r["fmax"] * per_cycle
        cache[tuple(files)] = r
    return cache[tuple(files)]


def row(r: dict) -> str:
    lat = f"latency {r['lat']} 个周期 {r['lat'] * r['total']:5.1f} ns  " if r["lat"] else ""
    return f"{r['fmax']:6.1f} MHz  {lat}每秒 {r['rate']:5.1f} 百万组  {r['lc']:4d} LC  {r['ff']:3d} FF"


def main() -> int:
    what = sys.argv[1] if len(sys.argv) > 1 else ""
    if what == "mac":
        for name, d in MAC.items():
            print(f"{name}\n    {row(measure(d))}", flush=True)
    elif what == "ways":
        for way, n1, d1, n2, d2 in WAYS:
            print(f"{way}\n    {row(measure(d1))}  {n1}\n    {row(measure(d2))}  {n2}", flush=True)
    elif what == "cuts":
        simulate(["sim-mulcut"])                     # 五种切法一起验证，也确认了 S 段的结果隔 S + 1 个沿出来
        for s in range(1, 6):
            r = dict(pnr.median(pnr.run(["mulcut.sv"], "mulcut", f"-set S {s}", SEEDS)))
            r["lat"], r["rate"] = s + 1, r["fmax"]
            print(f"{s} 段\n    {row(r)}", flush=True)
    elif what == "share":
        for name, files, top, params in SHARE:
            r = pnr.median(pnr.run(files, top, params, SEEDS))
            print(f"{name}\n    {pnr.line(r)}  穿过 {r['levels']} 级逻辑", flush=True)
    else:
        print(__doc__)
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main())

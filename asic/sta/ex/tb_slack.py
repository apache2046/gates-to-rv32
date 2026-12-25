"""检查练习 slack：先对四个手算过的例子，再和 OpenSTA 在 mul2 上的报告比，最后随机试 500 组。"""
import importlib.util
import random
import re
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(HERE))
import sta  # noqa: E402

spec = importlib.util.spec_from_file_location("mine", sys.argv[1])
mine = importlib.util.module_from_spec(spec)
spec.loader.exec_module(mine)

KEYS = ("T", "tcq", "su", "hold", "slow", "fast", "skew", "unc", "cycles", "back")
bad = 0


def expect(name: str, p: dict, want: tuple[float, float]) -> None:
    global bad
    try:
        got = tuple(float(x) for x in mine.slack(**p))
    except Exception as e:                      # noqa: BLE001 - 把学生代码里的错误原样告诉他
        print(f"  {name}：你的函数报错了：{type(e).__name__}：{e}")
        print("FAIL  slack")
        sys.exit(1)
    for what, g, w in zip(("建立时间", "保持时间"), got, want):
        if abs(g - w) > 1e-3:
            bad += 1
            if bad <= 4:
                print(f"  {name}，{what}：得到 {g:.3f}，应当是 {w:.3f}    " + "，".join(f"{k}={p[k]}" for k in KEYS if k in p))


base = {"T": 5.0, "tcq": 0.3, "su": 0.1, "hold": 0.05, "slow": 3.6, "fast": 0.2}
expect("基本的一条", base, (1.0, 0.45))
expect("终点的时钟晚 0.4", {**base, "skew": 0.4}, (1.4, 0.05))
expect("不确定度 0.2", {**base, "unc": 0.2}, (0.8, 0.25))
expect("两个周期，hold 搬回 1 个", {**base, "slow": 8.0, "cycles": 2, "back": 1}, (1.6, 0.45))

# OpenSTA 在两个周期的乘法上给出的数：从它的报告里取出每一项，slack 也照它的
a = sta.options(["mul2", "--recipe", "area"])
net = sta.netlist("mul2", a)
for mode, cycles, back in (("none", 1, 0), ("setup", 2, 0), ("both", 2, 1)):
    out = sta.run(f"ex_slack_{mode}", ["set T 5", f"set MODE {mode}", f"read_liberty {sta.pdks.corner_file(sta.P, 'tt')}", f"read_verilog {sta.ROOT / net['verilog']}", "link_design mul2",
                                       f"source {HERE / 'mcp.tcl'}"])
    late, early = (out.split("保持时间 ──")[0], out.split("保持时间 ──")[1])
    num = lambda t, rx: float(re.search(rx, t, re.M).group(1))
    p = {"T": 5.0, "tcq": 0.0, "su": -num(late, r"(-?[\d.]+) +-?[\d.]+ +library setup time"), "hold": num(early, r"(-?[\d.]+) +-?[\d.]+ +library hold time"),
         "slow": num(late, r"([\d.]+)   data arrival time"), "fast": num(early, r"([\d.]+)   data arrival time"), "cycles": cycles, "back": back}
    expect(f"OpenSTA 的 mul2（{mode}）", p, (num(late, r"(-?[\d.]+)   slack"), num(early, r"(-?[\d.]+)   slack")))

rnd = random.Random(7)
for _ in range(500):
    u = lambda lo, hi: round(rnd.uniform(lo, hi), 3)
    n = rnd.choice((1, 1, 1, 2, 3))
    p = {"T": u(1, 12), "tcq": u(0.1, 0.6), "su": u(0.02, 0.3), "hold": u(-0.1, 0.2), "slow": u(0.5, 12), "fast": u(0, 0.5), "skew": u(-0.5, 0.5), "unc": u(0, 0.3), "cycles": n,
         "back": rnd.randrange(n)}
    edge = (p["cycles"] - 1 - p["back"]) * p["T"]
    expect("随机", p, (p["cycles"] * p["T"] - p["unc"] + p["skew"] - p["su"] - p["slow"] - p["tcq"], p["tcq"] + p["fast"] - p["hold"] - p["unc"] - p["skew"] - edge))

print(f"FAIL  slack：有 {bad} 个数不对" if bad else "PASS  slack：手算的例子、OpenSTA 的三份报告、500 组随机数都对得上")
sys.exit(1 if bad else 0)

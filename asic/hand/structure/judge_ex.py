"""检查练习：python3 judge_ex.py 名字 目录（ex 或 sol）。make ex-NAME 用的就是它。

先检查功能，再量面积；全部合格最后一行是 PASS。只看结果，不管你用什么办法做到，比参考答案更好也算通过。
"""
from __future__ import annotations

import importlib.util
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path[:0] = [str(HERE), str(HERE.parent / "lib")]
import cellnet as C  # noqa: E402
import helper  # noqa: E402
import judge as J  # noqa: E402
import lfsr  # noqa: E402
import mod3  # noqa: E402

RTL = "asic/hand/structure/"
good = True


def verdict(ok: bool, text: str) -> bool:
    global good
    good &= bool(ok)
    print(("  ok    " if ok else "  不对  ") + text, flush=True)
    return bool(ok)


def module(name: str, d: str):
    spec = importlib.util.spec_from_file_location(name, HERE / d / f"{name}.py")
    m = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(m)
    return m


def area(rows: list[dict], limit: float, first: str) -> None:
    r = min(rows, key=lambda r: (r["area"], r["delay"]))
    verdict(r["area"] <= limit + 0.01, f"{rows[0]['runs']} 次综合里最小的 {r['area']:.0f} µm²，{r['delay']:.0f} ps（面积不超过 {limit:.0f}；{first}）")


def fn4(d: str) -> None:
    n = C.Net("fn4", a=("input", 1), b=("input", 1), c=("input", 1), d=("input", 1), y=("output", 1))
    n.y[0] = module("fn4", d).build(n, n.a[0], n.b[0], n.c[0], n.d[0])
    m = n.module()
    bad = J.check(m, lambda v: {"y": 0x2AAE >> (v["a"] | v["b"] << 1 | v["c"] << 2 | v["d"] << 3) & 1}, 400)
    if verdict(bad is None, bad or "16 种输入全对"):
        k = round(C.area(m) / 1.2512)
        verdict(k <= 12, f"{k} 格，{C.area(m):.2f} µm²（不超过 12 格）")


def crc24(d: str) -> None:
    def spec(v):
        s = v["crc"] ^ v["data"] << 16
        for _ in range(8):
            s = s << 1 ^ (0x1864CFB if s >> 23 & 1 else 0)
        return {"next": s & 0xFFFFFF}
    rows = helper.tries("crc24", HERE / d / "crc24.sv")
    r = min(rows, key=lambda r: (r["area"], r["delay"]))
    bad = J.check(r["net"], spec, 3000)
    ok, say = (False, bad) if bad else J.prove(r["net"], RTL + "ex/orig/crc24.sv", "crc24")
    if verdict(ok, "和一位一位算的 RTL 证明等价" if ok else say):
        area(rows, 460, "从循环写法出发，综合 604 次，最小 490")


def tick1000(d: str) -> None:
    rows = helper.tries("tick", HERE / d / "tick1000.sv")
    r = min(rows, key=lambda r: (r["area"], r["delay"]))
    ok, say = lfsr.whole_ring(r["net"], 1000)
    if verdict(ok, say):
        area(rows, 310, "倒着数的那份是 338")


def rem5(d: str) -> None:
    rows = helper.tries("rem5", HERE / d / "rem5.sv")
    r = min(rows, key=lambda r: (r["area"], r["delay"]))
    bad = J.check(r["net"], lambda v: {"r": v["x"] % 5}, 1 << 16)
    n = 1 << 16
    x = [sum(1 << k for k in range(n) if k >> i & 1) for i in range(16)]
    ok = bad is None and J.value(r["net"], {"x": x}, (1 << n) - 1)["r"] == [sum(1 << k for k in range(n) if k % 5 >> i & 1) for i in range(3)]
    if verdict(ok, bad or "65536 种输入全对"):
        area(rows, 420, "从百分号出发，综合 604 次，最小 454")


def bench(d: str) -> None:
    right = module("bench", d).right
    body = {"没有错": "3'(x % 16'd5)", "只在 x = 48879 时错": "x == 16'hbeef ? 3'd0 : 3'(x % 16'd5)", "十六进制写成 f?07、余数是 4 时错": "(&x[15:12] && x % 16'd5 == 16'd4 && x[7:0] == 8'h07) ? 3'd0 : 3'(x % 16'd5)", "x 比 65532 大时错": "x > 16'd65532 ? 3'd1 : 3'(x % 16'd5)"}
    for say, e in body.items():
        f = C.ROOT / "asic/hand/build/structure/bench.sv"
        f.parent.mkdir(parents=True, exist_ok=True)
        f.write_text(f"module rem5 (input logic [15:0] x, output logic [2:0] r);\n    assign r = {e};\nendmodule\n", encoding="utf-8")
        m = J.tool("ex_bench", [str(f.relative_to(C.ROOT))], "rem5", "area", 5000)
        got = bool(right(m))
        verdict(got == (say == "没有错"), f"{say}的那份，你的裁判说{'对' if got else '不对'}")
    m["ports"] = {**m["ports"], "r": {**m["ports"]["r"], "bits": m["ports"]["r"]["bits"][:2]}}
    try:
        said = bool(right(m))
    except Exception:                                        # noqa: BLE001  （裁判自己出错，也算没有放过）
        said = False
    verdict(not said, "少了一位输出的那份，你的裁判说" + ("对" if said else "不对"))


def rem7(d: str) -> None:
    m = module("rem7", d).build()
    ok, say = mod3.all_inputs(m, 7)
    if verdict(ok, say):
        a, t = C.area(m), J.timing(m)
        verdict(a <= 800, f"面积 {a:.0f} µm²（不超过 800；百分号那份，工具最小做到 1176）")
        verdict(t <= 4000, f"延迟 {t:.0f} ps（不超过 4000）")
        print(f"          面积 × 延迟 = {a * t / 1e6:.2f} µm²·ns，参考答案是 1.98。越小越好，没有上限")


if __name__ == "__main__":
    name, folder = sys.argv[1:3]
    run = {"fn4": fn4, "crc24": crc24, "tick1000": tick1000, "rem5": rem5, "bench": bench, "rem7": rem7}[name]
    try:
        run(folder)
    except (RuntimeError, SyntaxError, AttributeError, NameError, TypeError, ValueError) as e:            # 写错了语法、单元名字、线的个数
        verdict(False, f"没有跑起来：{str(e)[-500:]}")
    print(f"PASS  {name}" if good else f"FAIL  {name}")
    sys.exit(not good)

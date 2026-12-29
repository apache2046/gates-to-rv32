#!/usr/bin/env python3
"""两种乘法器的版图：同样的搭法、同样的摆放程序、同样的填充，只差全加器。

    python3 mul_layout.py own|fast|fa_1 [填充 %] [--mine | --tool]        --mine（默认）用 ../lib/place.py 的局部搜索摆，--tool 交给布局布线工具
    python3 mul_layout.py table                                       做好的都列出来
    python3 mul_layout.py ruler                                       库里的 fa_1 也用自己量的表，延迟差多少
    python3 mul_layout.py sign 名字                                   签核

网表由 mul.py 的 pair() 挑：fa_1 的取面积 × 延迟最小的，自己的取不比它慢的里面最小的。fast 是自己的另一份：不调极性，
反相器多一些，面积乘延迟最小。都存在 build/mul/，不每次重找。
"""
from __future__ import annotations

import argparse
import json
import re
import sys

import own
import cellnet as C
import judge as J
import mul
import place
import pnr

NETS = own.HERE / "build" / "mul"


def netlist(kind: str) -> dict:
    f = NETS / f"{kind}.json"
    if not f.exists() or f.stat().st_mtime < (own.HERE / "mul.py").stat().st_mtime:
        NETS.mkdir(parents=True, exist_ok=True)
        for k, (area, delay, knob, m) in mul.pair().items():
            print(f"{k}：{area:.0f} µm²，{delay:.0f} ps（单列 {knob[0]}，种子 {knob[1]}）", flush=True)
            (NETS / f"{k}.json").write_text(json.dumps(m), encoding="utf-8")
        area, delay, knob, m = mul.best("own", 0)
        print(f"fast：{area:.0f} µm²，{delay:.0f} ps（单列 {knob[0]}，种子 {knob[1]}）", flush=True)
        (NETS / "fast.json").write_text(json.dumps(m), encoding="utf-8")
    m = json.loads(f.read_text(encoding="utf-8"))
    say = J.check(m, lambda v: {"p": v["a"] * v["b"]}, n=3000)
    if say:
        sys.exit(f"{f} 里的网表算错了：{say}")
    return m


def shape(m: dict, fill: float) -> tuple[int, int]:
    """差不多方的一块：行数、每行几格。井抽头也占地方，算在填充以外。"""
    need = sum(pnr.widths()[c["type"]] for c in m["cells"].values()) / fill
    rows = round((need * pnr.SITE / pnr.ROW) ** 0.5)
    return rows, -(-int(need) // rows) + 1


def run(kind: str, fill: float, who: str, threads: int, seeds=(1, 2, 3)) -> dict:
    m = netlist(kind)
    rows, sites = shape(m, fill)
    name = f"handcell_mul_{kind}_{who}_{round(100 * fill)}"
    print(f"{name}：{len(m['cells'])} 个单元，{rows} 行 × {sites} 格 = {rows * sites * pnr.SITE * pnr.ROW:.0f} µm²", flush=True)
    if who == "tool":
        return own.route({"name": name, "net": m, "rows": rows, "sites": sites, "period": 4000, "repair": False, "threads": threads})
    best = None
    for seed in seeds:                                                         # 两种起点，几个种子，留估算最快的一个
        for start in ("by_bits", "by_flow"):
            b = place.Block(m, rows, sites)
            getattr(b, start)()
            b.search(4_000_000, 8.0, 0.05, seed)
            for _ in range(4):                                                 # 慢的线拉紧一点，再搜
                b.reweigh()
                b.search(1_500_000, 2.0, 0.05, seed)
            key = b.delay()
            if best is None or key < best[0]:
                best = key, b, start, seed
    print(f"  估算 {best[0]:.0f} ps，线长 {best[1].wire() / 1000:.1f} mm（{best[2]}，种子 {best[3]}）", flush=True)
    return own.route(best[1].case(name, threads=threads, period=4000))


def table() -> None:
    """功耗不在这里列：布线脚本里的功耗是按估计的翻转率算的，真的翻转率见 power.py。"""
    who = {"mine": "局部搜索", "tool": "工具"}
    print(f"{'全加器':<14}{'谁来摆':<8}{'单元':>6}{'占地 µm²':>10}{'填充':>6}{'延迟 ps':>9}{'线长 mm':>8}{'违例':>5}")
    for d in sorted(pnr.OUT.glob("handcell_mul_*")):
        if (d / "result.json").exists():
            r = json.loads((d / "result.json").read_text(encoding="utf-8"))
            kind, w = re.match(r"handcell_mul_(own|fast|fa_1)_(mine|tool)_", d.name).groups()
            print(f"{ {'own': '自己画的，小', 'fast': '自己画的，快', 'fa_1': '库里的 fa_1'}[kind]:<12}{who[w]:<8}" + ("  没有做成：" + r["error"] if "error" in r else f"{r['cells']:>6}{r['core']:>10.0f}{100 * r['util']:>7.0f}%{r['delay']:>9.0f}{r['wire'] / 1000:>9.1f}{r['drc']:>6}"))


def ruler() -> None:
    """自己画的全加器只有自己量的表。库里的 fa_1 两种表都有：换过去，看结论会不会变。"""
    import power
    ours = power.ours()
    for d in sorted(pnr.OUT.glob("handcell_mul_fa_1_*")):
        top = re.search(r"^link_design (\S+)", (d / "run.tcl").read_text(encoding="utf-8"), re.M)[1]
        ps = []
        for lib in (C.LIB["tt"], ours):
            (NETS / "ruler.tcl").write_text(f"read_liberty {lib}\nread_verilog {d / 'out.v'}\nlink_design {top}\nread_spef {d / 'net.spef'}\ncreate_clock -name c -period 10\nset_input_delay 0 -clock c [all_inputs]\n"
                                            "set_output_delay 0 -clock c [all_outputs]\nset_input_transition 0.1 [all_inputs]\nset_load 0.005 [all_outputs]\n"
                                            "puts \"DELAY [expr 10000 - 1000 * [get_property [lindex [find_timing_paths -path_delay max] 0] slack]]\"\nexit\n", encoding="utf-8")
            out = power.F.sh([J.STA if J.STA.exists() else J.VENV_STA, "-no_splash", "-exit", "ruler.tcl"], NETS)
            ps.append(float(re.search(r"DELAY ([\d.]+)", out)[1]))
        print(f"{d.name}：fa_1 用代工厂的表 {ps[0]:.0f} ps，用自己量的表 {ps[1]:.0f} ps，差 {100 * (ps[1] / ps[0] - 1):+.1f}%")


if __name__ == "__main__":
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("what")
    ap.add_argument("rest", nargs="*")
    ap.add_argument("--tool", action="store_true")
    ap.add_argument("--mine", action="store_true")
    ap.add_argument("--threads", type=int, default=2)
    a = ap.parse_args()
    if a.what == "table":
        table()
    elif a.what == "ruler":
        ruler()
    elif a.what == "sign":
        for n in a.rest:
            r = own.sign(n)
            print(own.verdict(n, r), flush=True)
    else:
        r = run(a.what, float(a.rest[0]) / 100 if a.rest else 0.90, "tool" if a.tool else "mine", a.threads)
        print(pnr.HEAD)
        print(pnr.line(r))
        sys.exit("error" in r)

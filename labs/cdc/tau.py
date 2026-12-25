#!/usr/bin/env python3
"""用 ngspice 量出 sky130 的触发器 dfxtp_1 从亚稳态里出来有多快：时间常数 τ 和窗口 T_W（make tau）。

    python3 tau.py              三个工艺角都量一遍，和 tau.json 里存着的数对照
    python3 tau.py --write      把量到的数写进 tau.json（mtbf.py 和网页上的计算器用它）

办法（和 Chen 等人 2010 年的论文、Golson 2014 年的论文一样）：D 从 1 变 0，一点点往时钟沿推近。离临界点越近，Q 出来得越晚。
把“离临界点多远”取对数，画成横轴，“Q 比平时晚多久”画成纵轴，得到一条直线：
    斜率               −τ
    晚 0 ps 的那一点    窗口的一半（临界点两边各有一半，这里只看得见存对了的那一边，另一边按对称算）
要先装好 ngspice 和晶体管模型，见“晶体管级仿真”一章；没有装也不要紧，后面的计算用 tau.json 里存好的数。
"""
from __future__ import annotations

import json
import math
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[1]
sys.path[:0] = [str(ROOT / "asic" / "spice"), str(ROOT / "tools")]

CORNERS = {"tt": (1.80, 25), "ss": (1.60, 100), "ff": (1.95, -40)}       # 电压、温度，和三份 .lib 一致
FIRST, EDGE = 0.6, 3.0                  # 第一个时钟沿把触发器置成 1；第二个沿（3 ns）才是要考察的
RAMP = 0.01 / 0.6                       # 10 ps 的转换时间（20% – 80%）对应的整段斜坡，ns
GAPS = [600.0, 1.0, 1 / 4, 1 / 16, 1 / 64, 1 / 256]       # 比临界点早这么多 ps；600 ps 等于没有任何为难


def delays(offsets: list[float], corner: str) -> list[float]:
    """D 比时钟沿早 offsets 那么多 ps 时，时钟到 Q 的延迟（ps）；没有存进新值的是 nan。"""
    from spicelib import LIB, deck, run
    vdd, temp = CORNERS[corner]
    h, mid, half = RAMP / 2, (FIRST + EDGE) / 2, vdd / 2
    ctl = ["option reltol=1e-4 abstol=1e-13 vntol=1e-7"]
    for ts in offsets:
        t0 = EDGE - ts / 1000 - h
        ctl += [f"alter @vd[pulse] = [ {vdd} 0 {t0:.12f}n {RAMP}n {RAMP}n 100n 200n ]", f"tran 1p {EDGE + 4}n 0 5p", "let d = -1",
                f"meas tran d trig v(clk) val={half} rise=2 targ v(q) val={half} fall=last td={EDGE - 0.1}n",
                f"meas tran e find v(q) at={EDGE + 3.9}n", 'echo "ROW $&d $&e"', "destroy all"]
    clock = " ".join(f"{t:.6f}n {v}" for t, v in ((0, 0), (FIRST - h, 0), (FIRST + h, vdd), (mid - h, vdd), (mid + h, 0), (EDGE - h, 0), (EDGE + h, vdd)))
    net = deck(f"vclk clk 0 pwl({clock})", f"vd d 0 pulse({vdd} 0 5n {RAMP}n {RAMP}n 100n 200n)",
               f"x1 0 vdd clk d vdd q 0 {LIB}dfxtp_1", "cq q 0 0.5f", control=ctl, corner=corner, temp=temp, vdd=vdd, title="dfxtp_1：量 τ")
    return [d * 1e12 if e < half and d > 0 else math.nan for d, e in run(net, f"tau_{corner}", may_miss=True).rows("ROW")]


def library(corner: str) -> dict:
    """平时的时钟到输出、建立时间（ps）：查工艺库，和综合、静态时序分析用的是同一组数。"""
    import libview
    import pdks
    m = {k: v for k, (_, v) in libview.point(libview.load(pdks.corner_file(pdks.get("sky130"), corner)), "dfxtp_1").items()}
    return {"tcq": round(1000 * max(m["clk_to_q_rise"], m["clk_to_q_fall"])), "tsu": round(1000 * max(m["setup_rise"], m["setup_fall"]))}


def measure(corner: str) -> dict:
    lo, hi = -50.0, 600.0               # 提前 lo 存不进去，提前 hi 存得进去；每轮同时试 6 个点，把范围缩到 1/7
    while hi - lo > 1e-5:
        xs = [lo + (hi - lo) * k / 7 for k in range(1, 7)]
        ok = [not math.isnan(d) for d in delays(xs, corner)]
        k = ok.index(True) if True in ok else 6
        lo, hi = (xs[k - 1] if k else lo), (xs[k] if k < 6 else hi)
    ds = delays([hi + g for g in GAPS], corner)
    late = [d - ds[0] for d in ds[1:]]                      # 比平时晚多少
    pts = [(math.log(g), y) for g, y in zip(GAPS[2:], late[1:])]        # 离临界点 1 ps 的那一点还不够近，不在直线上，不用它
    n, sx, sy = len(pts), sum(x for x, _ in pts), sum(y for _, y in pts)
    slope = (n * sum(x * y for x, y in pts) - sx * sy) / (n * sum(x * x for x, _ in pts) - sx * sx)
    b = (sy - slope * sx) / n
    off = max(abs(y - slope * x - b) for x, y in pts)
    if slope > 0 or off > -0.1 * slope:
        sys.exit(f"{corner}：这几点不在一条直线上（最远的差 {off:.0f} ps），临界点没有找准：{late}")
    return {"tau": round(-slope, 1), "tw": round(2 * math.exp(-b / slope), 1), **library(corner), "limit": round(hi, 3),
            "late": [[g, round(y, 1)] for g, y in zip(GAPS[1:], late)]}


def main() -> int:
    store = HERE / "tau.json"
    got = {c: measure(c) for c in CORNERS}
    if "--write" in sys.argv:
        store.write_text("{\n" + ",\n".join(f'  "{c}": {json.dumps(v)}' for c, v in got.items()) + "\n}\n", encoding="utf-8")
    old = json.loads(store.read_text(encoding="utf-8"))
    print("dfxtp_1，D 从 1 变 0。Q 比平时晚出来多少 ps：")
    print("  离临界点（ps）       tt       ss       ff")
    for k, g in enumerate(GAPS[1:]):
        print(f"  {g:12.5f}   " + " ".join(f"{got[c]['late'][k][1]:8.1f}" for c in CORNERS))
    bad = 0
    for c, (v, t) in CORNERS.items():
        a, b = got[c], old[c]
        same = abs(a["tau"] / b["tau"] - 1) < 0.05 and abs(a["tw"] / b["tw"] - 1) < 0.25 and (a["tcq"], a["tsu"]) == (b["tcq"], b["tsu"])
        bad += not same
        print(f"{c}（{v:.2f} V，{t} °C）：τ = {a['tau']:.1f} ps，T_W = {a['tw']:.1f} ps" + ("" if same else f"   和 tau.json 不一样：{b['tau']} / {b['tw']}"))
    print("FAIL  tau：和存着的数差得太多" if bad else "PASS  tau：和 tau.json 一致")
    return 1 if bad else 0


if __name__ == "__main__":
    sys.exit(main())

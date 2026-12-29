#!/usr/bin/env python3
"""寄存器堆，工具这一边：同一个功能的几种写法，各用几种填充、几种目标周期布局布线，取最好的。

    python3 rf_tool.py run 网表[,网表] 填充[,填充] 周期ps[,周期] [lef,real [几个一起跑]]     做过的跳过；结果攒起来（store.py）
        占地的长宽、引脚的位置和 rf_place.py 摆的那一版相同：地址、使能、时钟在左边，写数据和两个读口按位交错排在下边
        后面还可以加几个开关，lef+even+route：
        even        摆完不做 improve_placement。它只看线长，不看挤不挤，会把单元拉成一团
        route       摆的时候顾着布线（-routability_driven）
        clump       摆的时候许它拢得更紧（-density 加 0.16，平时加 0.08）
        gates（只对 icg 有意义）：时钟树长到时钟门为止（pnr.py 的 cts_args），每个门自己推后面的 32 个触发器，门先换成最大号。
                    默认的长法在每个门后面再种一棵小树，再用一串延迟单元把别的枝配平，又大又挤
        buf（锁存器的几种）：每个字的写脉冲后面加一个 buf_8。写脉冲算时钟，工具修时序的时候不碰它；一个小门直接推 32 到 64 只脚，沿要一纳秒多
        ant         不从头做：接着名字里没有 ant 的那一份，给违反天线规则的线补二极管，再布好（最后几步，别的单元一个也不许挪）
        half        后半个周期里“写进去、再读出来”那条路，工具只看得见一部分（见 twin.py），多压它一点：从 clk 落下到读口最多 2 ns
        lef、real：布线以前工具按哪一套数估线的电阻电容（见 ../lib/pnr.py 的 rc），两套都要试，哪套好没有一定
    python3 rf_tool.py climb 网表 填充,填充,… 周期ps [lef]                               从松到满一档一档试，第一次布不通就停：找布得通的最高一档
    python3 rf_tool.py nets                                                          综合以后各多大，没有布局
    python3 rf_tool.py order                                                         读口的分组整不整齐：32 位里有几种不同的分法
    python3 rf_tool.py show                                                          列成表
    python3 rf_tool.py front                                                         每种网表只留没有被比下去的

网表：
    ff ff_s ff_l     cpu/common/regfile.sv，BYPASS = 1；_s 是图快的配方，_l 是同一个配方配上很松的目标（20 ns）
    icg icg_s        同上，写使能换成时钟门控
    idx idx_s        rtl/rf_low.sv，锁存器，读口写成 words[raddr]
    one one_s        读口写成“选中的和数据相与，再相或”
    aoi aoi_s        再把每一位锁存器写成两个 a21oi_1
    ord              再把读口的前两级也写成库里的单元，每一位的分组都一样
    hand             我搭的网表（rf.py），摆放交给工具，大小号、缓冲随它改
    same             同一份网表，工具只许摆，一个单元也不许动
"""
from __future__ import annotations

import contextlib
import os
import re
import sys
from multiprocessing import Pool
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parent / "lib"))
import cellnet as C  # noqa: E402,F401
import circuits  # noqa: E402
import floor  # noqa: E402,F401  引脚名单里可以留空位；工具合法化一次不成，再来一次
import judge as J  # noqa: E402
import pnr  # noqa: E402
import rf  # noqa: E402
import rf_time  # noqa: E402
import store  # noqa: E402

FF, LOW = "cpu/common/regfile.sv", "asic/hand/place/rtl/rf_low.sv"
RTL = {"ff": (FF, "regfile", {"BYPASS": "1"}, False), "icg": (FF, "regfile", {"BYPASS": "1"}, True), "idx": (LOW, "rf_low", {"ONEHOT": "0"}, False), "one": (LOW, "rf_low", {"ONEHOT": "1"}, False),
       "aoi": (LOW, "rf_low", {"ONEHOT": "1", "AOI": "1"}, False), "ord": (LOW, "rf_low", {"ONEHOT": "1", "AOI": "1", "ORDER": "1"}, False)}
# 延迟单元是为 hold 放的，工具看不出它们有用，不许它删
LOOPS = rf_time.LOOPS + "\nforeach i [get_cells -quiet {din_b* *u_late*}] { catch { set_dont_touch $i } }"
LEFT = [f"raddr1[{k}]" for k in range(5)] + ["we", "clk"] + [f"waddr[{k}]" for k in range(5)] + [f"raddr2[{k}]" for k in range(5)]
PINS = {"left": LEFT + [f"-{k}" for k in range(16)], "bottom": [f"{n}[{b}]" for b in range(31, -1, -1) for n in ("rdata1", "wdata", "rdata2")]}
SLACK = "\nset_clock_uncertainty -hold 0.15 [get_clocks c]"         # 触发器的两种：照估计的线长修 hold，布完线会差一点，让工具多留 0.15 ns
ENV = "\nset_input_delay 0.35 -clock c [all_inputs -no_clocks]\nset_output_delay 0.10 -clock c [all_outputs]"


def netlist(name: str) -> dict:
    if name in ("hand", "same"):
        return rf.build("aoi", "oai", "low")[0]
    base, _, how = name.partition("_")
    src, top, par, icg = RTL[base]
    return circuits.kept(f"rf_{name}", src, lambda: J.tool(f"rf_{base}", src, top, "speed" if how else "area", {"s": 2000, "l": 20000, "": 1000}[how], params=par, icg=icg))


def strobes(m: dict, kind: str = "buf_8") -> None:
    """每个字的写脉冲：门 → 缓冲器 → 这个字的全部存储门。"""
    top = max(b for c in m["cells"].values() for (b, *_) in c["connections"].values() if isinstance(b, int)) + 1
    for i in [i for i in m["cells"] if re.search(r"g_word\[\d+\]\.u_g$", i)]:
        pins = m["cells"][i]["connections"]
        q = "X" if "X" in pins else "Y"
        m["cells"][f"{i}b"] = {"type": f"sky130_fd_sc_hd__{kind}", "connections": {"A": [top], "X": pins[q]}}
        pins[q], top = [top], top + 1


FILL = " ".join(f"sky130_fd_sc_hd__fill_{k}" for k in (8, 4, 2, 1))
ANT = """read_liberty {lib}
read_db {src}/out.odb
set block [ord::get_db_block]
foreach i [$block getInsts] {{ $i setDoNotTouch 0 }}
remove_fillers
set_routing_layers -signal met1-met5 -clock met2-met5
set_global_routing_layer_adjustment met1 0.3
foreach i [$block getInsts] {{ set was([$i getName]) [$i getLocation]; $i setPlacementStatus FIRM }}
set k 0
while {{$k < 5}} {{
  set n [repair_antennas sky130_fd_sc_hd__diode_2 -ratio_margin 0]
  if {{!$n}} break
  detailed_route -output_drc drc.rpt -droute_end_iter 64 -verbose 1
  incr k
}}
set new 0
foreach i [$block getInsts] {{ set x [$i getName]; if {{![info exists was($x)]}} {{ incr new }} elseif {{$was($x) ne [$i getLocation]}} {{ error "$x moved" }} }}
puts "DIODES $new"
check_antennas
filler_placement {{{fill}}}
global_connect
check_placement -verbose
write_def out.def
write_db out.odb
write_verilog -remove_cells {{sky130_fd_sc_hd__tapvpwrvgnd_1 {fill}}} out.v
write_verilog -include_pwr_gnd pg.v
exit
"""


@contextlib.contextmanager
def antenna(src: Path):
    """pnr.run 里的第一步换成 ANT：版图从 src 接着做，后面的提取、时序、统计照旧。"""
    real = pnr.openroad

    def step(d, tcl="run.tcl", log="run.log", **kw):
        if tcl == "run.tcl":
            (d / "drc.rpt").write_text((src / "drc.rpt").read_text(encoding="utf-8"), encoding="utf-8")
            (d / "ant.tcl").write_text(ANT.format(lib=C.LIB["tt"], src=src, fill=FILL), encoding="utf-8")
            tcl = "ant.tcl"
        return real(d, tcl, log, **kw)
    pnr.openroad = step
    try:
        yield
    finally:
        pnr.openroad = real


def order(name: str) -> tuple[int, int]:
    """读口的第一级，哪几个字进了同一个门？每一位记下全部的分组。→（32 位里有几种不同的分法，一共出现过几种不同的组）"""
    m, src, groups = netlist(name), {}, {}
    for i, c in m["cells"].items():
        a = re.search(r"g_word\[(\d+)\]\.g_aoi\.g_bit\[(\d+)\]\.u_[qn]$", i) or re.match(r"[qn]_w(\d+)_b(\d+)$", i)
        if a:
            src[c["connections"]["Y"][0]] = (int(a[1]), int(a[2]))
    latch = {c["connections"]["Q"][0] for c in m["cells"].values() if "dlxtp" in c["type"]}
    for n, x in m["netnames"].items():                                  # 用库里的锁存器存：线名是 g_word[字].q
        if a := re.match(r"g_word\[(\d+)\]\.q$", n):
            src |= {b: (int(a[1]), k) for k, b in enumerate(x["bits"]) if b in latch}
    for c in m["cells"].values():                                       # 中间插了缓冲器、反相器的，算原来那一位
        if C.INFO[c["type"]]["base"] in ("buf", "inv") and c["connections"]["A"][0] in src:
            src[c["connections"].get("X", c["connections"].get("Y"))[0]] = src[c["connections"]["A"][0]]
    for i, c in m["cells"].items():
        hit = {src[b] for p, (b, *_) in c["connections"].items() if b in src and p not in ("Y", "X", "Q")}
        if len(hit) > 1 and len({b for _, b in hit}) == 1 and not re.search(r"u_[qn]$|^[qn]_w", i):
            groups.setdefault(next(iter(hit))[1], []).append(tuple(sorted(w for w, _ in hit)))
    return len({tuple(sorted(v)) for v in groups.values()}), len({g for v in groups.values() for g in v})


def label(name: str, util: float, period: int, more: dict) -> str:
    return f"handplace_rf_{name}_u{round(100 * util)}_t{period}" + "".join(f"_{v}" for v in more.values()).replace("+", "_")


def one(job: tuple) -> dict:
    os.nice(10)
    name, util, period, more = job
    tag = label(name, util, period, more)
    try:
        m = netlist(name)
        rc, *flags = more["rc"].split("+")
        more = {"rc": rc} | ({"improve": False} if "even" in flags else {}) | ({"routable": True} if "route" in flags else {})
        tight = "\nset_max_delay 2.0 -fall_from [get_clocks c] -to [all_outputs]" if "half" in flags else ""
        if "clump" in flags:
            more["density"] = min(0.98, util + 0.16)
        if "buf" in flags:
            strobes(m)
        if "gates" in flags:
            for c in m["cells"].values():
                c["type"] = c["type"].replace("dlclkp_1", "dlclkp_4").replace("dlclkp_2", "dlclkp_4")
            more["cts_args"] = "-clk_nets clk"
        with antenna(pnr.OUT / tag.replace("_ant", "")) if "ant" in flags else contextlib.nullcontext():
            r = pnr.run({"name": tag, "net": m, "clock": "clk", "util": util, "period": period, "aspect": 2.47, "pins": PINS, "cts": "tool" if name.startswith(("ff", "icg")) else "own", "sdc": LOOPS + ENV + (SLACK if name.startswith(("ff", "icg")) else "") + tight, "activity": 0.1, "iters": 64, "limit": 172800, "tight": util >= 0.84, "repair": name != "same", **more})
        if "error" not in r:
            r |= {"t": rf_time.measure(tag)}
        log = (pnr.OUT / tag / "run.log").read_text(encoding="utf-8", errors="replace")
        r["rounds"] = [int(x) for x in re.findall(r"Completing 100% with (\d+) violations", log)]
        r["antenna"] = [int(x) for x in re.findall(r"^\[INFO ANT-0002\] Found (\d+) net violations", log, re.M)][-1]
        if "ant" in flags:
            r["diodes"] = int(re.search(r"^DIODES (\d+)", log, re.M)[1])
    except Exception as e:                                              # noqa: BLE001
        r = {"name": tag, "error": repr(e)[:300]}
    return r | {"net": name, "ask": [util, period, more]}


def load() -> list[dict]:
    return list(store.load("rf_tool").values())


def line(r: dict) -> str:
    if "error" in r:
        return f"{r['name']:<40} 没有做成：{r['error'][:160]}"
    t = r["t"]
    return (f"{r['name'][13:]:<27}{r['cells']:>6}{r['cell_area']:>9.0f}{r['core']:>9.0f}{100 * r['util']:>5.0f}%{t['read']:>7.2f}{t['period']:>7.2f}{t['edge']:>8.3f}{r['wire'] / 1000:>7.1f}{r['drc']:>5}")


HEAD = f"{'':<27}{'单元':>4}{'单元面积':>5}{'核心面积':>5}{'填充':>4}{'读 ns':>6}{'周期':>5}{'保持':>6}{'线 mm':>6}{'违规':>3}"

if __name__ == "__main__":
    what = sys.argv[1] if len(sys.argv) > 1 else "show"
    if what == "nets":
        for n, zh in (("ff_l", "触发器，读口是选择器"), ("icg", "触发器，写使能换成时钟门控"), ("idx", "锁存器，读口写成 words[raddr]"), ("one", "锁存器，读口写成与、或"), ("aoi", "一位用两个 a21oi 存，写在 RTL 里"), ("ord", "读口的前两级也写在 RTL 里"), ("hand", "一个单元一个单元搭")):
            m = netlist(n)
            print(f"{len(m['cells']):>6} 个单元{C.area(m):>8.0f} µm²   {zh}")
        sys.exit()
    if what == "order":
        for n, zh in (("one", "库里的锁存器，只写“相与、相或”"), ("aoi", "两个 a21oi，只写“相与、相或”"), ("ord", "两个 a21oi，前两级写成单元"), ("hand", "一个单元一个单元搭")):
            a, b = order(n)
            m = netlist(n)
            pins = sum(len(c["connections"]) for c in m["cells"].values())
            print(f"32 位里有 {a:>2} 种分法，一共 {b:>3} 种不同的组；{pins:>5} 只脚，每格 {pins / (C.area(m) / 1.2512):.2f} 只   {zh}")
        sys.exit()
    rows = load()
    if what == "climb":
        net, utils, period, rc = sys.argv[2], sys.argv[3].split(","), int(sys.argv[4]), (sys.argv[5:] or ["lef"])[0]
        old = {r["name"]: r for r in rows}
        for u in map(float, utils):
            job = (net, u, period, {"rc": rc})
            r = old.get(label(*job)) or one(job)
            store.save("rf_tool", r["name"], r)
            print(line(r), flush=True)
            if "error" in r or r["drc"]:
                break
    elif what == "run":
        nets, utils, periods = (x.split(",") for x in sys.argv[2:5])
        have = {r["name"] for r in rows if "error" not in r or "Timeout" in r["error"]}
        rcs = sys.argv[5].split(",") if len(sys.argv) > 5 else ["lef", "real"]
        jobs = [j for u in utils for n in nets for t in periods for rc in rcs for j in [(n, float(u), int(t), {"rc": rc})] if label(*j) not in have]
        print(len(jobs), "份要做", flush=True)
        with Pool(int(sys.argv[6]) if len(sys.argv) > 6 else 1) as pool:
            for r in pool.imap_unordered(one, jobs):
                store.save("rf_tool", r["name"], r)
                print(line(r), flush=True)
    else:
        good = [r for r in rows if "error" not in r and r["drc"] == 0] if what == "front" else rows
        if what == "front":
            good = [r for r in good if not any(q["net"] == r["net"] and q["core"] <= r["core"] and q["t"]["period"] <= r["t"]["period"] and q is not r for q in good)]
        print(HEAD)
        for r in sorted(good, key=lambda r: (r["net"], r.get("core", 0))):
            print(line(r))

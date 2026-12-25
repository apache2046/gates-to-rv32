#!/usr/bin/env python3
"""书里每一张表的数据，全部来自真实的运行。平时通过 Makefile 使用；--json 给画图的脚本用。

  run       一个程序在一颗核上：计数器的读数，和从它们算出来的账本       --core sys --program sort --lat 10
  race      一个程序在七颗核上各要多少个周期                             --program sort
  account   十个程序在一颗小核上，周期各花在哪里                         --core trap
  top       十二个程序在 core_sys 上，每个周期归进五类里的一类           --lat 10
  pair      两种 cache 各加一半、一起加，各快多少
  amdahl    乘法器换成快的：先用账本算出上限，再量
  grow      同一件活，规模越来越大，快的乘法器省下多少
  case      一次完整的优化：模糊一张图，六步
  lines     D-cache 一行加长一倍，十二个程序各变快还是变慢
  bright    一个猜不准的分支，改成不跳的写法：快了还是慢了
  flags     同一颗核，换编译选项，CoreMark 和 Dhrystone 各得几分
  means     两种设计十二个程序，四种平均数，各说谁快
  score     照规则跑 CoreMark：两组种子，各满 10 秒（第一次要几分钟）
  table     七颗核的大表：指令数、CPI、频率、面积（硬件的数字先用 make hardware 量好）
  steps     core_sys 一级一级加功能，每一级的 CPI、频率、面积
  widget    网页部件 corerace 用的数据
"""
from __future__ import annotations

import argparse
import json
import math
import os
import sys

import gauge as g

ALL = list(g.bench.PROGRAMS)                               # 十二个，core_sys 用
GROUPS = [("猜错", ("branch",)), ("前端", ("front", "fetch")), ("等数和部件", ("use", "muldiv", "serial")), ("存储器", ("data", "bus"))]
WHY = [("branch", "猜错，重新取指"), ("front", "前端供不上"), ("fetch", "等指令（I-cache miss）"), ("use", "等前一条的结果"), ("muldiv", "等乘除部件"), ("serial", "等前面的做完"),
       ("data", "等 D-cache"), ("bus", "等设备")]


def geomean(xs) -> float:
    xs = list(xs)
    return math.exp(sum(map(math.log, xs)) / len(xs))


def groups(r: dict) -> list[int]:
    """core_sys 丢掉的周期，归成四类"""
    return [sum(r["why"][k] for k in ks) for _, ks in GROUPS]


def sys_runs(points: list[tuple]) -> dict:
    """points = [(配置, 程序, latency)]。程序按这种配置支持的指令集编译。"""
    def isa(config: str) -> str:
        p = g.flow.parse(config)[1]
        return "rv32i" + "".join(ch for ch, k in (("m", "M_EXT"), ("a", "A_EXT"), ("c", "C_EXT")) if p.get(k, 1))
    for c in dict.fromkeys(c for c, _, _ in points):
        g.sys_sim(c)
    return dict(zip(points, g.each(lambda x: g.go_sys(g.elf(x[1], isa(x[0])), x[2], x[0]), points)))


def own_program(name: str, flags: str, tag: str, isa: str = "rv32imac"):
    return g.elf(name, isa, sources=[f"../perf/prog/{name}.c"], flags=flags, tag=tag)


# ───────────────────────── 各张表 ─────────────────────────
def t_run(a) -> dict:
    core, name = a.core, a.program
    if core == "sys":
        r = g.go_sys(g.elf(name, "rv32imac"), a.lat)
        lost = r["cycles"] - r["insns"]
        if not a.json:
            print(f"{name}，core_sys，latency {a.lat}：{r['cycles']} 个周期，{r['insns']} 条指令，CPI = {r['cpi']:.3f}")
            print(f"  没有退休指令的周期 {lost} 个，按原因分：")
            for k, zh in WHY:
                if r["why"][k]:
                    print(f"    {r['why'][k]:>8}  {100 * r['why'][k] / r['cycles']:5.1f} %  {zh}")
            print(f"  分支 {r['branch']} 条，猜错 {r['branch_wrong']}；跳转和返回 {r['jump'] + r['ret']} 条，猜错 {r['jump_wrong'] + r['ret_wrong']}")
            print(f"  I-cache miss {r['ic_miss']} 次；D-cache 访问 {r['dc_access']} 次，miss {r['dc_miss']} 次，写回 {r['dc_writeback']} 行")
        return r
    r = g.go(core, g.program_for(core, name), a.wait)
    if not a.json:
        print(f"{name}，{g.zh(core)}：{r['cycles']} 个周期，{r['insns']} 条指令，CPI = {r['cpi']:.3f}")
    return r


def everyone(name: str) -> dict:
    """一个程序，七颗核，存储器都是最快的那一种。"""
    out = {}
    for core in g.CORES:
        out[core] = g.go_sys(g.program_for(core, name), 1) if core == "sys" else g.go(core, g.program_for(core, name))
    return {c: {"insns": r["insns"], "cycles": r["cycles"], "cpi": r["cpi"]} for c, r in out.items()}


def t_race(a) -> dict:
    d = everyone(a.program)
    if not a.json:
        base = d["single"]["cycles"]
        g.grid([[a.program, "指令集", "指令数", "周期数", "CPI", "周期数是单周期的"]]
               + [[g.zh(c), g.CORES[c][3], f"{r['insns']:,}", f"{r['cycles']:,}", f"{r['cpi']:.3f}", f"{r['cycles'] / base:.2f} 倍"] for c, r in d.items()], 2)
    return d


def t_account(a) -> dict:
    core = a.core if a.core in g.SMALL else "trap"
    rows = dict(zip(g.PROGRAMS, g.each(lambda n: g.go(core, g.program_for(core, n)), g.PROGRAMS)))
    if not a.json:
        g.grid([[g.zh(core), "指令数", "CPI", "改了方向", "等取数的结果", *(["一步一步走"] if core == "multi" else [])]]
               + [[n, f"{r['insns']:,}", f"{r['cpi']:.3f}", f"{r['redirect'] / r['insns']:.3f}", f"{r['use'] / r['insns']:.3f}", *([f"{r['steps'] / r['insns']:.3f}"] if core == "multi" else [])] for n, r in rows.items()])
        print("后几列是平均每条指令丢掉几个周期。CPI = 1 + 它们之和")
    return rows


def t_top(a) -> dict:
    got = sys_runs([("full", p, a.lat) for p in ALL])
    d = {"lat": a.lat, "groups": ["执行"] + [z for z, _ in GROUPS], "rows": {p: {"insns": r["insns"], "cycles": r["cycles"], "cpi": r["cpi"], "lost": groups(r), "why": r["why"],
         "miss": r["dc_miss"], "access": r["dc_access"], "wrong": r["branch_wrong"] + r["jump_wrong"] + r["ret_wrong"]} for (_, p, _), r in got.items()}}
    if not a.json:
        g.grid([[f"latency {a.lat}", "CPI", *d["groups"]]] + [[p, f"{r['cpi']:.3f}", "1.000", *(f"{x / r['insns']:.3f}" for x in r["lost"])] for p, r in d["rows"].items()])
        print("后五列加起来就是 CPI：每个周期要么退休一条指令，要么恰好有一个原因")
    return d


def t_pair(a) -> dict:
    """2 × 2：有没有 I-cache，有没有 D-cache。别的都一样。"""
    shapes = {"都没有": "full,IC_BYTES=0,DC_BYTES=0", "只加 I-cache": "full,DC_BYTES=0", "只加 D-cache": "full,IC_BYTES=0", "两样都加": "full"}
    got = sys_runs([(c, p, a.lat) for c in shapes.values() for p in ALL])
    base = shapes["都没有"]
    d = {"lat": a.lat, "rows": {z: {p: got[base, p, a.lat]["cycles"] / got[c, p, a.lat]["cycles"] for p in ALL} for z, c in shapes.items()}}
    d["mean"] = {z: geomean(v.values()) for z, v in d["rows"].items()}
    d["sort"] = {}
    for z, c in shapes.items():                            # sort 一条指令平均等多久：等指令，等数据，其余
        w, n = got[c, "sort", a.lat]["why"], got[c, "sort", a.lat]["insns"]
        d["sort"][z] = [got[c, "sort", a.lat]["cpi"], (w["front"] + w["fetch"]) / n, (w["data"] + w["bus"]) / n]
    if not a.json:
        g.grid([[f"速度的倍数，latency {a.lat}", *shapes]] + [[p, *(f"{d['rows'][z][p]:.2f}" for z in shapes)] for p in ALL] + [["几何平均", *(f"{d['mean'][z]:.2f}" for z in shapes)]])
        i, x, both = d["mean"]["只加 I-cache"], d["mean"]["只加 D-cache"], d["mean"]["两样都加"]
        print(f"分别是 {i:.2f} 倍和 {x:.2f} 倍，乘起来 {i * x:.2f} 倍；一起加是 {both:.2f} 倍")
        print(f"I-cache 先加：{i:.2f} 倍；D-cache 已经有了再加它：{both / x:.2f} 倍\n")
        g.grid([["sort 平均每条指令", "CPI", "等指令", "等数据"]] + [[z, *(f"{v:.2f}" for v in r)] for z, r in d["sort"].items()])
    return d


def t_amdahl(a) -> dict:
    """乘法器从一位一位算换成流水的。先在慢的那颗核上看账本：有多少周期在等它？全部省掉，最多快多少？"""
    got = sys_runs([(c, p, a.lat) for c in ("slowmul", "full") for p in ALL])
    rows = {}
    for p in ALL:
        s, f = got["slowmul", p, a.lat], got["full", p, a.lat]
        part = s["why"]["muldiv"] / s["cycles"]
        rows[p] = {"slow": s["cycles"], "fast": f["cycles"], "wait": s["why"]["muldiv"], "use": [s["why"]["use"], f["why"]["use"]], "part": part, "bound": 1 / (1 - part), "real": s["cycles"] / f["cycles"]}
    if not a.json:
        g.grid([["程序", "慢的乘法器", "其中等乘除", "占", "最多快", "换掉以后", "真的快了"]] + [[p, f"{r['slow']:,}", f"{r['wait']:,}", f"{100 * r['part']:.1f} %", f"{r['bound']:.2f} 倍", f"{r['fast']:,}", f"{r['real']:.2f} 倍"] for p, r in rows.items()])
    return {"lat": a.lat, "rows": rows}


GROW = (4, 8, 16, 32)


def t_grow(a) -> dict:
    """填两个矩阵、相乘、加校验值。规模 N 越大，乘法占的比例越高。"""
    pts = [(c, n) for n in GROW for c in ("slowmul", "full")]
    for c in ("slowmul", "full"):
        g.sys_sim(c)
    got = dict(zip(pts, g.each(lambda x: g.go_sys(own_program("grow", f"-DN={x[1]}", f"n{x[1]}"), 10, x[0]), pts)))
    rows = []
    for n in GROW:
        s, f = got["slowmul", n], got["full", n]
        muls = n ** 3                                      # 每条乘法：慢的 34 个周期，快的 1 个
        each_slow = s["why"]["muldiv"] / muls + 1
        p_slow, p_fast = (s["why"]["muldiv"] + muls) / s["cycles"], muls / f["cycles"]
        rows.append({"n": n, "muls": muls, "slow": s["cycles"], "fast": f["cycles"], "k": each_slow, "p_slow": p_slow, "p_fast": p_fast,
                     "amdahl": 1 / (1 - p_slow + p_slow / each_slow), "gustafson": (1 - p_fast) + p_fast * each_slow, "real": s["cycles"] / f["cycles"], "memory": f["why"]["data"] / f["cycles"]})
    if not a.json:
        g.grid([["N", "乘法", "慢的核", "快的核", "乘法占慢核", "乘法占快核", "Amdahl", "Gustafson", "真的快了", "快核等存储器"]]
               + [[str(r["n"]), f"{r['muls']:,}", f"{r['slow']:,}", f"{r['fast']:,}", f"{100 * r['p_slow']:.1f} %", f"{100 * r['p_fast']:.1f} %", f"{r['amdahl']:.2f}", f"{r['gustafson']:.2f}", f"{r['real']:.2f} 倍", f"{100 * r['memory']:.0f} %"] for r in rows])
        print(f"一次乘法，慢的核占 {rows[0]['k']:.0f} 个周期，快的核 1 个")
    # 反过来问：慢的核做完 N = 16 的时间里，快的核能做多大的 N？
    budget = next(r["slow"] for r in rows if r["n"] == 16)
    tried = g.each(lambda n: (n, g.go_sys(own_program("grow", f"-DN={n}", f"n{n}"), 10)["cycles"]), list(range(20, 33)))
    n, c = max(x for x in tried if x[1] <= budget)
    if not a.json:
        print(f"慢的核做 N = 16 要 {budget:,} 个周期；同样多的周期，快的核做得完 N = {n}（{c:,} 个），乘法的次数是 {(n / 16) ** 3:.1f} 倍")
    return {"rows": rows, "same": {"n": n, "cycles": c, "budget": budget, "more": (n / 16) ** 3}}


CASE = [  # 名字，STEP，配置
    ("照着定义写", 0, "full"), ("不用 % 和除法器", 1, "full"), ("顺着存储器走", 2, "full"), ("列和只算一次", 3, "full"), ("D-cache 加倍", 3, "full,DC_BYTES=8192"), ("一行 32 字节", 3, "full,DC_LINE_BYTES=32")]


def t_case(a) -> dict:
    for c in dict.fromkeys(c for _, _, c in CASE):
        g.sys_sim(c)
    got = g.each(lambda x: g.go_sys(own_program("blur", f"-DSTEP={x[1]}", f"step{x[1]}"), 10, x[2]), CASE)
    if len({r["text"] for r in got}) != 1:
        sys.exit(f"几步的结果不一样：{[r['text'] for r in got]}")
    rows = [{"name": z, "insns": r["insns"], "cycles": r["cycles"], "cpi": r["cpi"], "lost": groups(r), "why": r["why"], "miss": r["dc_miss"], "access": r["dc_access"]} for (z, _, _), r in zip(CASE, got)]
    if not a.json:
        g.grid([["", "周期", "指令", "CPI", "执行", *(z for z, _ in GROUPS), "D-cache miss", "是第一步的"]]
               + [[f"{k} {r['name']}", f"{r['cycles']:,}", f"{r['insns']:,}", f"{r['cpi']:.3f}", *(f"{100 * x / r['cycles']:.1f} %" for x in [r["insns"], *r["lost"]]), f"{r['miss']:,}", f"{rows[0]['cycles'] / r['cycles']:.2f} 倍"] for k, r in enumerate(rows)])
        print(f"六次的输出相同：{got[0]['text'].strip()}")
    return {"rows": rows, "groups": ["执行"] + [z for z, _ in GROUPS]}


def t_lines(a) -> dict:
    """D-cache 一行从 16 字节改成 32 字节，容量不变：十二个程序各变快还是变慢。"""
    got = sys_runs([(c, p, a.lat) for c in ("full", "full,DC_LINE_BYTES=32") for p in ALL])
    rows = {p: [got["full", p, a.lat]["cycles"], got["full,DC_LINE_BYTES=32", p, a.lat]["cycles"]] for p in ALL}
    mean, rest = geomean(y / x for x, y in rows.values()), geomean(y / x for p, (x, y) in rows.items() if p != "copy")
    if not a.json:
        g.grid([["", "一行 16 字节", "一行 32 字节", "周期变了"]] + [[p, f"{x:,}", f"{y:,}", f"{100 * (y / x - 1):+.1f} %"] for p, (x, y) in rows.items()])
        print(f"十二个程序平均 {100 * (mean - 1):+.1f} %；不算 copy，剩下的十一个平均 {100 * (rest - 1):+.1f} %")
    return {"rows": rows, "mean": mean, "rest": rest}


def t_bright(a) -> dict:
    """少跳一次分支就一定快吗？同一颗核，两种写法。"""
    got = g.each(lambda m: g.go_sys(own_program("bright", f"-DMASK={m}", f"mask{m}"), 10), [0, 1])
    if got[0]["text"] != got[1]["text"]:
        sys.exit("两种写法的结果不一样")
    rows = [{"name": z, "insns": r["insns"], "cycles": r["cycles"], "cpi": r["cpi"], "lost": groups(r), "wrong": r["branch_wrong"]} for z, r in zip(("遇到暗的就跳过去", "不跳，用掩码"), got)]
    if not a.json:
        g.grid([["", "指令", "猜错几次", "猜错丢的周期", "CPI", "周期"]] + [[r["name"], f"{r['insns']:,}", f"{r['wrong']:,}", f"{r['lost'][0]:,}", f"{r['cpi']:.2f}", f"{r['cycles']:,}"] for r in rows])
    return {"rows": rows}


FLAGS = [("-O0", ""), ("-O1", ""), ("-Os", ""), ("-O2", ""), ("-O3", ""), ("-O3", "-funroll-loops"), ("-O3", "-funroll-all-loops -finline-limit=600 -fno-if-conversion2 -fselective-scheduling -fno-code-hoisting")]


def merged_dhrystone():
    """不守规矩的 Dhrystone：两个源文件合成一个，去掉“不许内联”的那一行。只用来看差多少，不能当成绩。"""
    d, out = g.BENCH / "dhrystone", g.OUT / "merged/dhrystone_merged.c"
    text = [(d / f).read_text(encoding="utf-8").replace('#pragma GCC optimize ("no-inline")\n', "") for f in ("dhrystone_main.c", "dhrystone.c")]
    body = text[0] + "\n" + text[1].split("void debug_printf(")[0]
    if not out.exists() or out.read_text(encoding="utf-8") != body:
        out.parent.mkdir(parents=True, exist_ok=True)
        out.write_text(body, encoding="utf-8")
    return os.path.relpath(out, g.BENCH)


def t_flags(a) -> dict:
    cm = g.bench.CM_FLAGS + ["-DITERATIONS=10"]

    def tag(opt: str, fl: str) -> str:
        return "f" + g.digest(opt, fl)[:8]
    merged = merged_dhrystone()                            # 先写好，再让几个线程一起编译
    jobs = [("cm", o, f) for o, f in FLAGS] + [("dh", o, f) for o, f in FLAGS] + [("bad", "-O2", ""), ("bad", "-O3", "")]

    def one(j):
        kind, opt, fl = j
        if kind == "cm":
            prog = g.elf("coremark", "rv32imac", opt=opt, flags=fl, tag=tag(opt, fl), own=cm)
        elif kind == "dh":
            prog = g.elf("dhrystone", "rv32imac", opt=opt, flags=fl, tag=tag(opt, fl))
        else:
            prog = g.elf("dhrystone_merged", "rv32imac", opt=opt, tag=tag(opt, "merged"), sources=[merged], own=g.bench.DHRY_FLAGS)
        return g.go_sys(prog, 10)
    g.sys_sim()
    got = dict(zip(jobs, g.each(one, jobs)))
    vax = 1757                                             # VAX 11/780 每秒跑几圈 Dhrystone，约定它是 1 MIPS
    rows = [{"flags": f"{o} {f}".strip(), "cm": 10e6 / got["cm", o, f]["cycles"], "dmips": 500e6 / got["dh", o, f]["cycles"] / vax, "cm_insns": got["cm", o, f]["insns"], "cm_cpi": got["cm", o, f]["cpi"]} for o, f in FLAGS]
    bad = {o: 500e6 / got["bad", o, ""]["cycles"] / vax for o in ("-O2", "-O3")}
    if not a.json:
        g.grid([["编译选项（GCC 15.2，rv32imac）", "CoreMark/MHz", "DMIPS/MHz", "CoreMark 的指令数", "CPI"]] + [[r["flags"], f"{r['cm']:.2f}", f"{r['dmips']:.2f}", f"{r['cm_insns']:,}", f"{r['cm_cpi']:.3f}"] for r in rows])
        print("不守 Dhrystone 的规矩（合成一个文件，允许内联）：" + "，".join(f"{o} 得 {v:.2f}" for o, v in bad.items()))
    return {"rows": rows, "bad": bad}


def t_means(a) -> dict:
    """甲：慢的乘法器，写回的 D-cache。乙：快的乘法器，写穿的 D-cache。谁快？"""
    got = sys_runs([(c, p, 10) for c in ("slowmul", "wt") for p in ALL])
    x, y = {p: got["slowmul", p, 10]["cycles"] for p in ALL}, {p: got["wt", p, 10]["cycles"] for p in ALL}
    d = {"rows": {p: [x[p], y[p]] for p in ALL}, "a_over_b": sum(x[p] / y[p] for p in ALL) / len(ALL), "b_over_a": sum(y[p] / x[p] for p in ALL) / len(ALL),
         "geomean": geomean(x[p] / y[p] for p in ALL), "total": sum(x.values()) / sum(y.values())}
    if not a.json:
        g.grid([["程序", "甲：慢乘法 + 写回", "乙：快乘法 + 写穿", "甲 ÷ 乙"]] + [[p, f"{x[p]:,}", f"{y[p]:,}", f"{x[p] / y[p]:.2f}"] for p in ALL])
        print(f"甲 ÷ 乙 的算术平均 {d['a_over_b']:.2f}：甲慢 {100 * (d['a_over_b'] - 1):.0f} %")
        print(f"乙 ÷ 甲 的算术平均 {d['b_over_a']:.2f}：乙慢 {100 * (d['b_over_a'] - 1):.0f} %")
        print(f"几何平均 {d['geomean']:.2f}：甲快 {100 * (1 / d['geomean'] - 1):.0f} %；换过来除也是同一个结论")
        print(f"十二个程序的总时间之比 {d['total']:.2f}：甲慢 {100 * (d['total'] - 1):.0f} %")
    return d


def t_score(a) -> dict:
    """照 EEMBC 的规则：源文件核对过，两组种子的校验都通过，各跑满 10 秒。时钟频率按 core_sys 在 ECP5 上的数往低里取：40 MHz。"""
    hz = 40e6
    if g.bench.verify():
        sys.exit("CoreMark 的源文件被改动过：结果不能叫 CoreMark")
    g.sys_sim()
    perf, valid = g.each(lambda n: g.go_sys(g.elf(n, "rv32imac"), 10), ["coremark_long", "coremark_valid"])
    for zh, r in (("性能", perf), ("验证", valid)):
        if "Correct operation validated" not in r["text"]:
            sys.exit(f"{zh}运行没有通过校验：\n{r['text']}")
        if r["cycles"] / hz < 10:
            sys.exit(f"{zh}运行只有 {r['cycles'] / hz:.1f} 秒，不满 10 秒")

    def get(key: str) -> str:
        return next(x.split(":", 1)[1].strip() for x in perf["text"].splitlines() if x.startswith(key))
    n = int(get("Iterations  "))
    d = {"iterations": n, "cycles": perf["cycles"], "valid_cycles": valid["cycles"], "insns": perf["insns"], "cpi": perf["cpi"], "per_mhz": n / perf["cycles"] * 1e6, "seconds": perf["cycles"] / hz, "per_second": n / (perf["cycles"] / hz),
         "printed": int(get("Iterations/Sec")), "printed_secs": int(get("Total time (secs)")), "compiler": f"{get('Compiler version')} {get('Compiler flags')}", "text": perf["text"]}
    if not a.json:
        print("\n── 性能运行，程序自己打印的 ──\n" + perf["text"].strip())
        print(f"\n── 核对 ──\n两组种子的校验都通过；性能运行 {perf['cycles']} 个周期，验证运行 {valid['cycles']} 个，按 40 MHz 算是 {d['seconds']:.1f} 秒和 {valid['cycles'] / hz:.1f} 秒")
        print(f"\n── 可以公布的写法 ──\nCoreMark/MHz 1.0 : {d['per_mhz']:.3f} / {d['compiler']} / 代码和数据都在总线那头的 RAM，latency 10 个周期；4 KiB I-cache、4 KiB D-cache，和核同频")
        print("（在 RTL 仿真上得到的，不是芯片。）")
    return d


# ───────────────────────── 大表 ─────────────────────────
def t_table(a) -> dict:
    import hw                                              # 用到硬件的数字才装进来
    runs = {n: everyone(n) for n in g.PROGRAMS}
    lack, hard = [], {}
    for c in g.CORES:
        try:
            hard[c] = hw.need(c)
        except hw.Missing as e:
            lack.append(str(e))
    if lack:
        sys.exit("大表还差硬件的数字：\n  " + "\n  ".join(lack) + "\n先去量：make hardware（全部七颗要一两个小时，量完的会存下来）")
    rows = {}
    for c in g.CORES:
        n, cpi = geomean(runs[p][c]["insns"] / runs[p]["single"]["insns"] for p in g.PROGRAMS), geomean(runs[p][c]["cpi"] for p in g.PROGRAMS)
        cycles = geomean(runs[p]["single"]["cycles"] / runs[p][c]["cycles"] for p in g.PROGRAMS)
        e, s = hard[c]["ecp5"], hard[c]["sky130"]
        rows[c] = {"name": g.zh(c), "isa": g.CORES[c][3], "insns": n, "cpi": cpi, "speed_per_mhz": cycles, "ecp5": e["mhz"], "sky130": s["mhz"], "kge": s["kge"], "lut": e["lut"], "period": s["period"],
                   "ecp5_85": hard[c].get("ecp5_85", {}).get("mhz"),
                   "ram_bits": hw.ram_bits() if c == "sys" else 0}
    one = rows["single"]
    for r in rows.values():
        r["fpga_speed"] = r["speed_per_mhz"] * r["ecp5"] / one["ecp5"]
        r["asic_speed"] = r["speed_per_mhz"] * r["sky130"] / one["sky130"]
        r["mips"] = r["sky130"] / r["cpi"]
        r["per_kge"] = r["asic_speed"] / (r["kge"] / one["kge"])
        r["speed_at"] = {t: r["speed_per_mhz"] * one["period"][t] / p for t, p in r["period"].items()}
    if not a.json:
        g.grid([["", "指令数", "CPI", "每 MHz 的速度", "ECP5 MHz", "速度", "sky130 MHz", "速度", "千门", "速度 ÷ 面积"]]
               + [[r["name"], f"{r['insns']:.2f}", f"{r['cpi']:.2f}", f"{r['speed_per_mhz']:.2f}", f"{r['ecp5']:.1f}", f"{r['fpga_speed']:.2f}", f"{r['sky130']:.0f}", f"{r['asic_speed']:.2f}", f"{r['kge']:.1f}", f"{r['per_kge']:.2f}"] for r in rows.values()])
        print("指令数、速度、速度 ÷ 面积都以单周期为 1；十个程序的几何平均。存储器都按最快的算")
    return {"rows": rows, "programs": g.PROGRAMS, "runs": runs}


def t_steps(a) -> dict:
    """core_sys 一级一级地加。周期数和硬件的数字都来自 cpu/sys/results/（make -C ../sys numbers）。"""
    folder = g.SYS / "results"
    if not (folder / "hardware.json").exists():
        sys.exit("还没有 cpu/sys/results/hardware.json：core_sys 每一级的面积和频率还没有量。\n先去量：make -C ../sys numbers T=hardware（要一两个小时）")
    lad, hard = json.loads((folder / "ladder.json").read_text(encoding="utf-8")), json.loads((folder / "hardware.json").read_text(encoding="utf-8"))
    steps = list(dict.fromkeys(r["step"] for r in lad))
    cyc = {(r["step"], r["program"], r["lat"]): r for r in lad}
    H = {h["step"]: h for h in hard}
    rows = []
    for s in steps:
        e, k = H[s]["ecp5"], H[s]["sky130"]
        rows.append({"step": s, "mhz": e["mhz"], "lut": e["lut"], "kge": k["kge"], "bits": k["mem_bits"],
                     **{f"cycles{t}": geomean(cyc[steps[0], p, t]["cycles"] / cyc[s, p, t]["cycles"] for p in ALL) for t in (1, 10, 30)}, **{f"cpi{t}": geomean(cyc[s, p, t]["cpi"] for p in ALL) for t in (1, 10, 30)}})
    for r in rows:
        r["speed"] = r["cycles10"] * r["mhz"] / rows[0]["mhz"]
    if not a.json:
        g.grid([["core_sys", "CPI（latency 10）", "周期省到", "ECP5 MHz", "速度", "千门", "RAM 位"]] + [[r["step"], f"{r['cpi10']:.2f}", f"{r['cycles10']:.2f} 倍", f"{r['mhz']:.1f}", f"{r['speed']:.2f} 倍", f"{r['kge']:.1f}", f"{r['bits']:,}"] for r in rows])
    return {"rows": rows}


WAITS = (0, 1, 10, 30, 60)                                 # 存储器从收到请求到第一个数回来，几个周期。0：当个周期就给


def t_widget(a) -> dict:
    """每颗会等的核、每个程序，在几种 latency 下各要多少个周期。中间的值按直线插出来，更慢的顺着最后一段延长；--check 另外量两个点，看准不准。
    宽的核没有自己的 cache，测试台替它们假想了一块 4 KiB 的数据 cache，一行 32 字节：一次 miss 多等 latency + 9 个周期，
    和 core_sys 把一行改成 32 字节以后量到的一样（make walk 的按行走，latency 10 时每次 19 个）。"""
    waits = (*WAITS, 20, 80) if a.check else WAITS

    def one(j):
        core, name, w = j
        prog = g.program_for(core, name)
        if core == "sys":
            return g.go_sys(prog, max(w, 1))
        return g.go(core, prog, w if core == "multi" else w + 9 if w else 0)
    cores = [c for c in g.CORES]
    jobs = [(c, p, w) for c in cores for p in g.PROGRAMS for w in (waits if g.CORES[c][4] != "fixed" else (0,))]
    for c in cores:
        g.sys_sim() if c == "sys" else g.small_sim(c) if c in g.SMALL else g.wide_sim(c)
    got = dict(zip(jobs, g.each(one, jobs)))
    d = {"waits": list(WAITS), "programs": g.PROGRAMS, "cores": {c: {"name": g.zh(c), "isa": g.CORES[c][3], "kind": g.CORES[c][4], "insns": [got[c, p, 0]["insns"] for p in g.PROGRAMS],
         "cycles": [[got[c, p, w]["cycles"] for w in WAITS if (c, p, w) in got] for p in g.PROGRAMS]} for c in cores}}
    if a.check:
        def at(c, p, w):
            return got[c, p, w]["cycles"]
        moving = [(c, p) for c in cores if g.CORES[c][4] != "fixed" for p in g.PROGRAMS]
        tests = [("在 10 和 30 之间取中点，和真的量 20 比", [(abs((at(c, p, 10) + at(c, p, 30)) / 2 / at(c, p, 20) - 1), c, p) for c, p in moving]),
                 ("从 30、60 延长到 80，和真的量 80 比", [(abs((at(c, p, 60) + (at(c, p, 60) - at(c, p, 30)) * 2 / 3) / at(c, p, 80) - 1), c, p) for c, p in moving])]
        for zh, gaps in tests:
            worst = max(gaps)
            print(f"{'PASS' if worst[0] < 0.02 else 'FAIL'}  {zh}：最大相差 {100 * worst[0]:.2f} %（{worst[1]}，{worst[2]}）")
        if any(max(x)[0] >= 0.02 for _, x in tests):
            sys.exit(1)
    elif not a.json:
        g.grid([["周期数，十个程序的几何平均", *(f"latency {w}" for w in WAITS)]] + [[r["name"], *(f"{geomean(x[k] for x in r['cycles']):,.0f}" if k < len(r["cycles"][0]) else "不会等" for k in range(len(WAITS)))] for r in d["cores"].values()])
    return d


TABLES = {k[2:]: v for k, v in list(globals().items()) if k.startswith("t_")}


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("what", choices=list(TABLES))
    ap.add_argument("--core", default="sys", choices=list(g.CORES))
    ap.add_argument("--program", default="sort", choices=ALL)
    ap.add_argument("--lat", type=int, default=10)
    ap.add_argument("--wait", type=int, default=0)
    ap.add_argument("--json", action="store_true")
    ap.add_argument("--check", action="store_true")
    a = ap.parse_args()
    d = TABLES[a.what](a)
    if a.json:
        print(json.dumps(d, ensure_ascii=False))
    return 0


if __name__ == "__main__":
    sys.exit(main())

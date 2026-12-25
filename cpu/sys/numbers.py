#!/usr/bin/env python3
"""core_sys 的数字：同一批程序在不同的配置上各跑一遍，整理成表，写进 results/。

    python3 numbers.py                    全部。第一次要一两个小时的处理器时间；算过的不再算
    python3 numbers.py ladder bpred       只做这几张表
    python3 numbers.py --list             有哪些表，各回答什么问题

每个数字都来自一次逐条对照的仿真：处理器每退休一条指令，都和 ISS 核对过；程序自己也检查算出来的结果。
只统计程序里 rt_start() 和 rt_stop() 之间的一段（cpu/bench/runtime/rt.h）。
结果按“仿真程序 + 被测程序 + latency”的内容存放在 build/numbers/：改了 RTL，旧的数字自动作废。
"""
from __future__ import annotations

import argparse
import hashlib
import json
import math
import subprocess
import sys
import unicodedata
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path[:0] = [str(HERE), str(HERE.parents[0] / "bench")]
import build as bench  # noqa: E402
import flow  # noqa: E402

CACHE = HERE / "build/numbers"
RESULTS = HERE / "results"
LATENCIES = (1, 10, 30)
ALL = list(bench.PROGRAMS)

# 一级一级往上加。每一级只比上一级多一样东西
M = "off_fastmul"
LADDER = [
    ("rv32i", "off", "RV32I，没有 cache，不预测"),
    ("+M 迭代", "off_m", "加乘除法，乘法器一位一位地算"),
    ("+M 快", M, "乘法器换成流水的"),
    ("+C", f"{M},C_EXT=1", "加压缩指令"),
    ("+I-cache", f"{M},C_EXT=1,IC_BYTES=4096", "4 KiB，2 路，每行 16 字节"),
    ("+静态预测", f"{M},C_EXT=1,IC_BYTES=4096,BPRED=1", "往回跳的猜成立"),
    ("+BTB", f"{M},C_EXT=1,IC_BYTES=4096,BPRED=2", "BTB 256 项，两位计数器 1024 个"),
    ("+gshare", f"{M},C_EXT=1,IC_BYTES=4096,BPRED=3", "gshare，返回地址栈"),
    ("+D-cache", f"{M},C_EXT=1,IC_BYTES=4096,BPRED=3,DC_BYTES=4096,DC_WRITEBACK=0", "4 KiB，写穿，每个 store 都等应答"),
    ("+写缓冲", f"{M},C_EXT=1,IC_BYTES=4096,BPRED=3,DC_BYTES=4096,DC_WRITEBACK=0,DC_WBUF=4", "写穿，store 交给写缓冲就算完"),
    ("+写回", f"{M},C_EXT=1,IC_BYTES=4096,BPRED=3,DC_BYTES=4096,DC_WRITEBACK=1,DC_WBUF=4", "写回，写 miss 时先取整行"),
    ("完整", "full", "再加 A、U 态、调试口：不为快，为了跑操作系统"),
]
# 从完整的核上各拿掉一样
WITHOUT = [("完整", "full"), ("乘法迭代", "slowmul"), ("没有 M", "no_m"), ("没有 C", "no_c"), ("不预测", "bp0"), ("静态预测", "bp1"), ("BTB", "bp2"),
           ("没有 I-cache", "no_ic"), ("没有 D-cache", "no_dc_buf"), ("写穿", "wt"), ("写穿+缓冲", "wt_buf")]
IC_SHAPES = [(kib, ways, 16) for kib in (1, 2, 4, 8, 16) for ways in (1, 2, 4)] + [(4, 2, line) for line in (8, 32, 64)]
PRED = [("不预测", "full,BPRED=0")] + [("静态", "full,BPRED=1")] + \
       [(f"BTB {b}", f"full,BPRED=2,BTB_ENTRIES={b}") for b in (16, 64, 256)] + \
       [(f"gshare {n}", f"full,BPRED=3,PHT_ENTRIES={n}") for n in (256, 1024, 4096)]


# ───────────────────────── 测量 ─────────────────────────
def isa_of(config: str) -> str:
    """给这种配置编译程序时用的指令集"""
    params = flow.parse(config)[1]
    return "rv32i" + "".join(ch for ch, key in (("m", "M_EXT"), ("a", "A_EXT"), ("c", "C_EXT")) if params.get(key, 1))


SIMS: dict[str, Path] = {}


def measure(config: str, program: str, lat: int, isa: str = "") -> dict:
    sim, elf = SIMS[config], bench.build(program, isa or isa_of(config))
    key = hashlib.sha256((sim.parent / "stamp").read_bytes() + elf.read_bytes() + f"{lat}".encode()).hexdigest()[:32]
    out = CACHE / f"{key}.json"
    if not out.exists():
        part = out.with_suffix(".part")
        p = flow.run([str(sim), "--quiet", "--ram", "1M", "--lat", str(lat), "--json", str(part), str(elf)])
        if p.returncode or not part.exists():
            raise SystemExit(f"{config}，{program}，latency {lat}：\n{p.stdout[-3000:]}")
        part.replace(out)
    r = json.loads(out.read_text())
    return {"config": config, "program": program, "lat": lat, "cpi": r["cycles"] / r["instructions"], **r}


def run_all(points: list[tuple[str, str, int]]) -> dict[tuple[str, str, int], dict]:
    CACHE.mkdir(parents=True, exist_ok=True)
    configs = list(dict.fromkeys(c for c, _, _ in points))
    todo = [c for c in configs if c not in SIMS]
    for c, sim in zip(todo, flow.parallel([lambda c=c: flow.build(c, fast=True) for c in todo])):
        SIMS[c] = sim
    for isa in {isa_of(c) for c in configs}:                                    # 先编译，免得几个线程同时写同一个文件
        for prog in {p for _, p, _ in points}:
            bench.build(prog, isa)
    got = flow.parallel([lambda x=x: measure(*x) for x in points])
    return dict(zip(points, got))


# ───────────────────────── 排版 ─────────────────────────
def width(s: str) -> int:
    return sum(2 if unicodedata.east_asian_width(ch) in "WF" else 1 for ch in s)


def pad(s: object, n: int, left: bool = False) -> str:
    text = str(s)
    blank = " " * max(0, n - width(text))
    return text + blank if left else blank + text


def table(head: list[str], rows: list[list[object]], first: int = 14) -> str:
    cols = [max(width(str(r[i])) for r in [head, *rows]) + 2 for i in range(len(head))]
    cols[0] = max(cols[0], first)
    lines = ["".join(pad(c, cols[i], i == 0) for i, c in enumerate(r)) for r in [head, *rows]]
    return "\n".join(line.rstrip() for line in lines)


def geomean(v: list[float]) -> float:
    return math.exp(sum(map(math.log, v)) / len(v))


def save(name: str, text: str, data: object) -> None:
    RESULTS.mkdir(exist_ok=True)
    (RESULTS / f"{name}.txt").write_text(text.rstrip() + "\n", encoding="utf-8")
    (RESULTS / f"{name}.json").write_text(json.dumps(data, ensure_ascii=False, indent=1) + "\n", encoding="utf-8")
    print(text.rstrip() + "\n", flush=True)


# ───────────────────────── 各张表 ─────────────────────────
def t_ladder() -> None:
    """一级一级加功能，每一级省下多少周期"""
    points = [(c, p, lat) for _, c, _ in LADDER for p in ALL for lat in LATENCIES]
    r = run_all(points)
    parts = ["每加一样功能，同一批程序各要多少周期", ""]
    parts += [f"  {pad(n, 12, True)}{why}" for n, _, why in LADDER] + [""]
    base = LADDER[0][1]
    for lat in LATENCIES:
        rows = []
        for i, (name, c, _) in enumerate(LADDER):
            speed = [r[base, p, lat]["cycles"] / r[c, p, lat]["cycles"] for p in ALL]
            before = 1.0 if i == 0 else geomean([r[LADDER[i - 1][1], p, lat]["cycles"] / r[c, p, lat]["cycles"] for p in ALL])
            rows.append([name] + [f"{r[c, p, lat]['cycles'] / 1000:.0f}" for p in ALL] + [f"{geomean(speed):.2f}", f"{before:.2f}"])
        parts += [f"latency = {lat}，千周期；后两列是速度的倍数（几何平均）：比第一行、比上一行", table(["", *ALL, "比 rv32i", "比上一级"], rows), ""]
        rows = [[name] + [f"{r[c, p, lat]['cpi']:.2f}" for p in ALL] + [f"{geomean([r[c, p, lat]['cpi'] for p in ALL]):.2f}"] for name, c, _ in LADDER]
        parts += [f"latency = {lat}，CPI。换了指令集（+M、+C、完整）的两行，指令条数不同，CPI 不能直接比", table(["", *ALL, "几何平均"], rows), ""]
    save("ladder", "\n".join(parts), [{"step": n, "note": w, **r[c, p, lat]} for n, c, w in LADDER for p in ALL for lat in LATENCIES])


def t_without() -> None:
    """从完整的核上各拿掉一样，慢多少"""
    r = run_all([(c, p, lat) for _, c in WITHOUT for p in ALL for lat in LATENCIES])
    parts = ["从完整的核上各拿掉一样：周期数是完整的核的几倍", ""]
    for lat in LATENCIES:
        rows = []
        for name, c in WITHOUT:
            ratio = [r[c, p, lat]["cycles"] / r["full", p, lat]["cycles"] for p in ALL]
            rows.append([name] + [f"{x:.2f}" for x in ratio] + [f"{geomean(ratio):.2f}"])
        parts += [f"latency = {lat}", table(["", *ALL, "几何平均"], rows), ""]
    save("without", "\n".join(parts), [{"without": n, **r[c, p, lat]} for n, c in WITHOUT for p in ALL for lat in LATENCIES])


WHY = [("front", "前端"), ("fetch", "取指"), ("branch", "猜错"), ("serial", "序列化"), ("use", "等操作数"), ("muldiv", "乘除"), ("data", "D-cache"), ("bus", "设备与总线")]


def t_why() -> None:
    """完整的核，每条指令平均花的周期都去了哪里"""
    r = run_all([("full", p, lat) for p in ALL for lat in LATENCIES])
    parts = ["完整的核：CPI 拆成几份。“执行”永远是 1，其余各列加起来就是多花的周期", ""]
    for lat in LATENCIES:
        rows = []
        for p in ALL:
            x = r["full", p, lat]
            assert x["instructions"] + sum(x["why"].values()) == x["cycles"], f"{p}：账没有对上"
            rows.append([p, f"{x['cpi']:.3f}", "1.000"] + [f"{x['why'][k] / x['instructions']:.3f}" for k, _ in WHY])
        parts += [f"latency = {lat}", table(["", "CPI", "执行", *[zh for _, zh in WHY]], rows), ""]
    save("why", "\n".join(parts), [r["full", p, lat] for p in ALL for lat in LATENCIES])


def t_bpred() -> None:
    """四种预测器、不同大小的表：猜错多少次，慢多少"""
    r = run_all([(c, p, 10) for _, c in PRED for p in ALL])

    def grid(value) -> str:
        return table(["", *ALL, "平均"], [[n] + [f"{value(r[c, p, 10]):.2f}" for p in ALL] + [f"{sum(value(r[c, p, 10]) for p in ALL) / len(ALL):.2f}"] for n, c in PRED])
    parts = ["分支预测。两层 cache 都开着，latency = 10", "",
             "每一千条指令猜错几次（MPKI，条件分支、跳转、返回合在一起）",
             grid(lambda x: 1000 * (x["branch_wrong"] + x["jump_wrong"] + x["ret_wrong"]) / x["instructions"]), "",
             "条件分支猜错的百分比", grid(lambda x: 100 * x["branch_wrong"] / max(x["branch"], 1)), "",
             "CPI", grid(lambda x: x["cpi"]), "",
             "一千条指令里有几条分支、几条跳转、几条返回",
             table(["", "分支", "跳转", "返回"], [[p] + [f"{1000 * r['full,BPRED=0', p, 10][k] / r['full,BPRED=0', p, 10]['instructions']:.0f}" for k in ("branch", "jump", "ret")] for p in ALL])]
    save("bpred", "\n".join(parts), [{"kind": n, **r[c, p, 10]} for n, c in PRED for p in ALL])


def shape(kib: float, ways: int, line: int) -> str:
    return f"{kib} KiB {ways} 路 {line}B"


def sweep(which: str, title: str, programs: list[str]) -> None:
    configs = [(shape(k, w, b), f"full,{which}_BYTES={k * 1024},{which}_WAYS={w},{which}_LINE_BYTES={b}") for k, w, b in IC_SHAPES]
    r = run_all([(c, p, 10) for _, c in configs for p in programs])
    lo = which.lower()
    miss = [[n] + [f"{100 * r[c, p, 10][lo + '_miss'] / max(r[c, p, 10][lo + '_access'], 1):.2f}" for p in programs] for n, c in configs]
    mpki = [[n] + [f"{1000 * r[c, p, 10][lo + '_miss'] / r[c, p, 10]['instructions']:.1f}" for p in programs] for n, c in configs]
    cpi = [[n] + [f"{r[c, p, 10]['cpi']:.3f}" for p in programs] for n, c in configs]
    head = ["", *programs]
    save(lo[0] + "cache", "\n".join([title, "", "miss 率（%）", table(head, miss, 18), "", "每一千条指令 miss 几次", table(head, mpki, 18), "", "CPI", table(head, cpi, 18)]),
         [{"shape": n, **r[c, p, 10]} for n, c in configs for p in programs])


def t_icache() -> None:
    """I-cache 的容量、路数、行的大小"""
    sweep("IC", "I-cache 的形状。其他都是默认配置，latency = 10", ["coremark", "dhrystone", "sort", "interp", "divide"])


def t_dcache() -> None:
    """D-cache 的容量、路数、行的大小"""
    sweep("DC", "D-cache 的形状（写回）。其他都是默认配置，latency = 10",
          ["coremark", "dhrystone", "sort", "matmul", "matmul_ikj", "matmul_blk", "list", "crc", "copy"])


def t_write() -> None:
    """写穿、写缓冲、写回"""
    kinds = [("写穿", "wt"), ("写穿+缓冲", "wt_buf"), ("写回", "full")]
    programs = ["coremark", "dhrystone", "sort", "matmul_ikj", "copy", "list"]
    r = run_all([(c, p, lat) for _, c in kinds for p in programs for lat in LATENCIES])
    parts = ["store 怎样写出去：CPI", ""]
    for lat in LATENCIES:
        parts += [f"latency = {lat}", table(["", *programs], [[n] + [f"{r[c, p, lat]['cpi']:.3f}" for p in programs] for n, c in kinds]), ""]
    save("write", "\n".join(parts), [{"kind": n, **r[c, p, lat]} for n, c in kinds for p in programs for lat in LATENCIES])


def t_code() -> None:
    """压缩指令：程序小了多少，小的 I-cache 占到多少便宜"""
    prefix = bench.riscv_prefix()

    def text_bytes(program: str, isa: str) -> int:
        p = subprocess.run([prefix + "size", "-A", str(bench.build(program, isa))], stdout=subprocess.PIPE, text=True, check=True, env=bench.tool_env())
        return next(int(line.split()[1]) for line in p.stdout.splitlines() if line.startswith(".text"))
    rows, data = [], []
    for p in ALL:
        a, b = text_bytes(p, "rv32im"), text_bytes(p, "rv32imc")
        rows.append([p, a, b, f"{100 * b / a:.0f}%"])
        data.append({"program": p, "rv32im": a, "rv32imc": b})
    programs = ["coremark", "dhrystone", "sort", "interp"]
    sizes = [1, 2, 4]
    pts = {(k, c): f"full,IC_BYTES={k * 1024}" + ("" if c else ",C_EXT=0") for k in sizes for c in (0, 1)}
    r = run_all([(c, p, 10) for c in pts.values() for p in programs])
    fetch = [[f"{k} KiB，{'有 C' if c else '没有 C'}"] + [f"{1000 * r[cfg, p, 10]['ic_miss'] / r[cfg, p, 10]['instructions']:.1f} / {r[cfg, p, 10]['cpi']:.3f}" for p in programs] for (k, c), cfg in pts.items()]
    save("code", "\n".join(["代码段的字节数（-O2，包括运行环境和用到的库函数）", table(["", "rv32im", "rv32imc", "比例"], rows), "",
                            "I-cache：每一千条指令 miss 几次 / CPI。latency = 10", table(["", *programs], fetch, 20)]),
         {"size": data, "icache": [{"kib": k, "c": c, **r[cfg, p, 10]} for (k, c), cfg in pts.items() for p in programs]})


def t_hardware() -> None:
    """每一级要多少逻辑、能跑多快：ECP5 布局布线，sky130 综合"""
    rows, data = [], []
    for name, c, _ in LADDER:
        e = flow.ecp5(c)
        s = flow.sky130(c)["raw"]
        rows.append([name, e["lut"], e["ff"], e["lutram"], e["bram"], e["dsp"], f"{e['mhz']:.1f}",
                     f"{s['kge']:.1f}", s["n_ff"], s["mem_bits"], f"{s['fmax_mhz']:.0f}"])
        data.append({"step": name, "ecp5": e, "sky130": {k: s[k] for k in ("area", "seq_area", "kge", "n_cells", "n_ff", "mem_bits", "fmax_mhz", "levels")}})
    save("hardware", "\n".join([
        "每一级要多少硬件",
        "ECP5-25（速度等级 6）：nextpnr 布局布线，3 个种子取中位数；外壳 tb/synth_sys.sv 占的已经减掉",
        "sky130（tt 角，asic/ 的 speed 配方）：只算逻辑。64 个字以上的存储器只报位数，不在面积里；频率不含存储器的读出时间和连线", "",
        table(["", "LUT", "触发器", "LUT RAM", "块 RAM", "DSP", "MHz", "｜千门", "触发器", "RAM 位", "MHz"], rows)]), data)


def t_units() -> None:
    """完整的核里每个单元多大（sky130，不打破模块的边界）"""
    p = flow.run([sys.executable, "-B", str(flow.ROOT / "tools/asic.py"), "tree", "core_sys", "--json"], cwd=flow.ROOT)
    if p.returncode:
        raise SystemExit(p.stdout[-2000:])
    s = json.loads(p.stdout[p.stdout.index("{"):])
    ge = s["area"] / s["kge"]                                                   # 一千个等效门的面积
    rows = []

    def small(node: dict) -> bool:
        return node["area"] < 0.003 * s["area"]

    def ram_bits(node: dict) -> int:
        """自己的存储器，加上因为太小而不单独列出来的下级"""
        return sum(m["bits"] for m in node.get("mems", [])) + sum(ram_bits(kid) for kid in node["kids"] if small(kid))

    def walk(node: dict, depth: int) -> None:
        if small(node):
            return
        bits = ram_bits(node)
        rows.append(["  " * depth + node["module"], node["inst"], f"{node['area'] / ge:.2f}", f"{node['own'] / ge:.2f}",
                     f"{100 * node['area'] / s['area']:.1f}%", f"{node['seq'] / ge:.2f}", bits or ""])
        for kid in node["kids"]:
            walk(kid, depth + 1)
    walk(s["tree"], 0)
    save("units", "\n".join(["完整的核，每个单元多大。sky130，tt 角，area 配方，综合时保留模块的边界；存储器不算在内，只列位数", "",
                             table(["模块", "例化名", "千门", "自己的", "占", "触发器", "RAM 位"], rows, 22)]), s["tree"])


def t_coremark() -> None:
    """照 CoreMark 的规则跑：两组种子，各满 10 秒"""
    lat, config = 10, "full"
    SIMS[config] = flow.build(config, fast=True)

    def one(program: str) -> tuple[str, dict]:
        elf = bench.build(program, isa_of(config))
        key = hashlib.sha256((SIMS[config].parent / "stamp").read_bytes() + elf.read_bytes() + b"coremark").hexdigest()[:32]
        log, js = CACHE / f"{key}.log", CACHE / f"{key}.json"
        if not log.exists():
            part = js.with_suffix(".part")
            p = flow.run([str(SIMS[config]), "--ram", "1M", "--lat", str(lat), "--json", str(part), str(elf)])
            if p.returncode:
                raise SystemExit(f"{program}：\n{p.stdout[-3000:]}")
            part.replace(js)
            log.write_text(p.stdout, encoding="utf-8")
        return log.read_text(encoding="utf-8"), json.loads(js.read_text())
    CACHE.mkdir(parents=True, exist_ok=True)
    (perf_log, perf), (valid_log, valid) = flow.parallel([lambda n=n: one(n) for n in ("coremark_long", "coremark_valid")])
    for name, log in (("性能", perf_log), ("验证", valid_log)):
        if "Correct operation validated" not in log:
            raise SystemExit(f"CoreMark 的{name}运行没有通过校验：\n{log}")
    get = lambda log, key: next(x.split(":", 1)[1].strip() for x in log.splitlines() if x.startswith(key))
    iterations = int(get(perf_log, "Iterations  "))
    score = iterations / (perf["cycles"] / 1e6)
    memory = f"代码和数据都在总线那头的 RAM，latency {lat} 个周期 / 4 KiB I-cache、4 KiB D-cache，和核同频"
    printed = perf_log[:perf_log.index("\nPASS")]                                # 后面是仿真程序自己的总结
    save("coremark", "\n".join([
        "CoreMark，在 RTL 仿真上跑出来的（不是芯片），每条指令都和 ISS 核对过；源文件和官方的校验值一致", "",
        f"CoreMark/MHz 1.0 : {score:.3f} / {get(perf_log, 'Compiler version')} {get(perf_log, 'Compiler flags')} / {memory}", "",
        f"性能运行（种子 0,0,0x66）：{iterations} 圈，{perf['cycles']} 个周期，CPI = {perf['cycles'] / perf['instructions']:.3f}，按 40 MHz 算 {perf['cycles'] / 4e7:.1f} 秒",
        f"验证运行（种子 0x3415,0x3415,0x66）：{valid['cycles']} 个周期，按 40 MHz 算 {valid['cycles'] / 4e7:.1f} 秒", "", "性能运行的输出：", printed]),
        {"coremark_per_mhz": score, "iterations": iterations, "latency": lat, "performance": perf, "validation": valid})


TABLES = {"ladder": t_ladder, "without": t_without, "why": t_why, "bpred": t_bpred, "icache": t_icache, "dcache": t_dcache, "write": t_write, "code": t_code,
          "hardware": t_hardware, "units": t_units, "coremark": t_coremark}


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("names", nargs="*", help="表的名字；不写就是全部")
    ap.add_argument("--list", action="store_true")
    a = ap.parse_args()
    if a.list:
        for name, f in TABLES.items():
            print(f"{name:<10} {f.__doc__}")
        return 0
    for name in a.names or TABLES:
        if name not in TABLES:
            raise SystemExit(f"没有 {name} 这张表；有：{' '.join(TABLES)}")
        TABLES[name]()
    return 0


if __name__ == "__main__":
    sys.exit(main())

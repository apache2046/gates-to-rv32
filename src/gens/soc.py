"""“SoC 与 C 程序”那一章里由实测数据生成的图和表。"""
import importlib.util
import json
import re

import chart
import markup
from env import ROOT
from figlib import Fig
from genlib import GenError, chart_figure, code, data_block, gen, run, table

DEPS = ["cpu/sys/rtl/*.sv", "cpu/multi/*.sv"]


def js(what: str):
    return json.loads(run(f"python3 -B tables.py {what} --json", "soc", deps=DEPS).out.splitlines()[-1])


# ─────────────────────────────── RAM 里怎么放 ───────────────────────────────
@gen("soc_layout")
def layout(pg, pos, kw, cap):
    """linkcheck 装进 RAM 之后的样子：段的地址和大小、gp、栈，全部取自 size 和 nm。"""
    sec = {m[0]: (int(m[1], 16), int(m[2], 16)) for m in re.findall(r"^(\.\w+)\s+(0x[0-9a-f]+)\s+(0x[0-9a-f]+)$", run("make -s sections-linkcheck", "soc").out, re.M)}
    sym = {m[1]: int(m[0], 16) for m in re.findall(r"^([0-9a-f]{8}) \w (\S+)$", run("make -s symbols-linkcheck", "soc").out, re.M)}
    if not (sym["_start"] == 0x80000000 and sym["__stack_top"] == 0x80020000 and sec[".data"][0] == 16 and sym["__bss_end"] < sym["__global_pointer$"]):
        raise GenError(f"soc_layout：{sec} {sym}")
    f = Fig(840, 470)
    f.text(118, 18, "每个目标文件里都有几段", 13.5, "f-ink", weight=700)
    f.text(556, 18, "链接以后，RAM 里的样子", 13.5, "f-ink", weight=700)
    role = {".init": "gold", ".text": "comb", ".rodata": "io", ".data": "mem", ".bss": "ctl"}
    files = [("crt0.o", [".init"]), ("trap.o", [".text"]), ("printf.o", [".text", ".rodata"]), ("irq.o", [".text", ".rodata", ".bss"]), ("linkcheck.o", [".text", ".rodata", ".data", ".bss"])]
    y, port = 38, {}
    for name, parts in files:
        h = 22 + 21 * len(parts)
        f.rect(24, y, 188, h, "f-paper", 6, 'stroke-width="1.2"')
        f.text(34, y + 12, name, 12, "f-ink", mono=True, weight=700, anchor="start")
        for i, s in enumerate(parts):
            r = f.rect(34, y + 21 + 21 * i, 168, 18, f"f-{role[s]}", 3, 'stroke-width="1"')
            f.text(r.cx, r.cy, s, 11.5, "f-ink", mono=True, weight=600)
            port.setdefault(s, []).append((r.x2, r.cy))
        y += h + 8
    # RAM：高度示意，地址是真的
    x, w = 440, 232
    rows = [(".init", 34, "_start：crt0.S", sym["_start"]), (".text", 62, "trap_entry、printf、main……", sym["trap_entry"]), (".rodata", 38, "字符串、常数表", sec[".rodata"][1]),
            (".data", 38, "four[4]，有初值", sec[".data"][1]), (".bss", 50, "zero[256]、中断处理函数的表", sec[".bss"][1])]
    yy, mid = 38, {}
    for s, h, what, addr in rows:
        f.rect(x, yy, w, h, f"f-{role[s]}", 4, 'stroke-width="1.4"')
        f.text(x + 10, yy + h / 2, s, 12.5, "f-ink", mono=True, weight=700, anchor="start")
        f.text(x + w - 10, yy + h / 2, what, 11.8, "f-ink2", anchor="end")
        f.text(x - 8, yy + 9, f"0x{addr:08x}", 11.2, "f-dim", mono=True, anchor="end")
        mid[s] = yy + h / 2
        yy += h + 2
    for s, pts in port.items():
        for k, (px, py) in enumerate(pts):
            f.line(px + 2, py, x - 90, mid[s] + 4, role=role[s], width=1.3, arrow=True)
    heap = yy
    f.rect(x, heap, w, 92, "f-paper", 4, 'stroke-width="1.1" stroke-dasharray="4 4"')
    f.text(x + w / 2, heap + 20, "空着", 12.5, "f-dim")
    f.text(x + w / 2, heap + 40, "NEWLIB=1 时，malloc 从这头往下拿", 11.5, "f-dim")
    f.text(x - 8, heap + 9, f"0x{sym['__heap_start']:08x}", 11.2, "f-dim", mono=True, anchor="end")
    top = heap + 94
    f.rect(x, top, w, 58, "f-hot", 4, 'stroke-width="1.4"')
    f.text(x + w / 2, top + 20, "栈", 13.5, "f-ink", weight=700)
    f.text(x + w / 2, top + 40, "至少给它留 4 KiB", 11.8, "f-ink2")
    f.wire((x + w / 2, top - 2), "v", top - 30, role="hot", width=2)
    f.text(x - 8, top + 52, f"0x{sym['__stack_top']:08x}", 11.2, "f-dim", mono=True, anchor="end")
    f.text(x + w + 12, top + 52, "◀ sp 从这里开始", 12, "t-hot", anchor="start", weight=650)
    f.text(x + w + 12, mid[".bss"] - 2, "◀ crt0 清零", 12, "t-ctl", anchor="start", weight=650)
    f.text(x + w + 12, mid[".init"], "◀ 复位后从这里开始", 12, "t-gold", anchor="start", weight=650)
    f.text(x + w + 12, mid[".data"], f"◀ gp ± 2 KiB 够得着", 12, "t-mem", anchor="start", weight=650)
    for m in f.lint():
        pg.warns.append(f"soc_layout：{m}")
    pg.stats["fig"] += 1
    return markup.figure(pg, f.svg(), cap, cls="draw", ident="soc_layout", src="实测 · make sections-linkcheck、symbols-linkcheck")


# ─────────────────────────────── printf 有多大 ───────────────────────────────
@gen("soc_sizes")
def sizes(pg, pos, kw, cap):
    rows = js("sizes")
    own, nano, full = rows
    if not (own["text"] < 1500 < nano["text"] < 8000 < full["text"]):
        raise GenError(f"soc_sizes：{rows} 和正文的说法对不上")
    return table(["<code>hello</code> 用的 <code>printf</code>", "指令和常数", "<code>.data</code>", "<code>.bss</code>"],
                 [[r["name"].replace("printf.c", "<code>printf.c</code>"), f"{r['text']:,}", f"{r['data']:,}", f"{r['bss']:,}"] for r in rows], ".rrr")


# ─────────────────────────────── 换一颗核 ───────────────────────────────
@gen("soc_cores")
def cores(pg, pos, kw, cap):
    rows = js("cores")
    multi, bare, full = rows
    if not (bare["near"] < multi["near"] and bare["far"] > multi["far"] and full["far"] < 1.1 * full["near"] and full["bus"] < 1000 and 80000 < bare["bus"] < 90000 and 1.2 < bare["bus"] / multi["bus"] < 1.4):
        raise GenError(f"soc_cores：{rows} 和正文的说法对不上")
    names = ["core_multi", "core_sys，没有 cache", "core_sys，全部打开"]
    art = chart.group_col(names, [("RAM 等 1 个周期", [round(r["near"] / 1000) for r in rows]), ("RAM 等 10 个周期", [round(r["far"] / 1000) for r in rows])],
                          title="同一份 primes，跑完要多少千个周期", unit=" 千", pw=560)
    return chart_figure(pg, [art], cap, ["处理器", "RAM 等 1 个周期", "RAM 等 10 个周期", "往总线上发的请求"],
                        [[n, f"{r['near']:,}", f"{r['far']:,}", f"{r['bus']:,} 次"] for n, r in zip(names, rows)],
                        ident="soc_cores", src=f"实测 · tables.py cores，{multi['insns']:,} 条 RV32I 指令")


# ─────────────────────────────── 跑得多快 ───────────────────────────────
@gen("soc_speed")
def speed(pg, pos, kw, cap):
    rows = js("speed")
    rate = {r["name"]: (r["insns"] / r["seconds"], r["cycles"] / r["seconds"]) for r in rows}
    ratio = rate["Verilator，core_multi"][1] / rate["Icarus，core_multi"][1]
    if not (100 < ratio < 2000 and rate["Verilator，core_sys"][1] > 1e6 and rate["指令集模拟器 iss"][0] > 10 * rate["Verilator，core_sys"][0]):
        raise GenError(f"soc_speed：{rows} 和正文的说法对不上")

    def human(v: float) -> str:
        return "–" if not v else f"{v / 1e6:.1f} 百万" if v >= 1e6 else f"{v / 1e3:,.0f} 千" if v >= 1e4 else f"{v / 1e3:.1f} 千"
    body = [[r["name"].replace("core_sys", "<code>core_sys</code>").replace("core_multi", "<code>core_multi</code>").replace("iss", "<code>iss</code>"),
             human(rate[r["name"]][0]), human(rate[r["name"]][1])] for r in rows]
    return table(["谁来跑 <code>primes</code>", "每秒执行的指令", "每秒仿真的周期"], body, ".rr")


# ─────────────────────────────── 一次中断多贵 ───────────────────────────────
@gen("soc_isr")
def isr(pg, pos, kw, cap):
    lib, attr = js("isr")
    if not (attr["insns"] < 25 < lib["insns"] < 100 and lib["cycles"] > attr["cycles"]):
        raise GenError(f"soc_isr：{lib} {attr} 和正文的说法对不上")
    return table(["处理函数怎样进来", "指令", "周期", "第一次的周期"],
                 [["<code>interrupt</code> 属性，直接放进 <code>mtvec</code>", str(attr["insns"]), str(attr["cycles"]), str(attr["first"])],
                  ["<code>trap.S</code> → <code>trap_handler</code> → 普通 C 函数", str(lib["insns"]), str(lib["cycles"]), str(lib["first"])]], ".rrr")


# ─────────────────────────────── 地址部件的数据 ───────────────────────────────
@gen("soc_mapdata")
def mapdata(pg, pos, kw, cap):
    """soc_top.sv 的地址表和 soc.h 的寄存器表，嵌进页面给部件 mmio 用。"""
    spec = importlib.util.spec_from_file_location("check_map", ROOT / "soc/sw/check_map.py")
    m = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(m)
    places, _ = m.from_rtl()
    top = (ROOT / "soc/rtl/soc_top.sv").read_text(encoding="utf-8")
    h = (ROOT / "soc/sw/lib/soc.h").read_text(encoding="utf-8")
    regs = {}
    for name, size, base, off, note in re.findall(r"^#define (\w+)\s+REG(8|32)\((\w+)_BASE(?: \+ (0x[0-9a-f]+|\d+))?\)\s*(?://\s*(.*))?$", h, re.M):
        regs.setdefault(base, []).append([int(off or "0", 0), int(size) // 8, name, note or ""])
    here = ["FINISHER", "CLINT", "PLIC", "UART", "GPIO"]
    if any(n not in regs for n in here) or "UART_LSR" not in [r[2] for r in regs["UART"]]:
        raise GenError(f"soc_mapdata：{regs}")
    zh = {"FINISHER": "关机口", "CLINT": "CLINT", "PLIC": "PLIC", "UART": "UART", "GPIO": "GPIO"}
    ram = int(re.search(r"RAM_BYTES\s*= (\d+) \* 1024", top)[1]) * 1024
    return data_block("soc-map-data", {"ram": [places["RAM"][0], ram], "bridge": [0, 0x20000000],
                                       "dev": [[n, zh[n], places[n][0], places[n][1], sorted(regs[n])] for n in here]})

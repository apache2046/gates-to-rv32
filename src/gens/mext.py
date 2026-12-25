"""《M 扩展》一章的生成器。时空图的画法 draw_view 也给《C 扩展》《分支预测》两章用。"""
from __future__ import annotations

import json
import shlex
from html import escape

import chart
import markup
import runner
from figlib import Fig
from genlib import GenError, chart_figure, gen, table

HERE = "labs/mext"
CORE = ["cpu/sys/rtl", "cpu/sys/tb", "cpu/sys/flow.py"]              # 整颗核的仿真都和它们有关
VIEW = [f"{HERE}/sysview.py", f"{HERE}/sysview.sv", "tools/rvasm.py", "tools/rvsim.py", *CORE]
ROLE = {"F1": "io", "F2": "io", "D": "ctl", "X": "comb", "M": "mem", "W": "seq"}


def ask(cmd: str, scope: list[str], cwd: str = HERE):
    """运行一条输出 JSON 的命令。scope 写清它和哪些文件有关：别的文件改了，慢的命令不用重跑。"""
    res = runner.run(cmd, cwd, scope=scope)
    if res.rc:
        res.forget()
        raise GenError(f"`{cmd}`（{cwd}）返回 {res.rc}\n{res.out[-1500:]}")
    return json.loads(res.out[res.out.index(res.out.lstrip()[0]):])


def said(kw: dict, key: str, value) -> None:
    """正文里写了这个数，就把它也写在 @gen 后面；和这次量到的不一样，构建就报错"""
    if key in kw and kw[key] != str(value):
        raise GenError(f"正文说 {key} 是 {kw[key]}，这次量到的是 {value}")


# ───────────────────────── 时空图 ─────────────────────────
def draw_view(d: dict, *, cuts: list[tuple[int, int]] = (), label_w: float = 178, arrows: bool = True, width: float = 840, skip: tuple[str, ...] = ()) -> Fig:
    """d 是 sysview.py --json 的输出。cuts = [(6, 18)]：第 6 到 18 个周期合成一格“…”（从 1 开始的那一段直接不画）。
    skip：反汇编以这些词开头的行不画。"""
    n = d["cycles"]

    def hidden(t: int) -> bool:
        return any(a <= t <= b for a, b in cuts)
    rows = [{**r, "cells": {int(t): c for t, c in r["cells"].items()}, "why": {int(t): c for t, c in r["why"].items()}, "src": {int(t): c for t, c in r["src"].items()}}
            for r in d["rows"] if not any(r["text"].startswith(s) for s in skip)]
    rows = [r for r in rows if any(not hidden(t) for t in r["cells"])]
    shown = [t for t in range(1, n + 1) if not hidden(t)]
    folds = sorted(a for a, b in cuts if a > 1)
    slots = len(shown) + 0.9 * len(folds)
    cw = min(34.0, (width - label_w - 8) / slots)
    rh, top = 27, 46 if d.get("irqs") else 26
    f = Fig(round(label_w + slots * cw + 8), top + rh * len(rows) + 4)
    bottom = top + rh * len(rows) - 4

    def x(t: int) -> float:
        return label_w + (sum(s < t for s in shown) + 0.9 * sum(a < t for a in folds)) * cw
    small = 10.5 if cw > 17 else 9.5
    for t in shown:
        f.text(x(t) + cw / 2, top - 14, str(t), small, "f-dim", mono=True)
    for a in folds:
        gx = x(a) + 0.45 * cw
        f.text(gx, top - 14, "…", 11, "f-dim")
        f.raw(f'<path d="M{gx:g},{top - 4:g} V{bottom:g}" class="b-none s-dim" stroke-width="1.2" stroke-dasharray="2 4"/>')
    for t, what in d.get("irqs", []):                            # 中断：哪个周期来的，哪个周期响应的
        if not hidden(t):
            f.text(x(t) + cw / 2, 10, what, 11.5, "t-hot", weight=700)
            f.raw(f'<path d="M{x(t) + cw / 2:g},{top - 6:g} V{bottom:g}" class="b-none s-hot" stroke-width="1.4" stroke-dasharray="5 4" opacity=".75"/>')
    where: dict[tuple[int, int], tuple[float, float]] = {}
    for i, r in enumerate(rows):
        y, cells = top + i * rh, r["cells"]
        f.text(4, y + (rh - 6) / 2, "nop" if r["text"] == "addi zero, zero, 0" else r["text"], 11.5, "f-ink", anchor="start", mono=True, weight=600)
        for t, name in cells.items():
            if hidden(t):
                continue
            bx = x(t)
            where[(i, t)] = (bx + cw / 2, y)
            if name == "q":
                f.raw(f'<circle cx="{bx + cw / 2:g}" cy="{y + (rh - 6) / 2:g}" r="2.6" class="f-dim"/>')
                continue
            again, dead = cells.get(t + 1) == name, r["killed"] == t      # 还要在这一级待下去：虚线框；被作废：打叉
            role = ROLE[name]
            f.raw(f'<rect x="{bx + 1.2:g}" y="{y:g}" width="{cw - 2.4:g}" height="{rh - 6:g}" rx="4" class="f-{role}" stroke-width="1.3"'
                  + (' stroke-dasharray="3 2.5"' if again else "") + (' opacity=".5"' if dead or again else "") + "/>")
            f.text(bx + cw / 2, y + (rh - 6) / 2, name, small, f"t-{role}", mono=True, weight=700)
            if dead:
                e = min(5, cw / 4)
                f.raw(f'<path d="M{bx + e:g},{y + 3:g} L{bx + cw - e:g},{y + rh - 9:g} M{bx + cw - e:g},{y + 3:g} L{bx + e:g},{y + rh - 9:g}" class="b-none s-hot" stroke-width="1.8"/>')
    if arrows:                                                   # forwarding：同一个周期里，从 M 或 W 段的那一行指到 X 段的这一行
        for i, r in enumerate(rows):
            for t, src in sorted(r["src"].items()):
                if (i, t) not in where or r["killed"] == t:
                    continue
                stays = r["cells"].get(t + 1) == "X"
                # 还要等下去的周期里，M 段那个来源是“还没有好”的，不画；W 段的当场收下，画
                for s in sorted({s for s in src if s == "2" or (s == "1" and not stays)}):
                    j = next((j for j in range(i) if rows[j]["cells"].get(t) == ("M" if s == "1" else "W")), None)
                    if j is not None:
                        px, py = where[(j, t)]
                        f.wire((px + cw * 0.3, py + rh - 6), "v", where[(i, t)][1] - 1, role="hot", width=1.6)
    return f


def view_cmd(kw: dict) -> str:
    """把 @gen 的参数变成 sysview.py 的命令行；页面上给读者看的是对应的 make 命令"""
    cmd = ["python3 -B sysview.py", f"prog/{kw['prog']}.s", f"--config {kw.get('config', 'ideal')}", f"--n {kw.get('n', '24')}", "--json"]
    if "at" in kw:
        cmd.append(f"--at {kw['at']}")
    if "bug" in kw:
        cmd.append(f"--bug {kw['bug']}")
    if "lat" in kw:
        cmd.append(f"-- --lat {kw['lat']}")
    return " ".join(cmd)


def make_cmd(kw: dict) -> str:
    out = f"make view-{kw['prog']}" + (f" AT={kw['at']}" if "at" in kw else "") + (f" T={kw['n']}" if "n" in kw else "")
    for key, name in (("config", "C"), ("lat", "LAT"), ("bug", "BUG")):
        if key in kw:
            out += f" {name}={shlex.quote(kw[key])}"
    return out


@gen("mext_view")
def mext_view(pg, pos, kw, cap):
    """@gen mext_view prog=wait at=again:2 n=30 cut=6-18,25-27 skip=lui;addi_t0 [config= lat= bug= label=] id=… :: 图注"""
    d = ask(view_cmd(kw), [f"{HERE}/prog/{kw['prog']}.s", *VIEW])
    cuts = [tuple(int(v) for v in c.split("-")) for c in kw["cut"].split(",")] if "cut" in kw else []
    f = draw_view(d, cuts=cuts, skip=tuple(s.replace("_", " ") for s in kw.get("skip", "").split(";") if s), label_w=float(kw.get("label", 178)))
    for w in f.lint():
        pg.warns.append(f"时空图 {kw.get('id')}：{w}")
    pg.stats["fig"] += 1
    return markup.figure(pg, f.svg(), cap, cls="draw", ident=kw.get("id"), src="core_sys 仿真 · " + make_cmd(kw))


# ───────────────────────── 三种等法 ─────────────────────────
@gen("mext_elastic")
def mext_elastic(pg, pos, kw, cap):
    """同一串东西在“全局停顿”和“各等各的”两条流水线上，画成上下两张小时空图。cycles=17,12 是正文里写的数"""
    res = runner.run('make -s sim-elastic PLUS="+seq=seq_five.txt +log=build/five.log"', HERE, save=["build/five.log"],
                     scope=[f"{HERE}/*.sv", f"{HERE}/seq_five.txt", "labs/stream/fifo.sv"])
    if res.rc:
        raise GenError(res.out)
    log = res.files["build/five.log"].read_text()
    seen: dict[int, dict[int, dict[int, int]]] = {0: {}, 1: {}}              # 哪条流水线 → 第几件 → {周期: 第几级}
    for line in log.splitlines():
        k, t, *st = line.split()
        if int(k) < 2:
            for stage, who in enumerate(st):
                if who != "-":
                    seen[int(k)].setdefault(int(who), {})[int(t)] = stage
    names, roles = "ABCDE", ["io", "ctl", "comb", "mem"]
    ends = [max(t for r in seen[k].values() for t in r) for k in seen]
    said(kw, "cycles", ",".join(map(str, ends)))
    n, cw, rh, x0 = max(ends), 38, 25, 96
    f = Fig(840, 366)
    for k, title in ((0, "全局停顿：一个等，全都等"), (1, "各等各的：做完了、下一级有位置，就走")):
        y0 = 26 + k * 176
        last = max(t for r in seen[k].values() for t in r)
        f.text(8, y0, title, 13.5, "f-ink", anchor="start", weight=700)
        f.text(x0 + n * cw + 8, y0, f"{last} 个周期", 13, "t-hot" if k == 0 else "t-mem", anchor="end", weight=700)
        for t in range(1, n + 1):
            f.text(x0 + (t - 1) * cw + cw / 2, y0 + 20, str(t), 10.5, "f-dim", mono=True)
        for i in sorted(seen[k]):
            y = y0 + 30 + i * rh
            f.text(x0 - 14, y + 10, names[i], 13, "f-ink", anchor="end", weight=700, mono=True)
            cells = seen[k][i]
            first: dict[int, int] = {}
            for t in sorted(cells):
                s = cells[t]
                first.setdefault(s, t)
                want = [int(v) for v in (runner.ROOT / HERE / "seq_five.txt").read_text().split("\n")[i].split()][1 + s]
                idle = t - first[s] + 1 > want                      # 已经做完了，只是走不掉
                role = roles[s]
                f.raw(f'<rect x="{x0 + (t - 1) * cw + 1.2:g}" y="{y:g}" width="{cw - 2.4:g}" height="{rh - 5:g}" rx="4" class="f-{role}" stroke-width="1.3"'
                      + (' stroke-dasharray="3 2.5" opacity=".42"' if idle else "") + "/>")
                f.text(x0 + (t - 1) * cw + cw / 2, y + (rh - 5) / 2, str(s), 11, f"t-{role}", mono=True, weight=700)
    for w in f.lint():
        pg.warns.append(f"图 mext_elastic：{w}")
    pg.stats["fig"] += 1
    return markup.figure(pg, f.svg(), cap, cls="draw", ident="mext_elastic", src="仿真 · make sim-elastic PLUS=+seq=seq_five.txt")


# ───────────────────────── 数据图 ─────────────────────────
@gen("mext_soft")
def mext_soft(pg, pos, kw, cap):
    rows = ask("python3 -B soft.py --json", [f"{HERE}/soft.py", "cpu/bench/*", "iss/*.cpp", "iss/*.h"])
    bars = [(r["name"], [100 - 100 * (r["soft"]["乘"][0] + r["soft"]["除"][0]) / r["soft"]["total"], 100 * r["soft"]["乘"][0] / r["soft"]["total"],
                         100 * r["soft"]["除"][0] / r["soft"]["total"]]) for r in rows]
    svg = chart.stack_hbar(bars, ["程序自己的指令", "乘法函数", "除法函数"], title="只用 RV32I：执行的指令落在哪里（%）", unit="%", w=640, digits=0)
    tab = [[escape(r["name"]), f"{r['soft']['total']:,}", f"{r['soft']['乘'][0]:,}", f"{r['soft']['除'][0]:,}", f"{r['hard']['total']:,}", f"{r['hard']['hw']:,}",
            f"{r['soft']['total'] / r['hard']['total']:.2f}"] for r in rows]
    return chart_figure(pg, [svg], cap, ["程序", "RV32I 指令数", "其中乘法函数", "其中除法函数", "RV32IM 指令数", "其中乘除指令", "之比"], tab, ident="mext_soft")


@gen("mext_divtime")
def mext_divtime(pg, pos, kw, cap):
    res = runner.run("make -s sim-muldiv PLUS=+time", HERE, scope=[f"{HERE}/tb_muldiv.sv", "cpu/sys/rtl/muldiv.sv"])
    got = {int(p[2]): int(p[3]) for p in (t.split() for t in res.out.splitlines()) if p[:2] == ["TIME", "divu"]}
    if len(got) != 33:
        raise GenError(res.out)
    for item in kw.get("at", "").split():                        # at="0:6 8:13"：正文里提到的几个点，位数:周期
        w, c = item.split(":")
        said({w: c}, w, got[int(w)])
    svg = chart.col_chart([got[k] for k in range(33)], [str(k) for k in range(33)], title="一次除法在 X 段待几个周期（除数是 3）", xlabel="被除数有几位有效数字（二进制）", unit=" 个周期", pw=640, h=240)
    rows = [[f"{lo} – {hi}" if hi > lo else str(lo), str(got[lo])] for lo, hi in ((0, 0), (1, 8), (9, 16), (17, 24), (25, 32)) if got[lo] == got[hi]]
    return chart_figure(pg, [svg], cap, ["被除数的位数", "周期"], rows, ident="mext_divtime")


@gen("mext_worth")
def mext_worth(pg, pos, kw, cap):
    rows = ask("python3 -B worth.py speed --json", [f"{HERE}/worth.py", f"{HERE}/sysview.py", "cpu/bench/*", *CORE])
    cyc = [[x["cycles"] for x in r["runs"]] for r in rows]
    svg = chart.group_col([r["name"] for r in rows], [("没有 M 扩展", [100.0 for _ in rows]), ("乘除都逐位算", [100 * c[1] / c[0] for c in cyc]), ("流水线乘法 + 逐位除法", [100 * c[2] / c[0] for c in cyc])],
                          title="周期数，以没有 M 扩展的核为 100", pw=640, digits=0)
    tab = [[escape(r["name"]), *(f"{v:,}" for v in c), f"{c[0] / c[1]:.2f}", f"{c[0] / c[2]:.2f}"] for r, c in zip(rows, cyc)]
    return chart_figure(pg, [svg], cap, ["程序", "没有 M 扩展", "逐位乘除", "流水线乘法", "逐位：快到几倍", "流水线：快到几倍"], tab, ident="mext_worth")


@gen("mext_latency")
def mext_latency(pg, pos, kw, cap):
    rows = ask("python3 -B worth.py latency --json", [f"{HERE}/worth.py", f"{HERE}/sysview.py", "cpu/bench/*", *CORE])
    lats = ["1", "5", "10", "15", "20", "25", "30"]
    cpi = {r["name"]: [x["cycles"] / x["instructions"] for x in r["runs"]] for r in rows}
    svg = chart.line_chart([("coremark", cpi["coremark"])], lats, title="没有 cache 时的 CPI", xlabel="存储器的 latency（周期）", pw=420, h=250)
    tab = [[escape(n), *(f"{v:.2f}" for v in vs)] for n, vs in cpi.items()]
    return chart_figure(pg, [svg], cap, ["程序", *(f"latency {x}" for x in lats)], tab, ident="mext_latency")


@gen("mext_cost")
def mext_cost(pg, pos, kw, cap):
    """三种核各要多少资源：ECP5（LUT、触发器、DSP、频率）和 sky130（面积）。slow=8 fast=45 是正文里写的面积增加（%）"""
    fpga = ask("python3 -B fpga.py --core off off_m off_fastmul --seeds 3 --json", [f"{HERE}/fpga.py", "cpu/sys/rtl", "cpu/sys/tb/synth_sys.sv", "cpu/sys/flow.py"])
    chip = [ask(f"python3 -B tools/asic.py synth {n} --table labs/mext/designs.txt --json", ["labs/mext/designs.txt", "tools/asic.py", "cpu/sys/rtl"], ".") for n in ("mext_none", "mext_slow", "mext_fast")]
    area = [c["area"] for c in chip]
    said(kw, "slow", round(100 * (area[1] / area[0] - 1)))
    said(kw, "fast", round(100 * (area[2] / area[0] - 1)))
    speed, spread = [r["mhz"] for r in fpga], max(r["all"][-1] / r["all"][0] for r in fpga)
    if max(speed) / min(speed) > 1.08 or spread < 1.04:
        raise GenError(f"正文说三种核的频率差不了几个百分点，和换一个种子差不多：{speed} {spread}")
    rows = []
    for name, r, a in zip(("没有 M 扩展", "乘除都逐位算", "流水线乘法 + 逐位除法"), fpga, area):
        more = "" if r is fpga[0] else f"（+{100 * (r['LUT'] / fpga[0]['LUT'] - 1):.0f}%）"
        big = "" if a is area[0] else f"（+{100 * (a / area[0] - 1):.0f}%）"
        rows.append([name, f"{r['LUT']:,}{more}", f"{r['FF']:,}", str(r["DSP"] or "—"), f"{r['mhz']:.0f}（{r['all'][0]:.0f} – {r['all'][-1]:.0f}）", f"{a:,.0f}{big}"])
    return table(["配置", "ECP5 查找表", "触发器", "DSP 块", "最高频率 MHz（3 个种子）", "sky130 标准单元 µm²"], rows, "." + "r" * 5)


@gen("mext_matrix")
def mext_matrix(pg, pos, kw, cap):
    """nokill=33 irqmid=5：正文里写的，第几个随机程序抓住了它；missed=：官方测试两遍都放过的是哪几个"""
    rows = ask("python3 -B matrix.py --json", [f"{HERE}/matrix.py", f"{HERE}/sysview.py", f"{HERE}/tb_muldiv.sv", "cpu/sys/bugs", "cpu/tests/hex/platform", *CORE])
    for r in rows:
        said(kw, r["name"].split("__")[1], r["random"])
    said(kw, "missed", ",".join(sorted(r["name"].split("__")[1] for r in rows if not r["official"] and not r["official_random"])))

    def mark(ok, text=""):
        return f'<b style="color:var(--mem)">✓</b> {text}'.strip() if ok else '<b style="color:var(--hot)">✗</b>'
    out = []
    for r in rows:
        unit = "—" if r["unit"] == "-" else mark(r["unit"])
        out.append([escape(r["why"]), f"<code>{escape(r['name'])}</code>", unit, mark(r["official"], f"<code>{escape(r['official'])}</code>"),
                    mark(r["random"], f"第 {r['random']} 个" if r["random"] else "")])
    return table(["错在哪", "文件", "单独测部件", "官方指令测试", "随机程序"], out, "..c..")


@gen("mext_fvtime")
def mext_fvtime(pg, pos, kw, cap):
    scope = [f"{HERE}/fv.py", f"{HERE}/div_fv.sv", "labs/fsmd/divseq.sv"]
    direct = {r["n"]: r for r in ask("python3 -B fv.py direct 8 16 --limit 15 --json", scope)}
    step = {r["n"]: r for r in ask("python3 -B fv.py step 8 16 32 --json", scope)}
    if direct[16]["ok"] is not None or not direct[8]["ok"] or not all(r["ok"] for r in step.values()) or step[32]["secs"] > 14:
        raise GenError(f"正文说直接问 16 位 15 秒没有结论，逐步的 32 位只要几秒：{direct} {step}")

    def show(r):
        return "—" if r is None else "15 秒没有结论" if r["ok"] is None else f"{r['secs']:.1f} 秒"
    rows = [[name, *(show(d.get(n)) for n in (8, 16, 32))] for name, d in (("直接问 <code>a = q × b + r</code>", direct), ("逐步的不变式", step))]
    return table(["怎么问", "8 位", "16 位", "32 位"], rows, ".rrr")

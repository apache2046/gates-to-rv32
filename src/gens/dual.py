"""《双发射》（dual）按实测数据画的图和表。数据全部来自 cpu/dual 的 make 目标：仿真、周期模型、综合。

时空图的画法 spacetime() 下一章《乱序执行》也用。几个慢的命令写明了依赖（measured），别的文件改了不必重跑。
"""
from __future__ import annotations

import json
import math
import re

import chart
import markup
import runner
from figlib import Fig, tw
from genlib import GenError, chart_figure, gen, run, table

LAB = "cpu/dual"
ROLE = {"IF": "io", "ID": "ctl", "EX": "comb", "MEM": "mem", "WB": "seq"}
RTL = [f"{LAB}/*.sv", f"{LAB}/tb/*.sv", f"{LAB}/tb/*.cpp"]
BENCH = RTL + [f"{LAB}/measure.py", f"{LAB}/model.py"] + [f"cpu/bench/{x}" for x in ("build.py", "kernels", "coremark", "dhrystone", "runtime")]


def measured(cmd: str, scope: list[str], timeout: int = 14400, cwd: str = LAB) -> dict:
    """运行一条打印 JSON 的命令，返回最后一行的数据。"""
    res = runner.run(cmd, cwd, scope=scope, timeout=timeout)
    if res.rc or not res.out.strip().split("\n")[-1].startswith("{"):
        res.forget()
        raise GenError(f"`{cmd}`（{cwd}）返回 {res.rc}\n{res.out[-1500:]}")
    return json.loads(res.out.strip().split("\n")[-1])


def drawn(pg, f: Fig, name: str, cap: str, ident: str, src: str) -> str:
    for w in f.lint():
        pg.warns.append(f"图 {name}：{w}")
    pg.stats["fig"] += 1
    return markup.figure(pg, f.svg(), cap, cls="draw", ident=ident, src=src)


def claim(kw: dict, got: dict[str, object]) -> None:
    """正文写了什么数，就在 must= 里再写一遍；和实测对不上，构建就报错。must="a=1.23;b=4" """
    for item in filter(None, kw.get("must", "").split(";")):
        k, _, want = item.partition("=")
        if k not in got:
            raise GenError(f"must= 里的 {k} 没有这一项，有的是 {sorted(got)}")
        if str(got[k]) != want:
            raise GenError(f"正文说 {k} 是 {want}，实测是 {got[k]}")


# ─────────────────────────── 时空图 ───────────────────────────
def short(text: str) -> str:
    """反汇编的写法换成源程序里的伪指令。"""
    for rx, to in ((r"^addi zero, zero, 0$", "nop"), (r"^addi (\w+), zero, (-?\w+)$", r"li \1, \2"), (r"^addi (\w+), (\w+), 0$", r"mv \1, \2"), (r"^jalr zero, 0\(ra\)$", "ret"),
                   (r"^jal zero, (.+)$", r"j \1"), (r"^bne (\w+), zero, ", r"bnez \1, "), (r"^csrrw zero, (\w+), (\w+)$", r"csrw \1, \2"), (r"^csrrs (\w+), (\w+), zero$", r"csrr \1, \2")):
        text = re.sub(rx, to, text)
    return "（数据）" if text.startswith(".word") else text


def spacetime(rows: list[dict], t0: int, t1: int, notes: dict[int, str] | None = None, width: int = 860) -> Fig:
    """rows 是 cpu/dual/pipeview.py --json 的 rows。一起走的两条用金色的框圈住 ID 以后的几格。notes：{pc: 右边写的话}。"""
    notes = notes or {}
    lab_w = 46 + max(max(tw(short(r["text"]), 12, True) for r in rows) * 1.02, 96)
    note_w = max([tw(s, 12) for r in rows if (s := notes.get(r["pc"]))] + [0]) + (16 if any(r["pc"] in notes for r in rows) else 0)
    n = t1 - t0 + 1
    cw = min(50.0, (width - 8 - lab_w - note_w) / n)
    rh = 28
    f = Fig(round(lab_w + cw * n + note_w + 8), 34 + rh * len(rows) + 6)
    f.text(lab_w - 10, 12, "时钟周期", 11.5, "f-dim", anchor="end")
    for t in range(t0, t1 + 1):
        x = lab_w + (t - t0 + .5) * cw
        f.text(x, 12, str(t), 12, "f-ink2", mono=True, weight=600)
        f.line(x - cw / 2, 24, x - cw / 2, 32 + rh * len(rows), role="io", width=.6)
    size = 11.5 if cw >= 42 else 11
    for k, r in enumerate(rows):
        y = 30 + k * rh
        dead = bool(r["dead"])
        f.text(4, y + 11, f"{r['pc'] & 0xfff:02x}", 11, "f-dim", anchor="start", mono=True)
        f.text(40, y + 11, short(r["text"]), 12, "f-dim" if dead else "f-ink", anchor="start", mono=short(r["text"]).isascii(), weight=600)
        marks = [(r[c], s) for c, s in zip("fdxmw", ROLE) if r[c]]
        end = r["dead"] or r["w"] or marks[-1][0]
        for j, (t, s) in enumerate(marks):
            until = marks[j + 1][0] if j + 1 < len(marks) else end + 1
            for c in range(t, until):
                if not t0 <= c <= t1:
                    continue
                x = lab_w + (c - t0) * cw
                if c > t and s in ("IF", "ID"):                       # 在取指队列里等
                    f.raw(f'<path d="M{x + 5:g},{y + 11:g} H{x + cw - 5:g}" class="b-none s-dim" stroke-width="1.6" stroke-dasharray="2 5"/>')
                    continue
                f.rect(x + 1.5, y, cw - 3, rh - 6, f"f-{ROLE[s]}", 5, 'stroke-width="1.4"' + (' stroke-dasharray="4 3"' if c > t else "") + (' opacity=".5"' if dead else ""))
                f.text(x + cw / 2, y + (rh - 6) / 2, s, size, f"t-{ROLE[s]}", mono=True, weight=700)
        if dead and t0 <= r["dead"] + 1 <= t1:
            x, m = lab_w + (r["dead"] + 1 - t0 + .5) * cw, y + (rh - 6) / 2
            f.raw(f'<path d="M{x - 6:g},{m - 6:g} L{x + 6:g},{m + 6:g} M{x + 6:g},{m - 6:g} L{x - 6:g},{m + 6:g}" class="b-none s-hot" stroke-width="2.2"/>')
        if r["pc"] in notes:
            f.text(lab_w + cw * n + 10, y + 11, notes[r["pc"]], 12, "f-ink2", anchor="start", weight=600)
        if r["pair"] > r["seq"] and k + 1 < len(rows) and rows[k + 1]["seq"] == r["pair"] and t0 <= r["d"] <= t1:
            last = min(max(r["w"] or r["dead"] or t1, rows[k + 1]["w"] or rows[k + 1]["dead"] or t1), t1)
            x = lab_w + (r["d"] - t0) * cw
            f.rect(x - .5, y - 3, (last - r["d"] + 1) * cw + 1, 2 * rh, "b-none s-gold", 7, 'stroke-width="1.8"')
    return f


@gen("dual_view")
def dual_view(pg, pos, kw, cap):
    """@gen dual_view prog=sum flags="DUAL=0" plus="+irq=36" t0=1 t1=14 queue=0 rows=12 notes="10:说明;14:说明"（pc 是十六进制）
    queue=0：没进过 ID 段就作废的不画。rows：最多几行。"""
    prog, flags = kw["prog"], (f" {kw['flags']}" if "flags" in kw else "") + (f" 'PLUS={kw['plus']}'" if "plus" in kw else "")
    d = json.loads(run(f"make -s pipe-{prog} VIEW=--json{flags}", LAB).out.strip().split("\n")[-1])
    t0, t1 = int(kw.get("t0", 1)), int(kw["t1"])
    rows = [r for r in d["rows"] if r["f"] <= t1 and (r["w"] or r["dead"] or t1) >= t0 and (kw.get("queue", "0") != "0" or r["d"] or not r["dead"])]
    rows = [r for r in rows if r["d"] >= t0 or not r["d"]] if kw.get("clean", "1") != "0" else rows
    rows = rows[:int(kw["rows"])] if "rows" in kw else rows
    notes = {int(k, 16): v for k, _, v in (x.partition(":") for x in filter(None, kw.get("notes", "").split(";")))}
    return drawn(pg, spacetime(rows, t0, t1, notes), "dual_view", cap, kw.get("id", f"view_{prog}"), f"make pipe-{prog}{flags}")


# ─────────────────────────── IPC 与账本 ───────────────────────────
def geomean(xs: list[float]) -> float:
    return math.exp(sum(map(math.log, xs)) / len(xs))


@gen("dual_ipc")
def dual_ipc(pg, pos, kw, cap):
    d = measured("make -s ipc MEASUREFLAGS=--json", BENCH)
    names = d["names"]
    ipc = [[d["rows"][n][k]["insns"] / d["rows"][n][k]["cycles"] for n in names] for k in range(3)]
    gain = [d["rows"][n][0]["cycles"] / d["rows"][n][2]["cycles"] for n in names]
    got = {f"{n}.{k}": f"{ipc[j][i]:.2f}" for i, n in enumerate(names) for j, k in enumerate(("one", "fixed", "two"))}
    got |= {f"{n}.gain": f"{gain[i]:.2f}" for i, n in enumerate(names)} | {"gain": f"{geomean(gain):.2f}"}
    got |= {f"cm.{k}": f"{2e6 / d['rows']['coremark'][j]['cycles']:.2f}" for j, k in enumerate(("one", "fixed", "two"))}
    claim(kw, got)
    rows = [[f"<code>{n}</code>", f"{d['rows'][n][0]['insns']:,}"] + [f"{d['rows'][n][k]['cycles']:,}" for k in range(3)] + [f"{gain[i]:.2f} 倍"] for i, n in enumerate(names)]
    return chart_figure(pg, [chart.group_col(names, list(zip(d["configs"], ipc)), title="每个周期完成几条指令（IPC）", pw=790, h=290, digits=2)], cap,
                        ["程序", "指令数"] + [f"周期：{c}" for c in d["configs"]] + ["双发射是一次一条的"], rows, ident="dual_ipc", src="make ipc")


GROUPS = [("装了指令", ("ok",)), ("数据没准备好", ("late", "raw")), ("取指跟不上", ("refill", "fetch")), ("部件只有一个", ("mem", "muldiv", "ctrl", "alone")), ("整条流水线停着", ("hold",))]


@gen("dual_why")
def dual_why(pg, pos, kw, cap):
    d = measured("make -s why MEASUREFLAGS=--json", BENCH)
    names, W = d["names"], [k for k, _ in d["whys"]]
    pct = {n: {k: 100 * d["rows"][n][k] / d["rows"][n]["slots"] for k in ["ok"] + W} for n in names}
    got = {f"{n}.{k}": f"{pct[n][k]:.1f}" for n in names for k in pct[n]} | {f"{n}.{i}": f"{sum(pct[n][k] for k in ks):.1f}" for n in names for i, (_, ks) in enumerate(GROUPS)}
    got |= {f"{n}.wrong": f"{100 * d['rows'][n]['wrong'] / d['rows'][n]['branches']:.1f}" for n in names}
    claim(kw, got)
    bars = [(n, [sum(pct[n][k] for k in ks) for _, ks in GROUPS]) for n in names]
    cols = [(("ok",), "装了<br>指令"), (("late",), "等取数、<br>乘法"), (("raw",), "要用前一<br>条的结果"), (("refill",), "改了<br>方向"), (("fetch",), "队列里<br>不够"), (("mem",), "两条都<br>访存"),
            (("ctrl", "muldiv", "alone"), "其余<br>规矩"), (("hold",), "整条<br>停着")]
    assert sorted(k for ks, _ in cols for k in ks) == sorted(["ok"] + W)                      # 一项也没有漏
    rows = [[f"<code>{n}</code>"] + [f"{sum(pct[n][k] for k in ks):.1f}" for ks, _ in cols] + [f"{100 * d['rows'][n]['wrong'] / d['rows'][n]['branches']:.1f}"] for n in names]
    return chart_figure(pg, [chart.stack_hbar(bars, [g for g, _ in GROUPS], title="每个程序的发射机会用在了哪里（占全部槽的百分比）", unit=" %", w=850, digits=0, vmax=100)], cap,
                        ["单位 %"] + [zh for _, zh in cols] + ["分支<br>猜错率"], rows, ident="dual_why", src="make why")


# ─────────────────────────── 上限 ───────────────────────────
@gen("dual_limit")
def dual_limit(pg, pos, kw, cap):
    d = measured("make -s limit MEASUREFLAGS=--json", BENCH)
    names, L = d["names"], d["limits"]
    ipc = {z: [d["rows"][n][k]["insns"] / d["rows"][n][k]["cycles"] for n in names] for k, z in enumerate(L)}
    base = ipc["双发射，和 RTL 一样"]
    gain = {z: 100 * (geomean([a / b for a, b in zip(v, base)]) - 1) for z, v in ipc.items()}
    alone = [z for z in L if z.startswith("双发射，") and z != "双发射，和 RTL 一样" and "全部" not in z and "全猜对" not in z]      # “取指永远够”里已经包括全猜对
    got = {"sum": f"{sum(gain[z] for z in alone):.0f}"} | {f"{i}.{n}": f"{ipc[z][j]:.2f}" for i, z in enumerate(L) for j, n in enumerate(names)} | {f"{i}.gain": f"{gain[z]:.1f}" for i, z in enumerate(L)} | {f"{i}.mean": f"{geomean(ipc[z]):.2f}" for i, z in enumerate(L)}
    claim(kw, got)
    width = [z for z in L if z in ("一次一条", "双发射，和 RTL 一样", "三发射", "四发射")]
    if pos and pos[0] == "width":
        rows = [[f"<code>{n}</code>"] + [f"{ipc[z][j]:.2f}" for z in width + [L[-1]]] for j, n in enumerate(names)]
        return chart_figure(pg, [chart.group_col(names, [(z.replace("，和 RTL 一样", ""), ipc[z]) for z in width], title="同样的规则，更宽的处理器（IPC，周期模型）", pw=790, h=290, digits=2)], cap,
                            ["程序"] + [z.replace("，和 RTL 一样", "") for z in width] + [L[-1]], rows, ident="dual_width", src="make limit")
    what = [z for z in L if z.startswith("双发射，") and z != "双发射，和 RTL 一样" and "全部" not in z]
    heads = {"分支全猜对": "分支<br>全猜对", "取指永远够": "取指<br>永远够", "两个访存口": "两个<br>访存口", "存数的数据可以晚给": "存数的数据<br>可以晚给",
             "能用同周期前一条的结果": "能用同周期<br>前一条的", "取数和 ALU 一样快": "取数和<br>ALU 一样快"}
    cols = [(L[1], "现在的<br>双发射")] + [(z, heads[z.replace("双发射，", "")]) for z in what] + [(z, z[:3] + "<br>全部去掉") for z in L if "全部" in z]
    rows = [[f"<code>{n}</code>"] + [f"{ipc[z][j]:.2f}" for z, _ in cols] for j, n in enumerate(names)]
    rows.append(["平均快了", "—"] + [f"{gain[z]:.1f} %" for z, _ in cols[1:]])
    return chart_figure(pg, [chart.hbar_chart([(z.replace("双发射，", ""), gain[z]) for z in what], title="去掉一个限制，平均能快多少（几何平均，周期模型）", unit=" %", w=720)], cap,
                        ["IPC"] + [h for _, h in cols], rows, ident="dual_limit", src="make limit")


# ─────────────────────────── 挪动 4 个字节 ───────────────────────────
@gen("dual_shift")
def dual_shift(pg, pos, kw, cap):
    d = measured("make -s shift MEASUREFLAGS=--json", BENCH)
    names, got, rows = d["names"], {}, []
    for n in names:
        r = d["rows"][n]
        cells = [f"<code>{n}</code>"]
        for c in ("single", "dual"):
            diff = 100 * (r[c][1] / r[c][0] - 1)
            got[f"{n}.{c}"] = f"{diff:+.1f}"
            cells += [f"{r[c][0]:,}", f"{r[c][1]:,}", f"<b>{diff:+.1f} %</b>" if abs(diff) >= 1 else f"{diff:+.1f} %"]
        rows.append(cells)
    claim(kw, got)
    return table(["周期数", "一次一条", "挪动以后", "差", "双发射", "挪动以后", "差"], rows, align="." + "r" * 6) + (f'<p class="runcap">{markup.inline(cap, pg)}</p>' if cap else "")


# ─────────────────────────── 编译器排指令 ───────────────────────────
@gen("dual_tune")
def dual_tune(pg, pos, kw, cap):
    d = measured("make -s tune MEASUREFLAGS=--json", BENCH)
    names, T = d["names"], d["tunes"]
    got, rows = {}, []
    ratio = {k: [[d["rows"][n][k][j]["cycles"] / d["rows"][n][k][0]["cycles"] for n in names] for j in range(3)] for k in ("single", "dual")}
    for k in ratio:
        for j in range(3):
            got[f"{k}.{j}"] = f"{100 * (1 - geomean(ratio[k][j])):.1f}"
            got |= {f"{n}.{k}.{j}": f"{d['rows'][n][k][j]['cycles']}" for n in names}
            got |= {f"{n}.{k}.{x}.{j}": f"{d['rows'][n][k][j][x]}" for n in names for x in ("insns", "late", "wrong")}
    claim(kw, got)
    for n in names:
        r = d["rows"][n]
        cells = [f"<code>{n}</code>"]
        for k in ("single", "dual"):
            best = min(x["cycles"] for x in r[k])
            cells += [f"<b>{x['cycles']:,}</b>" if x["cycles"] == best else f"{x['cycles']:,}" for x in r[k]]
        rows.append(cells)
    rows.append(["和不排相比，平均省下"] + [("—" if j == 0 else f"{100 * (1 - geomean(ratio[k][j])):.1f} %") for k in ("single", "dual") for j in range(3)])
    head = ["周期数"] + [f"{c}<br>{t}" for c in ("一次一条", "双发射") for t in T]
    return table(head, rows, align="." + "r" * 6) + (f'<p class="runcap">{markup.inline(cap, pg)}</p>' if cap else "")


# ─────────────────────────── 存储器变慢 ───────────────────────────
@gen("dual_memwall")
def dual_memwall(pg, pos, kw, cap):
    d = measured("make -s memwall MEASUREFLAGS=--json", BENCH)
    names = kw["show"].split(",")
    gain = {n: [100 * (a / b - 1) for a, b in zip(d["rows"][n]["single"], d["rows"][n]["dual"])] for n in d["names"]}
    got = {f"{n}.{t}": f"{v:.0f}" for n in d["names"] for t, v in zip(d["latency"], gain[n])}
    got |= {f"{n}.{k}.wait": str(d["rows"][n][k][-1] - d["rows"][n][k][0]) for n in d["names"] for k in ("single", "dual")}      # 延迟最大时，比一直命中多用了几个周期
    claim(kw, got)
    xs = ["0"] + [str(t) for t in d["latency"][1:]]
    rows = [[f"<code>{n}</code>"] + [f"{v:.0f} %" for v in gain[n]] for n in d["names"]]
    return chart_figure(pg, [chart.line_chart([(n, gain[n]) for n in names], xs, title="双发射比一次一条快百分之几", xlabel="取数 miss 时等几个周期", unit=" %", pw=520, h=300)], cap,
                        ["程序"] + [f"等 {t}" for t in d["latency"]], rows, ident="dual_memwall", src="make memwall")


# ─────────────────────────── 代价 ───────────────────────────
@gen("dual_growth")
def dual_growth(pg, pos, kw, cap):
    d = measured("make -s growth COSTFLAGS=--json", RTL + [f"{LAB}/cost.py"])["rows"]
    xs = [str(r["width"]) for r in d]
    got = {f"{k}.{r['width']}": str(r[k]["t"]) for r in d for k in ("fwd", "rf")} | {f"{k}.x{r['width']}": f"{r[k]['t'] / d[0][k]['t']:.1f}" for r in d for k in ("fwd", "rf")}
    claim(kw, got)
    charts = [chart.line_chart([("实测", [r[k]["t"] / 1000 for r in d]), ("和宽度成正比", [d[0][k]["t"] * r["width"] / 1000 for r in d])], xs, title=t, xlabel="每个周期几条指令", unit=" 千", pw=210, h=270)
              for k, t in (("fwd", "forwarding 网络（千个晶体管）"), ("rf", "寄存器堆（千个晶体管）"))]
    rows = [[f"{r['width']}", f"{2 * r['width']} × {2 * r['width']} = {r['compare']}", f"{r['fwd']['t']:,}", str(r["fwd"]["levels"]), f"{2 * r['width']} 读 {r['width']} 写", f"{r['rf']['t']:,}", str(r["rf"]["levels"])] for r in d]
    return chart_figure(pg, charts, cap, ["宽度", "比较器", "forwarding：晶体管", "级数", "寄存器堆", "晶体管", "级数"], rows, ident="dual_growth", src="make growth")


@gen("dual_cost")
def dual_cost(pg, pos, kw, cap):
    d = measured("make -s cost COSTFLAGS=--json", RTL + [f"{LAB}/cost.py"])
    a, b = d["single"], d["dual"]
    got = {"area": f"{100 * (b['total'] / a['total'] - 1):.0f}", "one": str(a["total"]), "two": str(b["total"]), "mhz1": f"{a['fpga']['mhz']:.1f}", "mhz2": f"{b['fpga']['mhz']:.1f}",
           "lut1": str(a["fpga"]["lut"]), "lut2": str(b["fpga"]["lut"]), "slow": f"{100 * (1 - b['fpga']['mhz'] / a['fpga']['mhz']):.0f}"}
    ipc = measured("make -s ipc MEASUREFLAGS=--json", BENCH)
    gain = geomean([ipc["rows"][n][0]["cycles"] / ipc["rows"][n][2]["cycles"] for n in ipc["names"]])
    got |= {"ff1": str(a["fpga"]["ff"]), "ff2": str(b["fpga"]["ff"])}
    got |= {"clock": f"{b['fpga']['mhz'] / a['fpga']['mhz']:.2f}", "net": f"{gain * b['fpga']['mhz'] / a['fpga']['mhz']:.2f}"}
    got |= {f"+{zh}": str(b["parts"][zh] - a["parts"][zh]) for zh in a["parts"]} | {f"share.{zh}": f"{100 * a['parts'][zh] / sum(a['parts'].values()):.0f}" for zh in a["parts"]}
    claim(kw, got)
    rows = [[zh, f"{a['parts'][zh]:,}", f"{b['parts'][zh]:,}", f"{b['parts'][zh] - a['parts'][zh]:+,}" if abs(b["parts"][zh] - a["parts"][zh]) > 0.01 * a["parts"][zh] else "—"] for zh in sorted(a["parts"], key=lambda z: a["parts"][z] - b["parts"][z])]
    rows.append(["<b>整颗核，打平以后一起综合</b>", f"<b>{a['total']:,}</b>", f"<b>{b['total']:,}</b>", f"<b>{b['total'] - a['total']:+,}</b>（{100 * (b['total'] / a['total'] - 1):+.0f} %）"])
    rows.append(["ECP5-25：查找表", f"{a['fpga']['lut']:,}", f"{b['fpga']['lut']:,}", f"{100 * (b['fpga']['lut'] / a['fpga']['lut'] - 1):+.0f} %"])
    rows.append(["ECP5-25：最高频率（5 个种子的中位数）", f"{a['fpga']['mhz']:.1f} MHz", f"{b['fpga']['mhz']:.1f} MHz", f"{100 * (b['fpga']['mhz'] / a['fpga']['mhz'] - 1):+.0f} %"])
    return table(["晶体管", "一次一条", "双发射", "多出来"], rows, align=".rrr") + (f'<p class="runcap">{markup.inline(cap, pg)}</p>' if cap else "")


# ─────────────────────────── 错误与防线 ───────────────────────────
def matrix_table(pg, kw: dict, cap: str, d: dict, name: str) -> str:
    """must="A=cosim,dense;G=fv" 正文说这一行正好被这几道抓到；total="fv=12" 每一道一共抓到几个。"""
    names, rows = d["checks"], d["rows"]
    caught = {r["no"]: [c for c in names if r["cells"][c]["caught"]] for r in rows}
    bad = [f"{r['no']}·{c}" for r in rows for c in names if "tail" in r["cells"][c]]
    if bad:
        raise GenError(f"{name}：这几格失败得不明不白，先弄清楚：{bad}")
    for item in filter(None, kw.get("must", "").split(";")):
        no, _, want = item.partition("=")
        if sorted(caught[no]) != sorted(filter(None, want.split(","))):
            raise GenError(f"{name}：正文说 {no} 被 {want or '谁也没有'} 抓到，实测是 {caught[no]}")
    for item in filter(None, kw.get("total", "").split(";")):
        c, _, n = item.partition("=")
        got = sum(c in v for v in caught.values())
        if got != int(n):
            raise GenError(f"{name}：正文说 {c} 抓到 {n} 个，实测 {got} 个")
    if (nobody := {no for no, v in caught.items() if not v}) != set(filter(None, kw.get("open", "").split(","))):       # open="G"：正文会专门讲它为什么漏掉
        raise GenError(f"{name}：谁也没抓到的错误是 {sorted(nobody)}")
    out = []
    for r in rows:
        cells = [f'<b>{r["no"]}</b>　{markup.inline(r["what"], pg)}']
        for c in names:
            x = r["cells"][c]
            cells.append(f'<span class="yes">✓</span><br><small>{markup.inline(x["how"], pg)}</small>' if x["caught"] else '<span style="color:var(--ink3)">·</span>')
        out.append(cells)
    out.append(["<b>一共抓到</b>"] + [f"<b>{sum(c in v for v in caught.values())}</b> / {len(caught)}" for c in names])
    head = ["错在哪里"] + [f'<span style="white-space:normal;display:inline-block;min-width:4.4em">{markup.inline(t, pg)}</span>' for t in names.values()]
    css = "<style>.dmat td{padding:6px 7px;font-size:13.4px;line-height:1.5}.dmat th{padding:6px 7px;font-size:12.4px;line-height:1.45}.dmat small{font-size:11.4px;color:var(--ink3)}.dmat td:first-child{min-width:14.5em}</style>"
    return css + table(head, out, align="." + "c" * len(names), cls="dmat") + (f'<p class="runcap">{markup.inline(cap, pg)}</p>' if cap else "")


@gen("dual_matrix")
def dual_matrix(pg, pos, kw, cap):
    scope = RTL + [f"{LAB}/{x}" for x in ("matrix.py", "model.py", "bugs/*.sv", "tb/*.py")] + ["tools/rvgen.py", "tools/rvasm.py"]
    return matrix_table(pg, kw, cap, measured("make -s matrix MATRIXFLAGS=--json", scope), "dual_matrix")

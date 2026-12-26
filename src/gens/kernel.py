"""“写一个小内核”那一章（kernel）的数据图和部件数据：任务的时间线、换人的分步记录、错误与测试、各个动作的周期数、一次抢占的时间账、中断等了多久。
所有的数都来自 soc/kernel 里的真实运行；正文引用的数写在 @gen 的参数里，对不上就报错。"""
import json
import re

import chart
import markup
import runner
from figlib import Fig
from genlib import GenError, chart_figure, data_block, gen, table

SOC = "soc"
SCOPE = ["soc/kernel", "soc/mk/kernel.mk", "soc/Makefile", "soc/rtl", "soc/sw/lib", "soc/sim", "cpu/sys/rtl", "iss/*.cpp", "iss/*.h"]
ROLE = {"A": "comb", "B": "ctl", "H": "gold", "L": "comb", "M": "ctl", "main": "seq", "idle": "io"}


def measured(cmd: str, timeout: int = 3600) -> str:
    res = runner.run(cmd, SOC, scope=SCOPE, timeout=timeout)
    if res.rc:
        res.forget()
        raise GenError(f"`{cmd}` 返回 {res.rc}\n{res.out[-1500:]}")
    return res.out


def last_json(cmd: str, timeout: int = 3600):
    return json.loads(measured(cmd, timeout).strip().splitlines()[-1])


def drawn(pg, f: Fig, cap: str, ident: str, src: str) -> str:
    for w in f.lint():
        pg.warns.append(f"图 {ident}：{w}")
    pg.stats["fig"] += 1
    return markup.figure(pg, f.svg(), cap, cls="draw", ident=ident, src=src)


def expect(name: str, kw: dict, key: str, got) -> None:
    """正文里写了的数，要和实测的一样"""
    if key in kw and str(kw[key]) != str(got):
        raise GenError(f"{name}：正文说 {key} = {kw[key]}，实测是 {got}")


# ─────────────────────────── 谁在什么时候运行 ───────────────────────────
@gen("kernel_line")
def kernel_line(pg, pos, kw, cap):
    """prog= 程序  defs= 编译选项  t0= t1= 周期范围  wait= 正文说的等锁周期数（kinvert）  id="""
    prog, defs = kw["prog"], f" DEFS={kw['defs']}" if "defs" in kw else ""
    d = last_json(f"make -s line-{prog}{defs} LINEOPT=--json")
    t0, t1 = int(kw.get("t0", d["runs"][0][1])), int(kw.get("t1", d["end"]))
    order = sorted(range(len(d["tasks"])), key=lambda i: (-d["tasks"][i][1], i))
    lab, rh, top = 118, 40, 30
    h = top + rh * len(order) + 46
    f = Fig(860, h)
    k = (850 - lab) / (t1 - t0)
    X = lambda t: lab + (min(max(t, t0), t1) - t0) * k                      # noqa: E731
    step = next(s for s in (1000, 2000, 5000, 10000, 20000, 50000) if (t1 - t0) / s <= 12)
    bottom = top + rh * len(order)
    for t in range((t0 + step - 1) // step * step, t1, step):
        f.line(X(t), top - 4, X(t), bottom + 4, width=0.6, cls="f-dash")
        f.text(X(t), 14, f"{t:,}", 11, "f-dim", mono=True)
    marks = {v: t for t, v in d["marks"]} if prog == "kinvert" else {}
    for row, i in enumerate(order):
        name, prio = d["tasks"][i]
        y = top + row * rh
        f.text(lab - 12, y + 13, name, 13.5, "f-ink", anchor="end", weight=700)
        if prio or name == "idle":
            f.text(lab - 12, y + 29, f"优先级 {prio}", 11, "f-ink2", anchor="end")
        f.line(lab, y + 30, 850, y + 30, width=0.6, cls="f-dash")
        for who, a, b in d["runs"]:
            if who == i and b > t0 and a < t1:
                f.rect(X(a), y + 4, max(1.0, X(b) - X(a)), 24, f"f-{ROLE.get(name, 'io')}", 2, 'stroke-width="1"')
        if marks and name == "H":                                           # 从要锁到拿到锁
            wait = int(kw.get("wait", marks[4] - marks[3]))                 # 程序自己量、自己打印的数
            if abs(wait - (marks[4] - marks[3])) > 9:                       # 从外面看只差几个周期：两边开始计时的指令不同
                raise GenError(f"kernel_line：正文说等了 {wait} 个周期，从外面看是 {marks[4] - marks[3]}")
            f.rect(X(marks[3]), y + 7, X(marks[4]) - X(marks[3]), 18, "f-hot", 3, 'stroke-width="1.2" stroke-dasharray="5 3"')
            f.text((X(marks[3]) + X(marks[4])) / 2, y + 16, f"等锁，{wait:,} 个周期" if X(marks[4]) - X(marks[3]) > 130 else f"{wait:,}", 11.8, "t-hot", weight=700)

        if marks and name == "L":
            f.rect(X(marks[1]), y + 31, X(marks[2]) - X(marks[1]), 5, "b-hot", 2)
            f.text(X(marks[1]) + 4, y + 43, "红线：L 拿着锁", 11.5, "t-hot", anchor="start", weight=650)
    y = bottom + 14
    f.text(lab - 12, y, "定时器中断", 12, "f-ink2", anchor="end", weight=650)
    for t, v in d["irqs"]:
        if t0 <= t < t1 and v == 7:
            f.raw(f'<path d="M{X(t):g},{y - 7:g} l4,12 h-8 Z" class="b-hot"/>')
    f.text(850, bottom + 34, "横轴是时钟周期", 11.5, "f-dim", anchor="end")
    share = {d["tasks"][i][0]: sum(b - a for w, a, b in d["runs"] if w == i) for i in order}
    for item in filter(None, kw.get("share", "").split(";")):               # "A:44" 正文说 A 占 44%
        n, _, v = item.partition(":")
        got = 100 * share[n] / (d["end"] - d["runs"][0][1])
        if round(got) != int(v):
            raise GenError(f"kernel_line：正文说 {n} 占 {v}%，实测 {got:.1f}%")
    return drawn(pg, f, cap, kw.get("id", f"kernel_line_{prog}"), f"实测 · make line-{prog}" + (f" DEFS={kw['defs']}" if defs else ""))


# ─────────────────────────── 分步演示的数据 ───────────────────────────
@gen("kernel_steps")
def kernel_steps(pg, pos, kw, cap):
    return data_block("kernel-steps", last_json("make -s steps STEPFLAGS=--json"))


# ─────────────────────────── 错误与测试 ───────────────────────────
@gen("kernel_matrix")
def kernel_matrix(pg, pos, kw, cap):
    rows = last_json("make -s torture TORTURE=--json", timeout=7200)
    names = {"ksched": "`ksched`，看着对就行", "stress10": "`kstress`，不带检查", "check10": "`kstress`，每次换人都检查", "ksweep": "`ksweep`，扫一遍"}
    good = rows[0]
    if any(good["cells"].values()):
        raise GenError(f"kernel_matrix：没有改错的内核也有测试不通过：{good['cells']}")
    caught = {t: [r["id"] for r in rows[1:] if r["cells"][t] not in ("", "—")] for t in names}
    for item in filter(None, kw.get("total", "").split(";")):               # "ksched=1;check10=9"
        t, _, n = item.partition("=")
        if len(caught[t]) != int(n):
            raise GenError(f"kernel_matrix：正文说 {t} 抓到 {n} 个，实测 {caught[t]}")
    for item in filter(None, kw.get("must", "").split(";")):                # "B7=check10,ksweep"：正好被这几个抓到
        no, _, want = item.partition("=")
        got = [t for t in names if no in caught[t]]
        if sorted(got) != sorted(want.split(",")):
            raise GenError(f"kernel_matrix：正文说 {no} 被 {want} 抓到，实测 {got}")
    out = []
    for r in rows[1:]:
        cells = [f'<b>{r["id"]}</b>　{markup.inline(r["what"], pg)}']
        for t in names:
            s = r["cells"][t]
            cells.append("不适用" if s == "—" else f'<span class="yes">✓</span><br><small>{markup.inline(s, pg)}</small>' if s else '<span style="color:var(--ink3)">·</span>')
        out.append(cells)
    out.append(["<b>一共抓到</b>"] + [f"<b>{len(caught[t])}</b> / {sum(r['cells'][t] != '—' for r in rows[1:])}" for t in names])
    css = "<style>.kmat td{padding:6px 8px;font-size:13.6px;line-height:1.5}.kmat th{padding:6px 8px;font-size:12.8px;line-height:1.45}.kmat small{font-size:11.8px;color:var(--ink3)}.kmat td:first-child{min-width:15em}</style>"
    return css + table(["改错了什么"] + [markup.inline(v, pg) for v in names.values()], out, align="." + "c" * len(names), cls="kmat") + (f'<p class="runcap">{markup.inline(cap, pg)}</p>' if cap else "")


# ─────────────────────────── 每个动作多少个周期 ───────────────────────────
ACTS = [("yield, there and back", "让一次，再轮回来（换两次人）"), ("semaphore ping-pong", "用信号量叫醒对方，再等对方叫醒自己"), ("give + take, no switch", "给一个、取一个，不换人"),
        ("lock + unlock", "拿锁、放锁，没有人争"), ("system call", "一次系统调用")]


def costs(cmd: str) -> dict[str, tuple[int, int]]:
    return {m[1].strip(): (int(m[2]), int(m[3])) for m in re.finditer(r"^(\S.*?)\s+first +(\d+)\s+then +(\d+)", measured(cmd), re.M)}


@gen("kernel_cost")
def kernel_cost(pg, pos, kw, cap):
    base = costs("make -s run-kcost")
    slow = costs('make -s run-kcost HW="-GDC_BYTES=0 -GIC_BYTES=0 -GRAM_LATENCY=10"')
    for key, got in (("switch", base["yield, there and back"][1] // 2), ("slow", slow["yield, there and back"][1] // 2), ("syscall", base["system call"][1]), ("lock", base["lock + unlock"][1])):
        expect("kernel_cost", kw, key, got)
    rows = [[zh, f"{base[k][0]:,}", f"<b>{base[k][1]:,}</b>", f"{slow[k][1]:,}"] for k, zh in ACTS]
    return table(["动作", "第一次", "以后每次", "没有 cache，内存慢"], rows, ".rrr") + (f'<p class="runcap">{markup.inline(cap, pg)}</p>' if cap else "")


@gen("kernel_freertos")
def kernel_freertos(pg, pos, kw, cap):
    ours, them = costs("make -s run-kcost"), costs("make -s run-kfreertos")
    expect("kernel_freertos", kw, "switch", them["yield, there and back"][1] // 2)
    rows = [[zh, f"{ours[k][1]:,}", f"{them[k][1]:,}"] for k, zh in ACTS if k in them]
    return table(["以后每次的周期数", "这一章的小内核", "FreeRTOS"], rows, ".rr") + (f'<p class="runcap">{markup.inline(cap, pg)}</p>' if cap else "")


# ─────────────────────────── 一次抢占的时间账 ───────────────────────────
@gen("kernel_parts")
def kernel_parts(pg, pos, kw, cap):
    d = last_json("make -s parts-ksched LATOPT=--json")
    expect("kernel_parts", kw, "total", d["total"])
    expect("kernel_parts", kw, "insns", d["insns"])
    role = {"等": "hot", "存现场": "seq", "认出是谁": "io", "记节拍、排队": "comb", "决定换谁": "ctl", "switch_to": "mem", "取现场": "seq"}
    rows = [["等", d["wait"], 0]] + d["rows"]
    f = Fig(860, 158)
    x0, k = 6, 846 / d["total"]
    x = x0
    low = 0
    for name, n, insns in rows:
        w = n * k
        f.rect(x, 40, w - 1, 44, f"f-{role[name]}", 3, 'stroke-width="1.2"')
        words = name if w > 60 else ""
        if words:
            f.text(x + w / 2, 55, words, 12.3, "f-ink", weight=650, mono=name == "switch_to")
            f.text(x + w / 2, 72, f"{n} 个周期", 11.2, "f-ink2")
        else:                                                               # 太窄，写到下面
            f.line(x + w / 2, 85, x + w / 2, 100 + low * 20, width=0.9, role="io")
            f.text(max(x + w / 2, 46), 110 + low * 20, f"{name} {n}", 11.6, "f-ink2")
            low = 1 - low
        x += w
    f.text(x0, 24, "定时器举手", 12, "t-hot", anchor="start", weight=650)
    f.text(x0 + 846, 24, "另一个任务接着运行", 12, "f-ink", anchor="end", weight=650)
    f.text(430, 24, f"一共 {d['total']} 个周期，{d['insns']} 条指令", 13, "f-ink", weight=700)
    return drawn(pg, f, cap, "kernel_parts", "实测 · make parts-ksched")


@gen("kernel_lat")
def kernel_lat(pg, pos, kw, cap):
    d = last_json("make -s lat-kstress NOCHECK=1 LATOPT=--json")
    w = d["waits"]
    bins = [(0, 10), (11, 50), (51, 100), (101, 150), (151, 200), (201, 250), (251, 10 ** 9)]
    got = [sum(a <= v <= b for v in w) for a, b in bins]
    names = [f"≤ {bins[0][1]}"] + [f"{a} – {b}" for a, b in bins[1:-1]] + [f"≥ {bins[-1][0]}"]
    expect("kernel_lat", kw, "n", len(w))
    expect("kernel_lat", kw, "max", max(w))
    c = chart.col_chart(got, names, xlabel="从定时器举手，到 handler 的第一条指令做完，等了几个周期", title=f"kstress 里的 {len(w):,} 次定时器中断", unit=" 次", pw=560)
    return chart_figure(pg, [c], cap, ["等了几个周期", "次数"], [[a, str(b)] for a, b in zip(names, got)] + [["最少", str(min(w))], ["中位数", str(sorted(w)[len(w) // 2])], ["最多", str(max(w))]],
                        ident="kernel_lat")

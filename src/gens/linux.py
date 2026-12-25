"""“启动 Linux”那一章（linux）的数据图：启动的时间线、每一段的周期账、cache 大小、系统调用。
芯片上的数来自 soc/linux/rec/ 里的录音（record.py 管着它们是不是过期），模拟器上的数当场跑。正文引用的数写在 @gen 的参数里，对不上就报错。"""
import re

import chart
import markup
import runner
from figlib import Fig
from genlib import GenError, chart_figure, gen, table

ROOT = runner.ROOT
LINUX = "soc/linux"
ISS = ["soc/linux/lab.cpp", "soc/linux/caches.h", "soc/linux/boot.S", "soc/linux/soc.dts", "soc/linux/session.txt", "iss/*.cpp", "iss/*.h"]
REC = ROOT / LINUX / "rec"
WHY = ["前端", "取指", "猜错", "序列化", "操作数", "乘除", "数据", "设备"]
# 每一段：名字、从哪一行输出开始、颜色
PHASES = [("固件，内核最早的几步", "", "io"), ("内存、中断、定时器", "Linux version", "seq"), ("驱动模型和各个子系统", "sched_clock:", "comb"), ("展开根文件系统", "workingset:", "mem"),
          ("串口驱动，准备 init", "Serial: 8250", "comb"), ("init 和启动脚本", "Run /init", "ctl"), ("登录", "Welcome to Buildroot", "gold"), ("执行四条命令", "root login on", "data"),
          ("关机", "~ # poweroff", "hot")]


def expect(name: str, kw: dict, **got) -> None:
    for k, v in got.items():
        if k in kw and str(kw[k]) != str(v):
            raise GenError(f"{name}：正文说 {k} = {kw[k]}，录音里是 {v}")


def timeline(rec: str) -> list[tuple[list[int], str]]:
    path = REC / f"{rec}.tsv"
    if not path.exists():
        raise GenError(f"还没有录音 {path.relative_to(ROOT)}：在 {LINUX} 里 python3 -B record.py {rec}")
    out = []
    for line in path.read_text(encoding="utf-8", errors="replace").split("\n"):
        nums, tab, text = line.partition("\t")
        if tab:
            out.append(([int(n) for n in nums.split()], text))
    return out


def spans(rec: str = "boot") -> list[tuple[str, str, list[int]]]:
    """每一段的名字、颜色、增量：周期、指令、异常、中断、8 种原因、cache 的 5 种事件"""
    rows = timeline(rec)
    marks = [[0] * 17]
    for _, start, _ in PHASES[1:]:
        hit = next((n for n, t in rows if start in t), None)
        if hit is None:
            raise GenError(f"录音 {rec} 里没有“{start}”")
        marks.append(hit)
    marks.append(rows[-1][0])
    return [(name, role, [b - a for a, b in zip(marks[k], marks[k + 1])]) for k, (name, _, role) in enumerate(PHASES)]


def mega(n: float) -> str:
    return f"{n / 1e6:.1f}"


@gen("linux_timeline")
def linux_timeline(pg, pos, kw, cap):
    parts = spans()
    total = [sum(p[2][k] for p in parts) for k in range(17)]
    f = Fig(860, 112)
    k, x = 848 / total[0], 6
    for n, (name, role, d) in enumerate(parts):
        w = d[0] * k
        f.rect(x, 34, max(w - 1, 1), 40, f"f-{role}", 2, 'stroke-width="1.1"')
        if w > 14:
            f.badge(x + w / 2, 54, str(n + 1), role, r=9.5)
        else:
            f.line(x + w / 2, 76, x + w / 2, 88, width=0.9, role="io")
            f.text(max(x + w / 2, 12), 98, str(n + 1), 12, "f-ink2", weight=700, mono=True)
        x += w
    step = 50_000_000
    for t in range(0, total[0], step):
        f.line(6 + t * k, 26, 6 + t * k, 32, width=0.9)
        f.text(6 + t * k, 16, f"{t // 1_000_000}", 11, "f-dim", mono=True, anchor="start" if t == 0 else "middle")
    f.text(854, 98, "上面的刻度：百万个周期", 11, "f-dim", anchor="end")
    for w in f.lint():
        pg.warns.append(f"图 linux_timeline：{w}")
    pg.stats["fig"] += 1
    rows = [[f"{n + 1}　{name}", mega(d[0]), mega(d[1]), f"{d[0] / d[1]:.1f}", f"{d[2]:,}", f"{d[3]:,}"] for n, (name, _, d) in enumerate(parts)]
    rows.append(["<b>一共</b>"] + [f"<b>{v}</b>" for v in (mega(total[0]), mega(total[1]), f"{total[0] / total[1]:.1f}", f"{total[2]:,}", f"{total[3]:,}")])
    expect("linux_timeline", kw, cycles=mega(total[0]), insns=mega(total[1]), init=mega(sum(p[2][0] for p in parts[:5])), root=mega(parts[3][2][0]), script=mega(parts[5][2][0]),
           irqs=total[3])
    return markup.figure(pg, f.svg(), cap, cls="draw", ident="linux_timeline", src="录音 · make boot") + table(["段", "百万个周期", "百万条指令", "CPI", "异常", "中断"], rows, ".rrrrr")


@gen("linux_cpi")
def linux_cpi(pg, pos, kw, cap):
    parts = spans()
    total = [sum(p[2][k] for p in parts) for k in range(17)]
    names = ["执行", "等取指", "等 D-cache", "其余"]

    def split(d):
        n, why = d[1], d[4:12]
        return [1.0, why[1] / n, why[6] / n, (d[0] - n - why[1] - why[6]) / n]
    rows = [(name, split(d)) for name, _, d in parts] + [("从头到尾", split(total))]
    full = [("从头到尾", split(total))][0][1]
    expect("linux_cpi", kw, cpi=f"{sum(full):.2f}", fetch=f"{full[1]:.2f}", data=f"{full[2]:.2f}", rest=f"{full[3]:.2f}", imiss=f"{100 * total[13] / total[12]:.1f}", dmiss=f"{100 * total[15] / total[14]:.1f}")
    c = chart.stack_hbar(rows, names, title="平均每条指令花几个周期", w=760, digits=1)
    head = ["段", *names, "CPI", "I-cache miss", "D-cache miss"]
    data = [[name, *(f"{v:.2f}" for v in split(d)), f"{d[0] / d[1]:.2f}", f"{100 * d[13] / d[12]:.1f}%", f"{100 * d[15] / d[14]:.1f}%"] for name, _, d in [*parts, ("从头到尾", "", total)]]
    return chart_figure(pg, [c], cap, head, data, ident="linux_cpi", src="录音 · make boot")


@gen("linux_sweep")
def linux_sweep(pg, pos, kw, cap):
    sizes = [2, 4, 8, 16, 32]
    cpi, cyc = [], []
    for s in sizes:
        n = next(v for v, t in timeline(f"c{s}") if "login:" in t)
        cpi.append(n[0] / n[1])
        cyc.append(n[0])
    res = runner.run("make -s build/lab build/linux.elf && build/lab --quiet --script session.txt --cache build/linux.elf", LINUX, scope=ISS)
    miss = {int(m[1]): (float(m[2]), float(m[3])) for m in re.finditer(r"^ *(\d+) KiB +[\d.]+% +([\d.]+) +[\d.]+% +([\d.]+)", res.out, re.M)}
    if not all(s in miss for s in sizes):
        raise GenError(f"lab --cache 没有给出 miss 率：\n{res.out[-600:]}")
    expect("linux_sweep", kw, **{f"c{s}": f"{v:.2f}" for s, v in zip(sizes, cpi)}, i4=miss[4][0], i32=miss[32][0], d4=miss[4][1], d32=miss[32][1], faster=f"{cyc[1] / cyc[4]:.2f}")
    xs = [f"{s} KiB" for s in sizes]
    a = chart.line_chart([("CPI", cpi)], xs, title="芯片：启动到登录提示的 CPI", xlabel="I-cache、D-cache 各多大", pw=270)
    b = chart.line_chart([("取指", [miss[s][0] for s in sizes]), ("数据", [miss[s][1] for s in sizes])], xs, title="模拟器：每一千条指令 miss 几次", xlabel="cache 多大", pw=270)
    data = [[x, f"{c / 1e6:.1f}", f"{p:.2f}", f"{miss[s][0]}", f"{miss[s][1]}"] for x, s, c, p in zip(xs, sizes, cyc, cpi)]
    return chart_figure(pg, [a, b], cap, ["各多大", "到登录提示的百万个周期", "CPI", "取指 miss ‰", "数据 miss ‰"], data, ident="linux_sweep", src="录音 c2 – c32 和 lab --cache")


@gen("linux_calls")
def linux_calls(pg, pos, kw, cap):
    res = runner.run("make -s build/lab build/linux.elf && build/lab --quiet --script session.txt --count build/linux.elf", LINUX, scope=ISS)
    calls = [(m[2], int(m[1])) for m in re.finditer(r"^ +(\d+)  (\w+)（\d+）$", res.out, re.M)]
    total = re.search(r"系统调用：(\d+) 种，(\d+) 次", res.out)
    if not total or not calls:
        raise GenError(f"lab --count 的输出认不出来：\n{res.out[-600:]}")
    expect("linux_calls", kw, kinds=total[1], total=total[2], **dict(calls))
    n = int(kw.get("n", 12))
    c = chart.hbar_chart([(a, b) for a, b in calls[:n]], title=f"{total[2]} 次系统调用里最多的 {n} 种", unit=" 次", w=620, bar=15, gap=8)
    rest = calls[24:]
    data = [[markup.inline(f"`{a}`", pg), str(b)] for a, b in calls[:24]] + [[f"其余 {len(rest)} 种", str(sum(b for _, b in rest))]]
    return chart_figure(pg, [c], cap, ["系统调用", "次数"], data, ident="linux_calls", src="实测 · lab --count")

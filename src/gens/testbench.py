"""testbench 一章的数据图和表：占用分布、覆盖率收敛、变异得分、几种办法合看。每个数都来自 labs/testbench 里的一次运行。"""
import re

import chart
import runner
from genlib import GenError, chart_figure, code, escape, gen, run, table

LAB = "labs/testbench"


@gen("testbench_hist")
def hist(pg, pos, kw, cap):
    modes = [("默认旋钮", "写 50 % · 读 75 %", ""), ("写得多、读得少", "写 80 % · 读 40 %", "+push=80 +pop=40 "), ("旋钮也随机", "+mix：每 50 个周期重抽", "+mix ")]
    data = []
    for _, _, plus in modes:
        res = run(f'make -s random PLUS="{plus}+hist"', LAB)
        levels = {int(a): int(b) for a, b in re.findall(r"^L (\d+) (\d+)$", res.out, re.M)}
        if sorted(levels) != list(range(17)):
            raise GenError(f"占用分布认不出来：\n{res.out[-600:]}")
        data.append([levels[i] for i in range(17)])
    if max(i for i, n in enumerate(data[0]) if n) != 6 or data[1][16] < 500 or min(data[2]) == 0:
        raise GenError(f"占用分布和正文说的不符：{data}")
    top = max(max(d) for d in data)
    xs = [str(i) for i in range(17)]
    charts = [chart.col_chart(d, xs, title=name, note=sub, xlabel="队列里有几个数据", unit=" 个周期", pw=178, h=236, vmax=top, stub=False) for (name, sub, _), d in zip(modes, data)]
    rows = [[f"{i} 个" + ("（空）" if i == 0 else "（满）" if i == 16 else ""), *[str(d[i]) for d in data]] for i in range(17)]
    return chart_figure(pg, charts, cap, ["队列里有", *[f"{name}（{sub}）" for name, sub, _ in modes]], rows, ident="testbench_hist")


@gen("testbench_converge")
def converge(pg, pos, kw, cap):
    out = run("make -s converge", LAB).out
    head = re.search(r"^周期数 +(.+)$", out, re.M)
    rows = re.findall(r"^(默认|\+mix \+reset|\+mix) +([\d. ]+)$", out, re.M)
    if not head or len(rows) != 3:
        raise GenError(f"make converge 的输出认不出来：\n{out[-600:]}")
    xs = head[1].split()
    series = [("默认旋钮" if n == "默认" else n, [float(v) for v in vals.split()]) for n, vals in rows]
    if series[0][1][-1] > 12.5 or series[1][1][-1] != 19 or series[2][1][-1] != 20:
        raise GenError(f"收敛的终点和正文说的不符：{series}")
    svg = chart.line_chart(series, xs, title="平均碰到了几个仓（一共 20 个，每条线是 20 个种子的平均）", xlabel="跑到第几个周期", unit=" 个", pw=470, h=290)
    return chart_figure(pg, [svg], cap, ["周期数", *[n for n, _ in series]], [[x, *[f"{v[i]:.1f}" for _, v in series]] for i, x in enumerate(xs)], ident="testbench_converge")


NAMES = {"directed": "12 个固定步骤", "directed+more": "再补 3 步（+more）", "random": "随机，默认旋钮", "mix": "随机 +mix", "mix+flags": "随机 +mix +flags", "mix+flags+reset": "随机 +mix +flags +reset"}
SLOW = [f"{LAB}/{f}" for f in ("Makefile", "mut*.py", "same.sv", "fifo*.sv", "tb_[dr]*.sv")]      # 和书稿里 scope= 写得一样，共用一次运行


@gen("testbench_score")
def score(pg, pos, kw, cap):
    res = runner.run("make mutate", LAB, scope=SLOW)
    if res.rc:
        raise GenError(f"make mutate 返回 {res.rc}\n{res.out[-800:]}")
    out = res.out
    total = re.search(r"剩下 (\d+) 个变异体", out)
    rows = re.findall(r"^ *(\d+) +([\d.]+) %  (\S+)$", out, re.M)
    if not total or [r[2] for r in rows] != list(NAMES):
        raise GenError(f"make mutate 的输出认不出来：\n{out[-800:]}")
    svg = chart.hbar_chart([(NAMES[k], float(p)) for _, p, k in rows], title=f"抓住了 {total[1]} 个变异体里的百分之几", unit=" %", w=640)
    return chart_figure(pg, [svg], cap, ["测试", "抓住", "放过", "得分"], [[NAMES[k], n, str(int(total[1]) - int(n)), p + " %"] for n, p, k in rows], ident="testbench_score")


@gen("testbench_methods")
def methods(pg, pos, kw, cap):
    out = run("make -s methods", LAB).out
    lines = [ln.split(" | ") for ln in out.splitlines() if re.match(r"[A-D]：", ln)]
    if len(lines) != 4 or any(len(ln) != 7 for ln in lines) or "PASS  methods" not in out:
        raise GenError(f"make methods 的输出认不出来：\n{out[-800:]}")

    def cell(s):
        if s == "漏掉":
            return '<span class="no">✗</span> 漏掉'
        m = re.fullmatch(r"(\d+) 步，(\w+)", s)
        if m:
            return f'<span class="yes">✓</span> {m[1]} 步，{code(m[2])}'
        m = re.fullmatch(r"第 (\d+) 个周期", s)
        return '<span class="yes">✓</span> ' + (m[1] if m else code(s))
    rows = [[f"<b>{ln[0][0]}</b>　{escape(ln[0][2:])}", *[cell(s.strip()) for s in ln[1:]]] for ln in lines]
    return table(["只改了一处的 FIFO", "静态检查", "固定步骤", "随机，默认", f"随机 {code('+mix')}", f"再加 {code('+flags')}", "形式验证"], rows)

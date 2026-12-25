"""第 closure 章的生成器：退火的过程、nextpnr 的线长曲线、余量的分布、关键路径、种子的分布、收敛记录。

大的系统布一次要一分钟左右，结果存在 fpga/pnr/results/。还没有跑够的，页面上写明“待测”，构建时给一条警告；跑完重新构建，记号自己消失。
"""
import json
import re
import statistics

from genlib import GenError, chart_figure, data_block, escape, gen, run, table
import chart
import markup
from runner import ROOT

LAB = "fpga/pnr"
RES = ROOT / LAB / "results"
SEEDS = 4                                                   # 大的系统每个版本要几颗种子：四对四，置换检验才可能低于 0.05


def check(ok, what):
    if not ok:
        raise GenError(f"正文里的这句话不再成立：{what}")


def stored(name):
    f = RES / f"{name}.json"
    return json.loads(f.read_text(encoding="utf-8")) if f.exists() else {"runs": {}, "used": {}}


def fmax(name):
    d = stored(name)["runs"]
    return [d[k]["fmax"] for k in sorted(d, key=int)]


def wait(pg, what):
    pg.warns.append(f"待测：{what}")
    return f'<span style="color:var(--hot);font-weight:650">〔待测：{escape(what)}〕</span>'


def anneal():
    return json.loads(run("make -s annealjson", LAB, deps=["soc/rtl/uart16_tx.sv", "soc/rtl/uart16_rx.sv"]).out)


@gen("closure_annealdata")
def annealdata(pg, pos, kw, cap):
    d = anneal()
    return data_block("closure-anneal", {"n": d["n"], "side": d["side"], "nets": d["nets"]})


@gen("closure_anneal")
def snapshots(pg, pos, kw, cap):
    d = anneal()
    fr, side, px = d["frames"], d["side"], 15
    check(fr[0]["cost"] > 3 * fr[-1]["cost"], "总线长缩短到不到三分之一")
    check(sum(d["warm"]) < sum(d["cold"]), "退火比只许变好的结果短")
    art = []
    for k in (0, 12, 28, len(fr) - 1):
        f = fr[k]
        W = side * px
        o = [f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 {W + 8} {W + 46}" width="{W + 8}" height="{W + 46}" role="img">',
             f'<text x="4" y="14" class="f-ink" font-weight="700">{["随便摆", "还很烫", "快凉了", "凉透了"][[0, 12, 28].index(k) if k < len(fr) - 1 else 3]}</text>',
             f'<text x="4" y="31" class="f-ink2" font-size="12">温度 {f["temp"]:.2f}　线长 {f["cost"]}</text>']
        c = [(4 + (p % side) * px + px / 2, 40 + (p // side) * px + px / 2) for p in f["pos"]]
        lines = "".join(f"M{c[n[0]][0]:.1f},{c[n[0]][1]:.1f}L{c[m][0]:.1f},{c[m][1]:.1f}" for n in d["nets"] for m in n[1:])
        o.append(f'<path d="{lines}" class="b-none s-data" stroke-width=".7" opacity=".55"/>')
        o += [f'<rect x="{x - 4.5:.1f}" y="{y - 4.5:.1f}" width="9" height="9" rx="2" class="b-comb"/>' for x, y in c]
        art.append("".join(o) + "</svg>")
    return markup.figure(pg, "".join(art), cap, cls="chart", ident="closure_anneal", src="实测数据", zoom=True)


@gen("closure_heap")
def heap(pg, pos, kw, cap):
    h = stored("now")["log"]["heap"]
    r = stored("now")["log"]["refine"]
    check(h[0][2] > 1.6 * h[-1][2] and r[-1] < .75 * h[-1][2], "二十来轮以后线长少了四成，退火又修掉四分之一以上")
    check(h[0][0] < h[-1][0], "只解方程的那条线越来越长")
    pick = [i for i in range(len(h)) if i % 3 == 0 or i == len(h) - 1]
    xs = [str(i + 1) for i in pick]
    art = chart.line_chart([("挤在一起的理想解", [h[i][0] / 1000 for i in pick]), ("推开以后", [h[i][1] / 1000 for i in pick]), ("每个都有真格子", [h[i][2] / 1000 for i in pick])],
                           xs, title="总线长（千格）", xlabel="第几轮", pw=430, h=290)
    return chart_figure(pg, [art], cap, ["轮", "理想解", "推开", "合法"], [[str(i + 1)] + [f"{v:,}" for v in h[i]] for i in range(len(h))], ident="closure_heap")


@gen("closure_slack")
def slack(pg, pos, kw, cap):
    g = stored("now")["log"]
    s = g["slack"]
    check(s[0][0] < 0 < s[0][1], "最慢的一组跨在 0 的两边")
    art = chart.col_chart([n * g["star"] for _, _, n in s], [f"{lo / 1000:.0f}" for lo, _, _ in s], title="还剩这么多余量的终点有多少个", xlabel="余量（ns），目标 50 MHz", pw=600, h=250)
    return chart_figure(pg, [art], cap, ["余量（ns）", "终点"], [[f"{lo / 1000:.2f} – {hi / 1000:.2f}", f"约 {n * g['star']:,}"] for lo, hi, n in s], ident="closure_slack")


WHAT = {"now": [("D-cache 的 tag 存储器读出来", r"u_tag\.mem"), ("比较 tag，命中了没有", r"u_tag\.rdata|rd_valid|rd_dirty"), ("D-cache 和写缓冲要不要等", r"fill_wait|u_wbuf|u_dcache"), ("M、X、D 段谁能往前走", r"u_lsu\.load|u_csr|^x|^d$|^d\b"), ("送到几百只触发器的使能", r"^m|u_muldiv|.*")],
        "shift": [("D-cache 的 tag 存储器读出来", r"u_tag\.mem"), ("比较 tag，命中了没有", r"way_tag|u_tag\.rdata|rd_valid"), ("M、X、D 段谁能往前走", r"mru|data_we|u_wbuf|^m$|victim"), ("队列里还剩几个，乘以 80", r"stack\.0\.6|bp_half"), ("新的一项写进哪几只触发器", r".*")]}


@gen("closure_path")
def paths(pg, pos, kw, cap):
    which = pos[0]
    st = stored(which)["runs"]["1"]["steps"]
    rows, at = [], 0
    for s in st:                                             # 顺着走，只往前不往回：同一段名字的归在一起
        while at < len(WHAT[which]) - 1 and not re.search(WHAT[which][at][1], s["net"]) and any(re.search(p, s["net"]) for _, p in WHAT[which][at + 1:]):
            at += 1
        name = WHAT[which][at][0]
        if not rows or rows[-1][0] != name:
            rows.append([name, [0.0, 0.0]])
        rows[-1][1][1 if s["kind"] == "routing" else 0] += s["ns"]
    total = sum(sum(v) for _, v in rows)
    art = chart.stack_hbar([(n, v) for n, v in rows], ["逻辑", "连线"], title=f"最慢的一条路，{total:.1f} ns", unit=" ns", w=760, digits=1)
    return chart_figure(pg, [art], cap, ["走到哪里", "逻辑（ns）", "连线（ns）"], [[n, f"{a:.2f}", f"{b:.2f}"] for n, (a, b) in rows], ident=f"closure_path_{which}")


@gen("closure_map")
def fmap(pg, pos, kw, cap):
    svg = (RES / f"{pos[0]}_1.svg").read_text(encoding="utf-8")
    return markup.figure(pg, svg, cap, cls="chart", ident="closure_map", src="实测数据", zoom=True)


@gen("closure_dots")
def dots(pg, pos, kw, cap):
    names = [("uart", "原来的"), ("div5", "只改一个常数"), ("dff", "综合加 -dff"), ("noabc", "综合加 -noabc")]
    data = [(t, fmax(n)) for n, t in names]
    check(all(len(v) == 40 for _, v in data), "每个版本四十颗种子")
    m = {n: statistics.median(fmax(n)) for n, _ in names}
    check(abs(m["div5"] / m["uart"] - 1) < .025 and -.07 < m["dff"] / m["uart"] - 1 < -.025 and m["noabc"] < .8 * m["uart"], "改常数差不多；-dff 慢百分之四上下；-noabc 慢两成以上")
    lo, hi, x0, w, rh = 75, 125, 150, 600, 46
    X = lambda v: x0 + (v - lo) / (hi - lo) * w                                                         # noqa: E731
    H = rh * len(data) + 52
    o = [f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 {x0 + w + 30} {H}" width="{x0 + w + 30}" height="{H}" role="img">']
    for v in range(80, 125, 10):
        o.append(f'<path d="M{X(v):.1f},8V{H - 34}" class="b-none s-line" stroke-width="1"/><text x="{X(v):.1f}" y="{H - 16}" text-anchor="middle" font-size="12" class="f-ink2">{v}</text>')
    o.append(f'<text x="{x0 + w}" y="{H - 16}" text-anchor="middle" font-size="12" class="f-ink2">MHz</text>')
    for i, (t, v) in enumerate(data):
        y = 8 + rh * i + rh / 2
        o.append(f'<text x="{x0 - 12}" y="{y + 4:.0f}" text-anchor="end" font-size="13" class="f-ink">{escape(t)}</text>')
        for k, x in enumerate(v):
            o.append(f'<circle cx="{X(x):.1f}" cy="{y + (k * 7 % 5 - 2) * 4.2:.1f}" r="3.4" class="c-f{i + 1}" opacity=".7"/>')
        md = statistics.median(v)
        o.append(f'<path d="M{X(md):.1f},{y - 17:.1f}v34" class="b-none s-ink" stroke-width="2.4"/>')
    o.append("</svg>")
    rows = [[t, f"{min(v):.1f}", f"{statistics.median(v):.1f}", f"{max(v):.1f}"] for t, v in data]
    return chart_figure(pg, ["".join(o)], cap, ["版本", "最小", "中位数", "最大"], rows, ident="closure_dots")


@gen("closure_power")
def power(pg, pos, kw, cap):
    out = run("make -s power A=uart BB=dff", LAB, deps=["soc/rtl/uart16*.sv", "soc/rtl/sfifo.sv"]).out
    d = [(int(a), int(b)) for a, b in re.findall(r"每边 +(\d+) 颗种子： *(\d+)%", out)]
    check(d[0] == (3, 0) and dict(d)[24] > 70 and dict(d)[5] < 35, "三颗一定看不出来，五颗不到三分之一，二十四颗七成以上")
    art = chart.col_chart([b for _, b in d], [str(a) for a, _ in d], title="差别是 4% 的时候，看得出来的机会", xlabel="每边跑几颗种子", unit="%", pw=420, h=230, vmax=100)
    return chart_figure(pg, [art], cap, ["每边几颗", "看得出来"], [[str(a), f"{b}%"] for a, b in d], ident="closure_power")


@gen("closure_rounds")
def rounds(pg, pos, kw, cap):
    old = run("python3 -B runs.py stale now shift cmp direct", LAB, deps=["soc/rtl/*.sv", "cpu/sys/rtl/*.sv", "fpga/board/rtl/*.sv"]).out.strip()
    if "最新" not in old:
        pg.warns.append(f"待测：{old} 的结果是源代码改动之前量的")
    rows = []
    for n, what in (("shift", "取指队列出队要搬动"), ("now", "队列改成环形，只动指针"), ("cmp", "比较器不用进位链（综合选项）"), ("direct", "两个 cache 改成直接映射")):
        v, u = fmax(n), stored(n)["used"]
        if len(v) < SEEDS:
            mark = wait(pg, f"{what}，还差 {SEEDS - len(v)} 颗种子")
        cell = (f"<b>{statistics.median(v):.1f}</b>（" + "、".join(f"{x:.1f}" for x in v) + "）") if v else ""
        rows.append([escape(what), cell + (" " + mark if len(v) < SEEDS else ""), str(u.get("TRELLIS_COMB", "")), str(u.get("MULT18X18D", ""))])
    a, b = fmax("shift"), fmax("now")
    check(max(a) * 1.45 < min(b), "改之后最差的一次，也比改之前最好的一次快一半")
    check(stored("shift")["used"]["MULT18X18D"] == 5 and stored("now")["used"]["MULT18X18D"] == 4, "第一版多用了一个乘法器")
    return markup.figure(pg, '<div style="text-align:left">' + table(["版本", "最高频率（MHz）：中位数，各颗种子", "查找表", "乘法器"], rows, align=".. r r".replace(" ", "")) + "</div>", cap, cls="chart", ident="closure_rounds", src="实测数据", zoom=False)


@gen("closure_verdict")
def verdict(pg, pos, kw, cap):
    """收敛记录后面的那几句话，由结果决定"""
    import sys
    sys.path.insert(0, str(ROOT / LAB))
    import ab
    out = []
    a, b = fmax("shift"), fmax("now")
    if min(len(a), len(b)) >= SEEDS:
        r = ab.compare(a, b)
        out.append(f"<p>队列这一改：中位数 {r['median'][0]:.1f} → {r['median'][1]:.1f} MHz，{r['gain']:+.0f}%，置换检验 p = {r['p']:.3f}。</p>")
    else:
        out.append(f"<p>队列这一改：{statistics.median(a):.1f} → {statistics.median(b):.1f} MHz，快了六成；种子之间只差 3% 上下。{wait(pg, '四对四的置换检验')}</p>")
    for n, what in (("cmp", "比较器换一种搭法"), ("direct", "cache 改成直接映射")):
        v = fmax(n)
        if len(v) >= SEEDS and len(b) >= SEEDS:
            r = ab.compare(b, v)
            out.append(f"<p>{what}：{r['median'][0]:.1f} → {r['median'][1]:.1f} MHz（{r['gain']:+.1f}%），p = {r['p']:.3f}，{escape(r['verdict'])}。</p>")
        else:
            out.append(f"<p>{what}：{wait(pg, '和现在的系统比')}</p>")
    return "".join(out)

"""状态机加数据通路那一章（fsmd）的生成器：除法的逐步表、乘法器的面积和时间、接收器的容差、“找第一个错”的题目。数字全部来自运行。"""
import re

import chart
import wave
from genlib import chart_figure, code, data_block, gen, need, run, table

LAB = "labs/fsmd"


def _trace(cmd: str, vcd: str, sigs: list[str], n: int, ok=0) -> list[dict[str, int]]:
    """运行一次仿真，读出收下操作数之后每个时钟沿的寄存器值。第 0 行是刚收下的样子。"""
    res = run(cmd, LAB, ok=ok, save=[vcd])
    v = wave.Vcd(res.files[vcd])
    edges = v.edges("dut.clk", 1, v.end)
    k0 = next(i for i, t in enumerate(edges) if v.get("dut.start").at(t - 1) == "1")
    return [{s: int(v.get(f"dut.{s}").at(edges[k0 + r] + 1), 2) for s in sigs} for r in range(n + 1)]


@gen("fsmd_steps")
def fsmd_steps(pg, pos, kw, cap):
    """@gen fsmd_steps 200 7 → 逐位除法每一步的样子（8 位）"""
    a, b = int(pos[0]), int(pos[1])
    rows = _trace(f'make -s sim-divseq N=8 PLUS="+a={a} +b={b}"', "build/divseq.vcd", ["rem", "quo"], 8)
    if (rows[8]["quo"], rows[8]["rem"]) != divmod(a, b):
        raise RuntimeError(f"{a} ÷ {b} 的最后一步是 {rows[8]}")
    out = []
    for i in range(8):
        now, nxt = rows[i], rows[i + 1]
        bit, q = now["quo"] >> 7, nxt["quo"] & 1
        sh = now["rem"] * 2 + bit
        if nxt["rem"] != (sh - b if q else sh):
            raise RuntimeError(f"第 {i + 1} 步对不上：{now} → {nxt}")
        out.append([str(i + 1), str(bit), f"{now['rem']} × 2 + {bit} = <b>{sh}</b>", f"{sh} − {b} = {sh - b}，够减" if q else "不够减", f"<b>{q}</b>", str(nxt["rem"])])
    return table(["第几步", "接下来的一位", "接到余数后面", f"试着减 {b}", "商的这一位", "新的余数"], out, "cc..cc")


def _lc(cmd: str) -> tuple[int, float]:
    res = run(cmd, LAB)
    return need(res, r"ICESTORM_LC:\s+(\d+)/", int), need(res, r"Max frequency for clock.*: ([\d.]+) MHz")


@gen("fsmd_muls")
def fsmd_muls(pg, pos, kw, cap):
    """16 × 16 的三种乘法器：一个周期乘完、逐位、逐位而且加法器减半"""
    rows, t = [], {}
    for name, f in (("一个周期乘完", "alt/mulseq_1cycle.sv"), ("逐位", "mulseq.sv"), ("逐位，被乘数不动", "alt/mulseq_half.sv")):
        lc, mhz = _lc(f"make -s fmax-mulseq DUT={f}")
        cyc = need(run(f"make -s sim-mulseq DUT={f}", LAB), r"每次 (\d+) 个周期", int)
        t[name] = lc, cyc * 1000 / mhz
        rows.append([f"{name}（{code(f)}）", str(lc), f"{mhz:.0f} MHz", str(cyc), f"{cyc * 1000 / mhz:.0f} ns"])
    big, seq = t["一个周期乘完"], t["逐位"]
    # 正文说：逐位的面积是一个周期乘完的七分之一左右，时间是三四倍
    if not (6 < big[0] / seq[0] < 9 and 3 < seq[1] / big[1] < 4.5):
        raise RuntimeError(f"和正文的说法对不上：{t}")
    return table(["16 位 × 16 位", "逻辑单元", "最高频率", "一次要几个周期", "一次要多久"], rows, ".rrrr")


@gen("fsmd_areatime")
def fsmd_areatime(pg, pos, kw, cap):
    pts, rows, got = [], [], {}
    for k in (1, 2, 4, 8, 16):
        lc, mhz = _lc(f"make -s fmax-mulk P='-set K {k}'")
        ns = (16 // k + 1) * 1000 / mhz
        got[k] = lc, ns
        pts.append((f"K = {k}", lc, ns, 0))
        rows.append([f"一个周期 {k} 位", str(lc), f"{mhz:.0f} MHz", str(16 // k + 1), f"{ns:.0f} ns"])
    lc, mhz = _lc("make -s fmax-mulseq DUT=alt/mulseq_1cycle.sv")
    star = lc, 2000 / mhz
    pts.append(("一个 * 号", lc, star[1], 1))
    rows.append(["一个 * 号", str(lc), f"{mhz:.0f} MHz", "2", f"{star[1]:.0f} ns"])
    # 正文说：K 从 1 到 4，面积约两倍、时间少四成左右；从 4 到 16，面积又是两倍多，时间不再下降；* 号比 K = 16 快将近一倍
    if not (1.7 < got[4][0] / got[1][0] < 2.2 and .5 < got[4][1] / got[1][1] < .65 and got[16][0] / got[4][0] > 2.2
            and abs(got[16][1] / got[4][1] - 1) < .12 and star[1] < .58 * got[16][1]):
        raise RuntimeError(f"和正文的说法对不上：{got} {star}")
    # 每个点旁边都写了名字，只给一个系列名，就不画图例
    # 正文说：* 号拆成压缩树（很多排全加器，最后一个加法器），K = 16 的那份是 16 个加法器串着
    count = lambda out, cell: need(out, rf"^\s+(\d+)\s+\$" + cell + r"\s*$", int)          # noqa: E731
    pre = "proc; opt; wreduce; alumacc; maccmap; tee -a /dev/stdout stat"
    tree = run(f"yosys -q -p 'read_verilog -sv alt/mulseq_1cycle.sv; hierarchy -top mulseq; {pre}'", LAB)
    row = run(f"yosys -q -p 'read_verilog -sv mulk.sv; hierarchy -top mulk -chparam K 16; {pre}'", LAB)
    if count(tree, "fa") < 10 or count(tree, "alu") != 1 or count(row, "alu") < 16 or "$fa" in row.out:
        raise RuntimeError("综合出来的结构和正文的说法对不上")
    c = chart.scatter(pts, ["做法"], title="同一个 16 × 16 乘法：面积和时间", xlabel="逻辑单元", ylabel="做一次要多久（ns）", w=640, h=340)
    return chart_figure(pg, [c], cap, ["做法", "逻辑单元", "最高频率", "周期数", "一次要多久"], rows, ident="fsmd_areatime", src="nextpnr-ice40 实测")


@gen("fsmd_rxtol")
def fsmd_rxtol(pg, pos, kw, cap):
    res = run("python3 -B rxsweep.py --points 104", LAB)
    data = {float(e): (float(a), float(b)) for e, a, b in re.findall(r"^\s*([+-][\d.]+) %\s+([\d.]+) %\s+([\d.]+) %", res.out, re.M)}
    es = [e for e in range(-14, 9, 2)]
    if any(e not in data for e in es):
        raise RuntimeError(f"rxsweep 的输出不完整\n{res.out[-600:]}")
    if data[0][0] != 0 or data[0][1] < 50:
        raise RuntimeError(f"和正文的说法对不上：偏差为 0 时收错 {data[0]}")
    vals = [[data[e][k] for e in es] for k in (0, 1)]
    c = chart.heat(["直接数时钟", "16 倍节拍"], [f"{e:+d}%" if e else "0" for e in es], vals, title="收错的字节占百分之几（12 MHz 时钟，115200 波特）", xlabel="发送方的速率偏多少（负数偏慢，正数偏快）",
                   cw=54, rh=34, digits=0, vmax=100)
    return chart_figure(pg, [c], cap, ["发送方的速率", "直接数时钟", "16 倍节拍"], [[f"{e:+.1f}%", f"{data[e][0]:.0f}%", f"{data[e][1]:.0f}%"] for e in sorted(data)], ident="fsmd_rxtol", src="仿真实测")


# ───────────────────────── 找第一个错：三题 ─────────────────────────
def _gcd(p):
    x, y = p["x"], p["y"]
    if x == y or not x or not y:
        return dict(p)
    return {"x": x - y, "y": y} if x > y else {"x": x, "y": y - x}


def _mul(p):
    return {"mplier": p["mplier"] >> 1, "mcand": p["mcand"] * 2 & 0xffff, "acc": p["acc"] + (p["mcand"] if p["mplier"] & 1 else 0) & 0xffff}


def _div(p, b=7):
    sh = p["rem"] * 2 + (p["quo"] >> 7)
    fits = sh >= b
    return {"rem": sh - b if fits else sh, "quo": (p["quo"] << 1 & 0xff) | fits}


PUZZLES = [
    dict(title="最大公约数 48 和 18", unit="gcd", bug="gcd_swap", args="+a=48 +b=18 +limit=30", cols=["x", "y"], step=_gcd, n=5, first=3, see={"y": 250},
         rule=["x、y 里大的那一个减去小的那一个，写回大的那一个", "两个相等就停下来，不再变"],
         why="y 应当是 18 − 12 = 6，这里却算成 12 − 18 = −6，在 8 位里就是 250。减法的两个数写反了：y <= x − y。"),
    dict(title="乘法 29 × 167", unit="mulseq", bug="mulseq_trunc", args="+a=29 +b=167", cols=["mplier", "mcand", "acc"], step=_mul, n=8, first=4, see={"mcand": 208},
         rule=["mplier 的最低位是 1，acc 加上 mcand；是 0，acc 不变", "mcand 左移一位，也就是乘以 2；mplier 右移一位"],
         why="232 左移一位应当是 464，这里只剩 208，差了 256，也就是 2 的 8 次方：第 8 位丢了。mcand 的高半边每次都被清零，是位宽截断。"
             "看结果的人最先注意到的是 acc，可它到第 6 个周期才跟着错，比真正的错晚了两个周期。"),
    dict(title="除法 63 ÷ 7", unit="divseq", bug="divseq_gt", args="+a=63 +b=7", cols=["rem", "quo"], step=_div, n=8, first=5, see={"rem": 7},
         rule=["rem 左移一位，把 quo 的最高位接在后面；够减 7 就减掉", "quo 左移一位，最低位填：够减填 1，不够减填 0"],
         why="3 × 2 + 1 = 7，减去 7 正好得 0，够减；这里却当成不够减，余数留下了 7，商填了 0。比较写成了 shifted > dvsr，漏掉了相等的情形。"),
]


@gen("fsmd_puzzles")
def fsmd_puzzles(pg, pos, kw, cap):
    out = []
    for p in PUZZLES:
        cmd = f'make -s sim-{p["unit"]} N=8 PLUS="{p["args"]}"'
        vcd = f'build/{p["unit"]}.vcd'
        good = _trace(cmd, vcd, p["cols"], p["n"])
        bad = _trace(cmd + f' DUT=bugs/{p["bug"]}.sv', vcd, p["cols"], p["n"], ok=None)
        # 好的那一份必须处处符合规则；坏的那一份和规则比，得到“自己犯的错”
        for r in range(p["n"]):
            if p["step"](good[r]) != good[r + 1]:
                raise RuntimeError(f"{p['title']}：好的设计第 {r + 1} 行和规则对不上 {good[r]} → {good[r + 1]}")
        wrong = [[r, c] for r in range(p["n"] + 1) for c, k in enumerate(p["cols"]) if good[r][k] != bad[r][k]]
        own = [[r + 1, c] for r in range(p["n"]) for c, k in enumerate(p["cols"]) if p["step"](bad[r])[k] != bad[r + 1][k]]
        first = min(r for r, _ in wrong)
        if first != p["first"] or any(bad[first][k] != v for k, v in p["see"].items()):
            raise RuntimeError(f"{p['title']}：第一个错在第 {first} 行 {bad[first]}，和解说对不上")

        def show(k, v):
            return format(v, "08b") if k in ("mplier", "quo") else str(v)
        out.append({"title": p["title"], "rule": p["rule"], "cols": p["cols"], "rows": [[show(k, row[k]) for k in p["cols"]] for row in bad], "first": first, "wrong": wrong,
                    "own": [x for x in own if x in wrong], "why": p["why"]})
    return data_block("fsmd-puzzles", out)

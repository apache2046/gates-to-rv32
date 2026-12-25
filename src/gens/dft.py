"""可测性设计一章的数据图和表，数字全部来自 asic/dft 里的命令。"""
import re

import chart
import runner
from genlib import chart_figure, gen, need, table

LAB = "asic/dft"
SIM, SEQ = ("py/netlist.py", "py/fsim.py"), ("py/netlist.py", "py/fsim.py", "py/seqsim.py", "wdt.sv")


def measured(cmd: str, *files: str) -> str:
    """运行一条较慢的命令，返回它的输出。只有列出的这些文件（和 cpu/common）变了，才重新跑。"""
    res = runner.run(cmd, LAB, scope=[f"{LAB}/{f}" for f in ("Makefile", *files)])
    if res.rc:
        res.forget()
        raise RuntimeError(f"{cmd} 返回 {res.rc}\n{res.out[-1200:]}")
    return res.out


def holds(ok: bool, what: str) -> None:
    """图注和正文里说的话，画图的时候顺便核对；数据变了，构建就停下来。"""
    if not ok:
        raise RuntimeError(f"正文里说的不再成立：{what}")


def curve(cmd: str, *files: str) -> list[tuple[int, int, float]]:
    """覆盖率随输入组数（或周期数）增长的那张表：（组数，测出几个，百分之几）。"""
    rows = [(int(a.replace(",", "")), int(b.replace(",", "")), float(c)) for a, b, c in re.findall(r"^\s+([\d,]+)\s+([\d,]+)\s+([\d.]+)%$", measured(cmd, *files), re.M)]
    if len(rows) < 3:
        raise RuntimeError(f"{cmd} 没有打印覆盖率")
    return rows


@gen("dft_curve")
def dft_curve(pg, pos, kw, cap):
    """随机输入的覆盖率曲线：ALU 加比较器，和寄存器堆。"""
    a, b = curve("make -s random-exu N=65536", *SIM, "exu.sv"), curve("make -s random-regs N=65536", *SIM)
    at = {k: p for k, _, p in a}
    holds(73 < at[64] < 74 and 0 < at[65536] - at[1024] < 2, "ALU：64 组七成多，从一千组到六万多组只多不到两个百分点")
    holds({p for k, _, p in b if k >= 1024} == {98.36}, "寄存器堆：一千组以后停在 98.36%")
    xs = [f"{k:,}" for k, _, _ in a]
    c = chart.line_chart([("ALU 加比较器", [p for _, _, p in a]), ("寄存器堆", [p for _, _, p in b])], xs, title="测出的故障占百分之几", xlabel="随机输入的组数（每一格是前一格的 4 倍）", unit="%", pw=520, h=310)
    rows = [[x, f"{u[1]:,}", f"{u[2]:.2f}%", f"{v[1]:,}", f"{v[2]:.2f}%"] for x, u, v in zip(xs, a, b)]
    return chart_figure(pg, [c], cap, ["组数", "ALU 加比较器：测出", "覆盖率", "寄存器堆：测出", "覆盖率"], rows, ident="curve", src="asic/dft 实测")


@gen("dft_cover")
def dft_cover(pg, pos, kw, cap):
    """24 位看门狗：功能测试和扫描测试，覆盖率随周期数怎样变。"""
    f, s = curve("make -s func-wdt", *SEQ), curve("make -s cover-wdt", *SEQ, "py/scan.py", "py/atpg.py")
    done = s[-1][0]                                             # 扫描测试到这里就做完了
    holds(f[-1][0] == 10000 and f[-1][2] < 2 and s[-1][0] == 1074 and s[-1][2] == 100, "功能测试一万个周期不到 2%，扫描测试 1,074 个周期到 100%")
    at = {k: p for k, _, p in s}
    xs = [k for k, _, _ in f]
    scan = [at[k] if k in at else s[-1][2] for k in xs]
    c = chart.line_chart([("功能测试", [p for _, _, p in f]), ("扫描测试", scan)], [f"{k:,}" for k in xs], title="测出的故障占百分之几", xlabel="已经用掉的时钟周期", unit="%", pw=440, h=300)
    rows = [[f"{k:,}", f"{p:.2f}%", f"{q:.2f}%" + (f"（{done:,} 个周期时就做完了）" if k > done else "")] for (k, _, p), q in zip(f, scan)]
    return chart_figure(pg, [c], cap, ["周期数", "功能测试", "扫描测试"], rows, ident="cover", src="asic/dft 实测")


@gen("dft_march")
def dft_march(pg, pos, kw, cap):
    """四种存储器测试 × 六类毛病，各抓住百分之几。"""
    out = measured("make -s sim-march", "march.sv", "march_table.sv", "ram_bad.sv", "tb_march.sv")
    rows = [(n.strip(), int(t), [int(x) for x in g.split()]) for n, t, g in re.findall(r"^(\S.*?)\s{2,}(\d+) 种\s+([\d ]+)$", out, re.M)]
    ops = need(out, r"^每个格子读写几次\s+([\d ]+)$", cast=None).split()
    if len(rows) != 6 or len(ops) != 4:
        raise RuntimeError("make sim-march 的表和预期的不一样")
    holds(all(g[3] == t for _, t, g in rows) and ops[3] == "10" and [g[0] for n, _, g in rows if "译码器" in n] == [0], "March C- 全部抓住，全 0 全 1 抓不到译码器的毛病")
    algos = ["全 0 全 1", "棋盘格", "MATS+", "March C-"]
    c = chart.heat([n for n, _, _ in rows], [f"{a}（{k} 次）" for a, k in zip(algos, ops)], [[100 * g / t for g in got] for _, t, got in rows],
                   title="抓住的占百分之几（括号里是每个格子读写几次）", unit="%", cw=118, rh=32, digits=0, vmax=100)
    body = [[n, str(t)] + [str(g) for g in got] for n, t, got in rows]
    return chart_figure(pg, [c], cap, ["毛病", "一共几种"] + [f"{a} 抓住" for a in algos], body, ident="march", src="asic/dft 实测")


@gen("dft_iddq")
def dft_iddq(pg, pos, kw, cap):
    """一处短路对逻辑和静态电流的影响：只列 a = 0 的几行（m 应当是 1）。"""
    out = measured("make -s iddq", "iddq.sp", "py/iddq.py", "py/netlist.py", "exu.sv")
    rows = re.findall(r"^(没有缺陷|\d+ kΩ)\s+0\s+1\s+([\d.]+ \S+A)\s+([\d.]+ V)\s+0\s+([\d.]+ V)( .*错了)?$", out, re.M)
    if len(rows) != 4:
        raise RuntimeError("make iddq 的表和预期的不一样：" + out[-600:])
    holds(rows[0][1] == "1.85 pA" and rows[1][2] == "0.17 V" and bool(rows[1][4]) and not any(r[4] for r in rows[2:]) and "17.4" in rows[3][1], "1 kΩ 逻辑出错，10 kΩ 和 100 kΩ 不出错，电流 1.85 pA 对 17.4 µA")
    body = [[n if n == "没有缺陷" else f"短路，电阻 {n}", i, m, y, "错" if bad else "对", "看得出" if (n != "没有缺陷" and bad) else "" if n == "没有缺陷" else "看不出",
             "看得出" if "µA" in i else ""] for n, i, m, y, bad in rows]
    return table(["m 和地线之间", "静态电流", "m（应当是 1）", "y（应当是 0）", "逻辑", "固定型故障的向量", "量静态电流"], body, ".rrrccc")

"""键盘那一侧的电平转换：一只 BSS138 晶体管、两个电阻，两个方向都要通。用 ngspice 仿真。

    python3 shifter.py                 谁都不拉、键盘拉低、芯片拉低，两边各是几伏，多久才升回去
    python3 shifter.py --CABLE 1000    键盘线的电容，pF（默认 200：1 m 多的线，估计的）
    python3 shifter.py --DIRECT 1      不要晶体管，一根线直接接过去
    python3 shifter.py --DEAD 1        板子的 3.3 V 还没有来，键盘已经有 5 V 了
    python3 shifter.py --part 1        先验一验晶体管的模型：导通电阻、阈值，和数据手册比
"""
import shutil
import subprocess
import tempfile
from pathlib import Path

from show import answer, given, option, table

MISSING = "SKIP  没有找到 ngspice，不做这个实验（装法见“模拟电路仿真”那一章）"

# BSS138 的模型：阈值、导通电阻、体二极管、电容，都照手册第 3、4 页 25 °C 的曲线凑出来，--part 1 会对一遍。
# 体二极管不是另外加的：管子造出来就有，从源极通向漏极，方向反过来不通
MODEL = """.model NMOS NMOS(LEVEL=1 VTO=1.18 KP=0.4 RD=0.63 RS=0.63 CGSO=30p CGDO=10p)
.model BODY D(IS=4e-14 N=1.0 RS=0.3 CJO=10p)
.model CLAMP D(IS=1e-13 N=1.1 RS=20)
.model SW SW(RON=50 ROFF=1G VT=0.5 VH=0)
.model PAD SW(RON=20 ROFF=1G VT=0.5 VH=0)
.subckt BSS138 g s d
M1 d g s s NMOS W=1 L=1
D1 s d BODY
.ends"""


def run(deck, analysis, probes):
    """交给 ngspice，取回一张表：第一列是时间或者电压。没有装 ngspice 返回 None。"""
    exe = shutil.which("ngspice")
    if not exe:
        return None
    text = "\n".join(["* sch", MODEL, *deck, ".control", "set wr_singlescale", analysis, "wrdata out.txt " + " ".join(probes), "quit", ".endc", ".end", ""])
    with tempfile.TemporaryDirectory() as d:
        Path(d, "t.sp").write_text(text, encoding="utf-8")
        p = subprocess.run([exe, "-b", "t.sp"], cwd=d, stdin=subprocess.DEVNULL, stdout=subprocess.PIPE, stderr=subprocess.STDOUT)
        if not Path(d, "out.txt").exists():
            raise SystemExit(p.stdout.decode(errors="replace")[-1500:])
        return [[float(x) for x in t.split()] for t in Path(d, "out.txt").read_text().splitlines()]


def board(cable=200.0, direct=False, dead=False):
    """G1 上键盘时钟的那一路。kbd：键盘一侧；pin：芯片的引脚。两只开关代替两边的开漏输出，20 µs 起键盘拉低，80 µs 起芯片拉低。"""
    v33 = 0 if dead else 3.3
    return ["V5 v5 0 5", f"V33 v33 0 {v33}", "R32 v5 kbd 4.7k", f"Ccable kbd 0 {cable}p", "Cpin pin 0 6p",
            "Dclamp pin v33 CLAMP",                                 # 引脚里面有一只通向 3.3 V 的二极管（手册 32 页）
            "Rwire kbd pin 0.1" if direct else "R30 v33 pin 10k\nXQ1 v33 pin kbd BSS138",
            "Va a 0 PULSE(0 1 20u 100n 100n 30u 1)", "S1 kbd 0 a 0 SW", "Vb b 0 PULSE(0 1 80u 100n 100n 30u 1)", "S2 pin 0 b 0 PAD"]


def at(rows, t, col):
    return min(rows, key=lambda r: abs(r[0] - t))[col]


def rise(rows, col, start, end):
    """松手以后从 10 % 升到 90 % 用多久，微秒。"""
    cut = [r for r in rows if r[0] >= start]
    lo, hi = at(rows, start, col), at(rows, end, col)
    a = next(r[0] for r in cut if r[col] >= lo + 0.1 * (hi - lo))
    return (next(r[0] for r in cut if r[col] >= lo + 0.9 * (hi - lo)) - a) * 1e6


def part():
    """晶体管自己：(是什么, 模型, 手册)。手册的数从曲线上读，误差大约 5 %。"""
    out = []
    for vgs, amp, says, page in ((10.0, 0.2, 1.55, 8), (4.5, 0.1, 2.0, 7), (2.5, 0.05, 3.4, 5)):
        r = run([f"Vg g 0 {vgs}", f"Id 0 d {amp}", "X1 g 0 d BSS138"], "op", ["v(d)"])
        out.append([f"栅极 {vgs:g} V，导通电阻 Ω（图 {page}）", r[0][-1] / amp, says])
    r = run(["Vg g 0 0", "Rs g d 1", "X1 g 0 d BSS138"], "dc Vg 0 3 0.002", ["i(Vg)"])       # 栅极和漏极连着，扫电压
    out.append(["250 µA 时的阈值 V（第 2 页）", next(x[0] for x in r if abs(x[1]) >= 250e-6), 1.2])
    for amp, says in ((1e-3, 0.62), (0.1, 0.74)):
        r = run([f"Is 0 s {amp}", "X1 s s 0 BSS138"], "op", ["v(s)"])
        out.append([f"体二极管通 {1000 * amp:g} mA 时的压降 V（图 9）", r[0][-1], says])
    return out


def main():
    if run(["V1 a 0 1", "R1 a 0 1"], "op", ["v(a)"]) is None:
        print(MISSING)
        return
    if given("part"):
        got = part()
        if not answer(got):
            table(["BSS138", "模型", "手册的曲线"], [[n, f"{a:.2f}", f"{b:.2f}"] for n, a, b in got])
        return
    cable, direct, dead = option("CABLE", 200), bool(option("DIRECT", 0)), bool(option("DEAD", 0))
    rows = run(board(cable, direct, dead), "tran 50n 140u", ["v(kbd)", "v(pin)", "i(V33)"])
    spots = (("谁都不拉", 15e-6), ("键盘拉低", 45e-6), ("都松手以后", 78e-6), ("芯片拉低", 105e-6))
    got = [[name, at(rows, t, 1), at(rows, t, 2), 1000 * at(rows, t, 3)] for name, t in spots]
    if answer({"rows": [[1e6 * r[0], r[1], r[2]] for r in rows], "spots": got}):
        return
    table(["", "键盘一侧 V", "芯片引脚 V", "灌进 3.3 V 电源 mA"], [[n, f"{a:.2f}", f"{b:.2f}", f"{max(i, 0):.2f}"] for n, a, b, i in got])
    top = max(r[2] for r in rows)
    print(f"  引脚上最高 {top:.2f} V，手册的极限是 {'3.60 V' if not dead else '3.60 V，而且这时芯片还没有电'}{'：越过了' if top > 3.6 else ''}")
    if not direct and not dead:
        print(f"  松手以后升回去（10 % – 90 %）：键盘一侧 {rise(rows, 1, 50.2e-6, 79e-6):.1f} µs，芯片一侧 {rise(rows, 2, 50.2e-6, 79e-6):.1f} µs；"
              "键盘的时钟最快 16.7 kHz，半个周期 30 µs")


if __name__ == "__main__":
    main()

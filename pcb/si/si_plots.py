"""把实验结果画成曲线，存成能用浏览器打开的网页。书里的曲线图也是这些函数画的。

    make plot-term              画 build/plot_term.html
    python3 si_plots.py         有哪些可以画

每一项是：要运行的命令（都带 --json），和画图的函数。函数拿到数据，返回 (几张 SVG, 表头, 表格行)。
画线的工具借用 asic/spice/xyplot.py。
"""
import json
import subprocess
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parents[1] / "asic" / "spice"))
from xyplot import page, xy                                            # noqa: E402

sys.path.pop(0)


def clock(n, dt):
    """n 个点的时间，单位 ns。"""
    return [k * dt * 1e9 for k in range(n)]


def edge(d):
    names = {"0.32": "0.32 ns", "1.75": "1.75 ns", "5.0": "5 ns"}
    lines = [(names[k], clock(len(v), d["dt"]), v, {"color": c}) for (k, v), c in zip(d["waves"].items(), (2, 1, 3))]
    a = xy(lines, title="同一根 50 mm 的线，三种边沿：线尾的电压", xlabel="时间 ns", ylabel="V", w=640, h=300,
           ylim=(0, 5.6), hlines=[(3.3, "3.3 V")], xname="{} ns", yname="{} V")
    return [a], ["边沿", "最高到 V"], [[names[k], f"{max(v):.2f}"] for k, v in d["waves"].items()]


def bounce(d):
    near, far = d["volts"]["源端"], d["volts"]["线尾"]
    t = clock(len(near), d["dt"])
    a = xy([("源端", t, near, {"color": 1}), ("线尾", t, far, {"color": 2})],
           title="一个 3.3 V 的台阶，来回弹", xlabel="时间 ns", ylabel="V", w=640, h=300, ylim=(0, 5.2),
           hlines=[(3.3, "3.3 V")], xname="{} ns", yname="{} V")
    return [a], ["第几趟", "到了哪一头", "电压 V"], [[str(k), h, f"{v:.3f}"] for k, h, _, v, _ in d["rows"]]


def term(d):
    out = []
    for place in ("线尾", "中间"):
        lines = [(name, clock(len(w[place]), d["dt"]), w[place], {"color": c})
                 for (name, w), c in zip(d["waves"].items(), (2, 1, 3))]
        out.append(xy(lines, title=f"{place}的电压", xlabel="时间 ns", ylabel="V", w=354, h=300, xlim=(0, 7),
                      ylim=(0, 5.6), hlines=[(3.3, "")], xname="{} ns", yname="{} V"))
    return out, ["接法", "线尾最高 V", "停在 V"], [[r[0], f"{r[1]:.2f}", f"{r[2]:.2f}"] for r in d["rows"]]


def sck(d):
    r50, out = f"R50 是 {d['ohms']:g} Ω", []
    for title, pick, levels in (
            ("FPGA（快的模型）推动 SCK", (("before", "第一次布好", 2), ("after", "现在的板子", 1)), [(3.8, "上限"), (3.3, "")]),
            ("我们自己的芯片推动 SCK", (("kept", r50, 2), ("zero", "R50 是 0 Ω", 1)), [(2.64, "80%"), (0.66, "20%")])):
        lines = [(label, clock(len(d["waves"][k]), d["dt"]), d["waves"][k], {"color": c}) for k, label, c in pick]
        out.append(xy(lines, title=title, xlabel="时间 ns", ylabel="PSRAM 脚上的电压 V", w=354, h=300,
                      xlim=(0, 5), ylim=(0, 4.4), hlines=levels, xname="{} ns", yname="{} V"))
    return out, ["谁在推现在的板子", "串联 Ω", "冲过头 V", "边沿 ns"], d["rows"]


def z0(d):
    w = [r[0] for r in d["rows"]]
    a = xy([("场求解器", w, [r[1] for r in d["rows"]], {"color": 1, "dots": True}),
            ("IPC-2141 的公式", w, [r[3] for r in d["rows"]], {"color": 2, "dots": True})],
           title="线越宽，阻抗越低；公式在宽线上走丢", xlabel="线宽 mm（离平面 0.21 mm）", ylabel="Ω", w=640, h=310,
           xlim=(0, 1.1), ylim=(0, 95), hlines=[(50, "50 Ω")], xname="线宽 {} mm", yname="{} Ω")
    return [a], ["线宽 mm", "求解器 Ω", "IPC-2141 Ω"], [[f"{r[0]:g}", f"{r[1]:.1f}", f"{r[3]:.1f}"] for r in d["rows"]]


def cut(d):
    lines = [(name, list(range(len(v))), v, {"color": f"q{k + 3}"}) for k, (name, v) in enumerate(d["cut"].items()) if name != "1 MHz"]
    a = xy(lines, title="从板子上切一刀：平面里各处的电流", xlabel="位置 mm（走线在 24 mm 处的正上方）", ylabel="每毫米宽的电流，总数是 1",
           w=640, h=310, ylim=(0, 0.24), xname="{} mm", yname="{}")
    names = [k for k in d["cut"] if k != "1 MHz"]
    return [a], ["位置 mm", *names], [[str(j), *(f"{d['cut'][k][j]:.3f}" for k in names)] for j in range(0, 31, 3)]


def emit(d):
    steps = [(30, 40), (88, 40), (88, 43.5), (216, 43.5), (216, 46), (960, 46), (960, 54), (1040, 54)]
    out, cells = [], []
    for p, title in ((d["pairs"][0], "FPGA 推，SCK {:g} MHz"), (d["pairs"][-1], "我们自己的芯片推，SCK {:g} MHz")):
        odd = [r for r in p["rows"] if round(r[0] / 1e6 / p["mhz"]) % 2]                 # 偶数的谐波小得多，不画
        f = [r[0] / 1e6 for r in odd]
        out.append(xy([("完整的平面", f, [r[2] for r in odd], {"color": 1, "only_dots": True}),
                       ("切了缝", f, [r[3] for r in odd], {"color": 2, "only_dots": True}),
                       ("限值", [x for x, _ in steps], [y for _, y in steps], {"color": 3})],
                      title=title.format(p["mhz"]), xlabel="频率 MHz", ylabel="3 m 外的电场 dBµV/m", w=354, h=330,
                      xlim=(0, 1040), ylim=(-20, 60), xticks=[0, 200, 400, 600, 800, 1000], xname="{} MHz", yname="{} dBµV/m"))
        loud = max(range(len(odd)), key=lambda k: odd[k][2] - odd[k][4])                 # 表里四个挑一个，最吵的那个一定在
        cells += [[p["who"], f"{r[0] / 1e6:g}", f"{r[2]:.0f}", f"{r[3]:.0f}", f"{r[4]:g}"] for r in odd[loud % 4::4]]
    return out, ["谁在推", "MHz", "完整", "切了缝", "限值"], cells


def xtalk(d):
    out, rows = [], []
    for key, title in (("near", "近端"), ("far", "远端")):
        lines = [(name, clock(len(v[key]), 5e-12), [100 * x for x in v[key]], {"color": f"q{k + 3}"})
                 for k, (name, v) in enumerate(d.items())]
        above = [(0.44, 100 * max(v["near"]) + 1.1, name[4:], "middle") for name, v in d.items() if "0.10" not in name]
        beside = [(0.68, -1.0, "0.10 mm"), (0.68, -2.4, "0.21 mm"), (0.68, -3.8, "0.40 mm 以上")]
        out.append(xy(lines, title=f"安静的那根线，{title}看见的", xlabel="时间 ns", ylabel="占信号的 %", w=354, h=310,
                      xlim=(0, 1.8), ylim=(-6, 18), xname="{} ns", yname="{} %", legend=False,
                      notes=above if key == "near" else beside))
    for name, v in d.items():
        rows.append([name, *v["row"]])
    return out, ["平面", "近端", "远端"], rows


def decap(d):
    pick = list(d["sets"].items())
    lines = [(name, fs, zs, {"color": c}) for (name, (fs, zs)), c in ((pick[0], 4), (pick[1], 1), (pick[2], 2), (pick[4], 5))]
    a = xy(lines, title="从芯片往外看，电源的阻抗", xlabel="频率 Hz", ylabel="Ω", w=720, h=350, xlog=True, ylog=True,
           xlim=(1e5, 1e9), ylim=(1e-3, 10), hlines=[(d["target"], "目标")], xname="{} Hz", yname="{} Ω")
    at = [next(k for k, f in enumerate(pick[0][1][0]) if f >= x * 0.999) for x in (1e6, 1e7, 1e8)]
    return [a], ["配法", "1 MHz Ω", "10 MHz Ω", "100 MHz Ω"], [[n, *(f"{v[1][k]:.3f}" for k in at)] for n, v in pick]


def eye(d):
    per, out = d["per"], []
    for mm, k, title in (("50", 0, "50 mm"), ("1200", 0, "1200 mm"), ("1200", 1, "1200 mm，加预加重")):
        wave, w, h = d["waves"][mm][k], 232, 210
        x, y = (lambda i: 10 + (w - 20) * i / (2 * per)), (lambda v: 122 - 78 * v)
        path = "".join("M" + " L".join(f"{x(i):.0f},{y(wave[s + i]):.0f}" for i in range(0, 2 * per + 1, 4))
                       for s in range(per // 4, len(wave) - 2 * per, 2 * per))
        out.append(f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 {w} {h}" width="{w}" height="{h}" role="img" aria-label="眼图：{title}">'
                   f'<text class="c-title" x="6" y="17">{title}</text>'
                   + "".join(f'<line class="c-grid" x1="10" y1="{y(v):.0f}" x2="{w - 10}" y2="{y(v):.0f}"/>' for v in (-1, 0, 1))
                   + f'<path class="c-line c-s1" style="stroke-width:1;stroke-opacity:.45" d="{path}"/></svg>')
    return out, ["线长 mm", "眼睛张开", "加预加重以后"], [[f"{r[0]:g}", f"{r[2][0]:+.2f}", f"{r[3][0]:+.2f}"] for r in d["rows"]]


# 名字: (命令, 画图的函数)
PLOTS = {"edge": ("edge.py", edge), "bounce": ("bounce.py", bounce), "term": ("term.py", term), "sck": ("sck.py", sck),
         "z0": ("z0.py", z0), "cut": ("ground.py", cut), "emit": ("emit.py", emit), "xtalk": ("xtalk.py", xtalk),
         "decap": ("decap.py", decap), "eye": ("eye.py", eye)}


def main(argv):
    if not argv or argv[0] not in PLOTS:
        print(__doc__ + "\n可以画的：" + " ".join(PLOTS))
        return 0
    command, draw = PLOTS[argv[0]]
    r = subprocess.run([sys.executable, "-B", command, "--json", *argv[1:]], cwd=HERE, stdout=subprocess.PIPE,
                       universal_newlines=True)
    if r.returncode:
        return r.returncode
    (HERE / "build").mkdir(exist_ok=True)
    page(str(HERE / "build" / f"plot_{argv[0]}.html"), draw(json.loads(r.stdout.splitlines()[-1]))[0])
    print(f"曲线画在 build/plot_{argv[0]}.html，用浏览器打开")
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))

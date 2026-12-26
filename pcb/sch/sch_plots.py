"""把实验结果画成曲线，存成能用浏览器打开的网页。书里的数据图也是这些函数画的。

    make plot-startup           画 build/plot_startup.html
    python3 sch_plots.py        有哪些可以画

每一项是：要运行的命令（都带 --json），和画图的函数。函数拿到数据，返回 (几张 SVG, 表头, 表格行)。
"""
import json
import subprocess
import sys

from show import HERE

ROOT = HERE.parents[1]
sys.path[:0] = [str(ROOT / "asic" / "spice"), str(ROOT / "tools" / "book")]
from chart import col_chart, group_col  # noqa: E402  画线、画柱的工具，全书共用
from xyplot import page, xy  # noqa: E402

del sys.path[:2]


def grow(d):
    svg = col_chart([len(s["bad"]) for s in d], [str(k) for k in range(len(d))], title="检查单上还有几条不满足", xlabel="第几步", unit=" 条", pw=560, h=230, vmax=12)
    return [svg], ["第几步", "放上去的是", "桌上几个器件", "还缺几条"], [[str(k), s["name"], str(s["parts"]), str(len(s["bad"]))] for k, s in enumerate(d)]


def carry(d):
    names = [f"{r[1]}" for r in d["rows"]]
    svg = group_col(names, [("封面上写的", [r[2] for r in d["rows"]]), ("25 °C 的屋子里", [r[3] for r in d["rows"]]), ("40 °C 的屋子里", [r[4] for r in d["rows"]])],
                    title="从 5 V 变成 3.3 V，实际能送多少毫安", unit=" mA", xlabel="封装", pw=560, h=290, ref=(d["need"], f"板子要 {d['need']:.0f}"), digits=0)
    return [svg], ["稳压器", "封装", "封面上 mA", "25 °C", "40 °C"], [[r[0], r[1], f"{r[2]:.0f}", f"{r[3]:.0f}", f"{r[4]:.0f}"] for r in d["rows"]]


def startup(d):
    out = []
    for k, v in enumerate(d):
        t = [r[0] for r in v["rows"]]
        begin = next(r[0] for r in v["rows"] if r[3] >= 0.05)
        end = v["end"]
        lines = [("1.2 V", t, [r[1] for r in v["rows"]], {"color": 1}), ("芯片的 3.3 V", t, [r[3] for r in v["rows"]], {"color": 2})]
        if k == 0:
            lines += [("每毫秒 10 V", [begin, begin + 0.33], [0, 3.3], {"color": "ink2", "dash": True}),
                      ("每毫秒 0.6 V", [begin, end], [0, 0.6 * (end - begin)], {"color": "ink3", "dash": True})]
        out.append(xy(lines, title=v["name"], xlabel="插上以后 ms", ylabel="V", w=720 if k == 0 else 236, h=300 if k == 0 else 230, xlim=(0, end), ylim=(0, 3.6),
                      xname="{} ms", yname="{} V", legend=k == 0))
    return out, ["接法", "手册要的", "是不是"], [[v["name"], t, "对" if g else "不对"] for v in d for g, t in v["judge"]]


def cap(d):
    lines = [(n, [r[0] for r in rows], [r[1] for r in rows], {"color": c}) for (n, rows), c in zip(d["rows"].items(), (2, 1, 3))]
    a = xy(lines, title="芯片忽然多要 50 mA：引脚上的 1.2 V 偏了多少", xlabel="过了多久 ns", ylabel="mV", w=720, h=310, xlog=True, xlim=(0.1, 50000), ylim=(-90, 60),
           hlines=[(-60, "只许这么多")], xname="{} ns", yname="{} mV")
    return [a], ["接法", "头 1.5 ns 跌多少 mV", "到 0.2 µs", "以后"], [[n, *(f"{x:.0f}" for x in w)] for n, w in d["worst"].items()]


def first(d):
    s = [r[0] for r in d]
    a = xy([("FPGA 去读 flash", s, [r[1] for r in d], {"color": 1, "dots": True}), ("flash 醒了", s, [r[2] for r in d], {"color": 2, "dots": True})],
           title="只有一个上拉电阻：谁先谁后，要看 3.3 V 升得多快", xlabel="3.3 V 每毫秒升几伏（手册允许 0.6 – 10）", ylabel="ms", w=720, h=310, xlog=True,
           xlim=(0.55, 11), ylim=(0, 5), xticks=[0.6, 1, 2, 5, 10], vlines=[(1.55, "")], notes=[(1.45, 0.45, "去早了，灯不亮", "end"), (1.68, 0.45, "来得及")],
           xname="每毫秒 {} V", yname="{} ms")
    return [a], ["每毫秒升 V", "去读 flash ms", "flash 醒 ms", "只有上拉", "有复位芯片"], [[f"{r[0]:g}", f"{r[1]:.2f}", f"{r[2]:.2f}", "亮" if r[3] else "暗", "亮" if r[5] else "暗"] for r in d]


def dac(d):
    names = ["00", "01", "10", "11"]
    svg = group_col(names, [(f"{pad:g} Ω", v) for _, pad, v in d["drivers"]], title="同样的 390 和 820 Ω，换不同的脚来推", unit=" V", xlabel="送出去的两位；图例是脚自己的电阻",
                    pw=600, h=290, ref=(0.7, "白 0.7 V"), digits=2)
    return [svg], ["谁在推", "脚自己 Ω", *names], [[n, f"{pad:g}", *(f"{x:.3f}" for x in v)] for n, pad, v in d["drivers"]]


def shifter(d):
    t = [r[0] for r in d["rows"]]
    a = xy([("键盘一侧", t, [r[1] for r in d["rows"]], {"color": 2}), ("芯片的引脚", t, [r[2] for r in d["rows"]], {"color": 1})],
           title="一只晶体管，两个方向", xlabel="µs", ylabel="V", w=720, h=310, xlim=(0, 140), ylim=(0, 5.9), hlines=[(3.6, "芯片的极限")],
           spans=[(20, 50, 5.35, "键盘拉低"), (80, 110, 5.35, "芯片拉低")], xname="{} µs", yname="{} V")
    return [a], ["", "键盘一侧 V", "芯片引脚 V"], [[n, f"{x:.2f}", f"{y:.2f}"] for n, x, y, _ in d["spots"]]


PLOTS = {"grow": ("rules.py --grow", grow), "carry": ("budget.py --carry 1", carry), "startup": ("startup.py --all 1", startup), "cap": ("cap.py", cap),
         "first": ("first.py --table 1", first), "dac": ("dac.py", dac), "shifter": ("shifter.py", shifter)}


def main(args):
    if not args or args[0] not in PLOTS:
        print("可以画的：" + " ".join(PLOTS))
        return 0 if not args else 1
    command, draw = PLOTS[args[0]]
    p = subprocess.run([sys.executable, "-B", *command.split(), "--json"], cwd=HERE, stdout=subprocess.PIPE)
    text = p.stdout.decode("utf-8").strip().splitlines()[-1]
    if p.returncode or text[0] not in "[{":
        print(text)
        return p.returncode
    svgs, head, rows = draw(json.loads(text))
    out = HERE / "build" / f"plot_{args[0]}.html"
    out.parent.mkdir(exist_ok=True)
    page(str(out), svgs)
    print(f"画好了：build/{out.name}，用浏览器打开")
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))

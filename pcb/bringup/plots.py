"""把实验结果画成曲线，存成能用浏览器打开的网页。书里的数据图也是这些函数画的。

    make plot-oven              画 build/plot_oven.html
    python3 plots.py            有哪些可以画

每一项是：要运行的命令（都带 --json），和画图的函数。函数拿到数据，返回 (几张 SVG, 表头, 表格行)。
"""
import json
import subprocess
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[1]
sys.path[:0] = [str(ROOT / "asic" / "spice"), str(ROOT / "tools" / "book")]
from chart import hbar_chart  # noqa: E402  画线、画柱的工具，全书共用
from xyplot import page, xy  # noqa: E402

del sys.path[:2]


def oven(d):
    t = [r[0] for r in d["rows"]]
    tops = [max(r[2][k] for r in d["rows"]) for k in range(len(d["names"]))]
    cold, hot = tops.index(min(tops)), tops.index(max(tops))
    melt = d["melt"]
    wet = [r[0] for r in d["rows"] if r[2][cold] > melt]
    lines = [("炉子里的空气", t, [r[1] for r in d["rows"]], {"color": "ink3", "dash": True}), ("板上最凉的一处", t, [r[2][cold] for r in d["rows"]], {"color": 1}),
             ("板上最热的一处", t, [r[2][hot] for r in d["rows"]], {"color": 2})]
    a = xy(lines, title="一块板进炉子：空气先热，板子在后面追", xlabel="秒", ylabel="°C", w=760, h=350, xlim=(0, t[-1]), ylim=(0, 270),
           hlines=[(melt, f"{melt:.0f} °C 锡熔化"), (245, "245 °C 灯的上限")], spans=[(wet[0], wet[-1], 262, f"液态 {len(wet) * 2} 秒")] if wet else [], xname="{} 秒", yname="{} °C")
    return [a], ["哪里", "最高 °C", "液态几秒", "每秒升 °C", "每秒降 °C"], [[g[0], f"{g[1]:.0f}", str(g[2]), f"{g[3]:.1f}", f"{g[4]:.1f}"] for g in d["judge"]]


def probe(d):
    out = []
    for (name, ind, hi, _, _), wave in zip(d["rows"], d["waves"]):
        t = [r[0] for r in wave]
        out.append(xy([("本来的信号", t, [r[1] for r in wave], {"color": "ink3", "dash": True}), ("屏幕上看到的", t, [r[2] for r in wave], {"color": 2})],
                      title=f"{name}（{ind * 1e9:.0f} nH）", xlabel="ns", ylabel="V", w=370, h=260, xlim=(0, 40), ylim=(0, 6), xname="{} ns", yname="{} V"))
    return out, ["地接在哪里", "电感 nH", "最高 V", "跌回到 V", "铃声 MHz"], [[n, f"{i * 1e9:.0f}", f"{hi:.2f}", f"{lo:.2f}", f"{f / 1e6:.0f}"] for n, i, hi, lo, f in d["rows"]]


def halve(d):
    a = hbar_chart([(n, round(m, 1)) for n, m, *_ in d["ways"]], title=f"查出一处毛病平均要量几次（{d['seen']} 种毛病都试一遍）", unit=" 次", w=620)
    return [a], ["量法", "平均几次", "最多几次"], [[n, f"{m:.1f}", str(top)] for n, m, top, _ in d["ways"]]


def who(d):
    rows = [("步骤表", d["table"])] + [(f"{w}：{t}" if t else w, n) for w, t, n in d["rows"] if n] + [("谁也没有发现", d["none"])]
    a = hbar_chart(rows, title=f"{d['all']} 种毛病，是谁先发现的", unit=" 种", w=700, bar=15, gap=9)
    return [a], ["谁", "多少种"], [[n, str(v)] for n, v in rows]


def cost(d):
    rows = [(name if name != "*" else "别的", money) for money, name in d["dear"]]
    rest = d["cost"]["5"][3] - sum(m for _, m in rows)
    rows = [(n, round(m, 1)) for n, m in rows] + [(f"另外 {d['kinds'] - len(rows)} 种", round(rest, 1))]
    a = hbar_chart(rows, title="五块板的零件，钱花在哪里（美元）", unit="", w=600, bar=15, gap=9, label_w=168)
    return [a], ["零件", "美元"], [[n, f"{v:.1f}"] for n, v in rows]


PLOTS = {"oven": ("oven.py", oven), "probe": ("probe.py", probe), "halve": ("halve.py", halve), "who": ("who.py", who), "cost": ("order.py", cost)}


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
    svgs, _, _ = draw(json.loads(text))
    out = HERE / "build" / f"plot_{args[0]}.html"
    out.parent.mkdir(exist_ok=True)
    page(str(out), svgs)
    print(f"画好了：build/{out.name}，用浏览器打开")
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))

"""几个实验共用的杂事：读命令行选项，排表格，把数写成表上看到的样子。"""
import json
import re
import sys


def given(name, default=""):
    """命令行里“--名字 值”的那个值，大小写都行。"""
    args = [a.lower() for a in sys.argv]
    key = "--" + name.lower()
    return sys.argv[args.index(key) + 1] if key in args else default


def option(name, default):
    """同上，是一个数。"""
    return float(given(name) or default)


def short(x):
    """网页用五位有效数字就够。"""
    if isinstance(x, float):
        return float(f"{x:.5g}")
    if isinstance(x, dict):
        return {str(k): short(v) for k, v in x.items()}
    return [short(v) for v in x] if isinstance(x, (list, tuple)) else x


def answer(obj):
    """写了 --json 就只打印数据，给画图的程序和网页用。"""
    if "--json" in sys.argv:
        print(json.dumps(short(obj), ensure_ascii=False, separators=(",", ":")))
    return "--json" in sys.argv


def wide(s):
    """在等宽字体里占几格：汉字占两格。"""
    return sum(2 if ord(c) > 0x2e80 else 1 for c in s)


def table(head, rows, left=(0,), indent="  "):
    """打印一张表：left 里的列左对齐，其余右对齐。"""
    cells = [[str(c) for c in r] for r in [head, *rows]]
    size = [max(wide(r[k]) for r in cells) for k in range(len(head))]
    for r in cells:
        pad = [" " * (w - wide(c)) for c, w in zip(r, size)]
        print((indent + "   ".join(c + p if k in left else p + c for k, (c, p) in enumerate(zip(r, pad)))).rstrip())


def ohms(r):
    """电阻挡上看到的样子；OL 是超量程。"""
    if r is None:
        return "OL"
    size, unit = (1e6, "MΩ") if r >= 999500 else (1e3, "kΩ") if r >= 999.5 else (1.0, "Ω")
    x = r / size
    return f"{x:.{2 if x < 10 else 1 if x < 100 else 0}f} {unit}" if size > 1 else f"{x:.1f} Ω"


def volts(v):
    return f"{v if abs(v) > 5e-4 else 0:.3f} V"


def amps(i):
    return f"{1000 * i:.1f} mA"


def order(name):
    """R2 排在 R10 前面。"""
    return [(0, int(t), "") if t.isdigit() else (1, 0, t) for t in re.findall(r"\d+|\D+", name)]

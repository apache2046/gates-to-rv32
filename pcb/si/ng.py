"""把一份网表交给 ngspice，取回曲线。机器上没有 ngspice，run() 返回 None，比较就跳过。"""
import shutil
import subprocess
import tempfile
from pathlib import Path

MISSING = "SKIP  没有找到 ngspice，不做这个比较（装法见“模拟电路仿真”那一章）"


def run(deck, analysis, probes):
    """deck 是元件的列表，analysis 是一条分析命令，probes 是要的量。
    返回一张表：每行第一个数是时间或频率，后面依次是各个量。"""
    exe = shutil.which("ngspice")
    if not exe:
        return None
    text = "\n".join(["* si", *deck, ".control", "set wr_singlescale", analysis,
                      "wrdata out.txt " + " ".join(probes), "quit", ".endc", ".end", ""])
    with tempfile.TemporaryDirectory() as d:
        Path(d, "t.sp").write_text(text, encoding="utf-8")
        p = subprocess.run([exe, "-b", "t.sp"], cwd=d, stdin=subprocess.DEVNULL,
                           stdout=subprocess.PIPE, stderr=subprocess.STDOUT)
        out, said = Path(d, "out.txt"), p.stdout.decode(errors="replace")
        if "aborted" in said:                         # 算到一半停下来，它照样返回 0，还把前半段写出来
            why = next((t for t in said.splitlines() if "too small" in t), "")
            raise SystemExit(f"ngspice 没有算完，步长再小一点试试。{why}")
        if not out.exists():
            raise SystemExit(said[-1500:])
        return [[float(x) for x in row.split()] for row in out.read_text().splitlines()]


def at(rows, t, col=1):
    """曲线在 t 时刻的值，两点之间按直线算。"""
    lo, hi = 0, len(rows) - 1
    while hi - lo > 1:
        mid = (lo + hi) // 2
        lo, hi = (mid, hi) if rows[mid][0] <= t else (lo, mid)
    (x0, y0), (x1, y1) = (rows[lo][0], rows[lo][col]), (rows[hi][0], rows[hi][col])
    return y0 + (y1 - y0) * (t - x0) / (x1 - x0)

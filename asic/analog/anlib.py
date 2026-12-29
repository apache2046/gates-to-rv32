"""这个目录里各个脚本共用的几样东西：拼一份网表，运行 ngspice，把数取回来。写法和 asic/spice/spicelib.py 一样，只是换了一套模型。

    from anlib import deck, run
    text = deck('.include "ldo.spice"', "x1 out vdd ref ldo", control=["op", "print v(out)"])
    r = run(text, "ldo_op")
    r.meas["out"]           meas、print 的结果（伏、安、秒）；没量到的不在里面
    r.rows("ROW")           .control 里用 echo "ROW …" 打印的行，已经拆成数
    r.data("ldo.txt")       wrdata 写出来的几列数：[横坐标, 值1, 值2 …]

ngspice 在本目录里运行，所以会读到这里的 .spiceinit。生成的网表留在 build/<名字>.sp，可以打开看，也可以自己再跑一遍。
"""
from __future__ import annotations

import os
import re
import shutil
import subprocess
import sys
from concurrent.futures import ThreadPoolExecutor
from dataclasses import dataclass, field
from pathlib import Path

HERE = Path(__file__).resolve().parent
MODELS = HERE.parents[1] / ".tools" / "pdk" / "sky130_spice"
B = HERE / "build"
NUM = r"[-+]?\d+(?:\.\d+)?(?:[eE][-+]?\d+)?"
BAD = r"^Error|fatal|unknown (subckt|model)|could not find|singular|Timestep too small|aborted"


@dataclass
class Result:
    out: str
    meas: dict[str, float] = field(default_factory=dict)

    def rows(self, tag: str) -> list[list[float]]:
        return [[float(x) for x in re.findall(NUM, line[len(tag):])] for line in self.out.splitlines() if line.startswith(tag + " ")]

    @staticmethod
    def data(name: str) -> list[list[float]]:
        """wrdata 的文件：每个向量占两列（横坐标、值），按列返回。"""
        lines = [[float(x) for x in t.split()] for t in (B / name).read_text().splitlines() if t.strip()]
        cols = list(zip(*lines))
        return [list(cols[0])] + [list(c) for c in cols[1::2]]


def deck(*lines: str, control: list[str] = (), corner: str = "tt", temp: float = 25, title: str = "") -> str:
    """一份完整的网表：模型、温度，然后是调用者的元件和 .control 里的命令。corner：tt ss ff sf fs，hh / ll 是电阻电容偏大 / 偏小，mm 带随机失配。"""
    head = [f"* {title or '由脚本生成'}", f'.include "../../.tools/pdk/sky130_spice/analog_{corner}.spice"', f".temp {temp:g}"]
    ctl = [".control", *control, ".endc"] if control else []
    return "\n".join([*head, *lines, *ctl, ".end", ""])


def ngspice() -> str:
    """PATH 里没有的话，再看看 Homebrew 的两个老地方。"""
    found = shutil.which("ngspice") or next((p for p in ("/opt/homebrew/bin/ngspice", "/usr/local/bin/ngspice") if Path(p).exists()), None)
    return found or sys.exit("没有找到 ngspice：macOS 运行 brew install ngspice，Ubuntu 运行 sudo apt install ngspice")


def need_models() -> None:
    if not (MODELS / "analog_tt.spice").exists():
        sys.exit("没有找到模拟器件的模型。在课程根目录运行（装过旧版的也要再运行一次，会补上缺的 2 MB）：python3 tools/setup.py --spice")
    if not (MODELS / "resistors_fixed.spice").exists():
        sys.exit("装着的模型是旧版：ngspice 会读丢一种电阻的温度系数，新版补了回来（原因见 restemp.py）。在课程根目录再运行一次，不用重新下载：python3 tools/setup.py --spice")


def run(text: str, name: str, timeout: int = 900, may_miss: bool = False) -> Result:
    """may_miss=True：允许 meas 量不到（故意弄坏的电路，有些事本来就不会发生）。"""
    need_models()
    B.mkdir(exist_ok=True)
    f = B / f"{name}.sp"
    f.write_text(text, encoding="utf-8")
    p = subprocess.run([ngspice(), "-b", str(f.relative_to(HERE))], cwd=HERE, stdout=subprocess.PIPE, stderr=subprocess.STDOUT, timeout=timeout)
    out = p.stdout.decode("utf-8", "replace")
    bad = [t for t in out.splitlines() if re.search(BAD, t, re.I) and not (may_miss and "Error: measure" in t)]
    if p.returncode or bad:
        sys.exit(f"ngspice 出错（{f.relative_to(HERE)}，返回 {p.returncode}）：\n" + "\n".join(bad[:8] or out.splitlines()[-12:]))
    return Result(out, {m[1]: float(m[2]) for m in re.finditer(rf"^([\w()#]+)\s+=\s+({NUM})", out, re.M)})


def parallel(fn, items) -> list:
    """几份网表同时跑（每份是单独的 ngspice 进程）；默认四份，环境变量 JOBS 可以改。"""
    with ThreadPoolExecutor(int(os.environ.get("JOBS") or 4)) as pool:
        return list(pool.map(fn, items))


def at(xs: list[float], ys: list[float], x: float) -> float:
    """曲线在 x 处的值，两点之间按直线算；xs 由小到大。"""
    k = next((k for k in range(1, len(xs)) if xs[k] >= x), len(xs) - 1)
    a, b = xs[k - 1], xs[k]
    return ys[k - 1] + (ys[k] - ys[k - 1]) * (x - a) / (b - a) if b != a else ys[k]


def slim(*cols: list[float], n: int = 600) -> list[list[float]]:
    """画图用：每条曲线最多留 n 个点，每个数留 5 位。"""
    k = -(-len(cols[0]) // n)
    return [[float(f"{x:.5g}") for x in c[::k]] for c in cols]


def crossings(t: list[float], v: list[float], level: float, up: bool = True) -> list[float]:
    """曲线向上（或向下）穿过 level 的各个时刻。"""
    out = []
    for k in range(1, len(t)):
        if (v[k - 1] < level <= v[k]) if up else (v[k - 1] > level >= v[k]):
            out.append(t[k - 1] + (level - v[k - 1]) / (v[k] - v[k - 1]) * (t[k] - t[k - 1]))
    return out

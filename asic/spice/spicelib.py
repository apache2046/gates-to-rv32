"""这个目录里各个脚本共用的几样东西：拼一份网表、运行 ngspice、把数取回来，以及从 Liberty 文件里查表。

    from spicelib import deck, run, table, VDD
    text = deck("vin a 0 0", "x1 0 vdd a vdd y 0 sky130_fd_sc_hd__inv_1", control=["dc vin 0 1.8 0.01", "wrdata build/vtc.txt v(y)"])
    r = run(text, "vtc")
    r.meas["tphl"]          .measure / meas 的结果（秒、伏、安）；没量到的不在里面
    r.rows("ROW")           脚本里用 echo "ROW …" 打印的行，已经拆成数
    r.data("vtc.txt")       wrdata 写出来的几列数

ngspice 在本目录里运行，所以会读到这里的 .spiceinit。生成的网表留在 build/<名字>.sp，可以打开看，也可以自己再跑一遍。
"""
from __future__ import annotations

import functools
import os
import re
import shutil
import subprocess
import sys
from concurrent.futures import ThreadPoolExecutor
from dataclasses import dataclass, field
from pathlib import Path

import cells

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[1]
PDK = ROOT / ".tools" / "pdk"
B = HERE / "build"
VDD = 1.8
LIB = "sky130_fd_sc_hd__"
LIBFILE = {"tt": "tt_025C_1v80", "ss": "ss_100C_1v60", "ff": "ff_n40C_1v95"}      # 手头有的三个工艺角
NUM = r"[-+]?\d+(?:\.\d+)?(?:[eE][-+]?\d+)?"


@dataclass
class Result:
    out: str
    meas: dict[str, float] = field(default_factory=dict)

    def rows(self, tag: str) -> list[list[float]]:
        return [[float(x) for x in re.findall(NUM, line[len(tag):])] for line in self.out.splitlines() if line.startswith(tag + " ")]

    @staticmethod
    def data(name: str) -> list[list[float]]:
        """wrdata 的文件：每个向量占两列（横坐标、值）。返回 [横坐标, 值1, 值2 …]，按列。"""
        lines = [[float(x) for x in t.split()] for t in (B / name).read_text().splitlines() if t.strip()]
        cols = list(zip(*lines))
        return [list(cols[0])] + [list(c) for c in cols[1::2]]


def deck(*lines: str, control: list[str] = (), corner: str = "tt", temp: float = 25, vdd: float = VDD, title: str = "", supply: bool = True) -> str:
    """一份完整的网表：模型、单元、温度、电源，然后是调用者的元件和 .control 里的命令。"""
    head = [f"* {title or '由脚本生成'}", f'.include "../../.tools/pdk/sky130_spice/models_{corner}.spice"', f'.include "{netlists()}"', f".temp {temp:g}"]
    if supply:
        head.append(f"vdd vdd 0 {vdd:g}")
    ctl = [".control", *control, ".endc"] if control else []
    return "\n".join([*head, *lines, *ctl, ".end", ""])


def ngspice() -> str:
    """PATH 里没有的话，再看看 Homebrew 的两个老地方。"""
    found = shutil.which("ngspice") or next((p for p in ("/opt/homebrew/bin/ngspice", "/usr/local/bin/ngspice") if Path(p).exists()), None)
    return found or sys.exit("没有找到 ngspice：macOS 运行 brew install ngspice，Ubuntu 运行 sudo apt install ngspice")


@functools.lru_cache(None)
def netlists() -> str:
    """第一次用到时生成单元的网表。环境变量 SA=raw 用没处理过 SA、SB 的，RC=none 去掉单元内部的寄生电容。"""
    return cells.write(os.environ.get("SA") or "fix", os.environ.get("RC") or "")


def run(text: str, name: str, timeout: int = 900, may_miss: bool = False) -> Result:
    """may_miss=True：允许 meas 量不到（扫描触发器时，存错的那些点本来就没有输出跳变）。"""
    netlists()
    f = B / f"{name}.sp"
    f.write_text(text, encoding="utf-8")
    p = subprocess.run([ngspice(), "-b", str(f.relative_to(HERE))], cwd=HERE, stdout=subprocess.PIPE, stderr=subprocess.STDOUT, timeout=timeout)
    out = p.stdout.decode("utf-8", "replace")
    bad = [t for t in out.splitlines() if re.search(r"^Error|fatal|unknown (subckt|model)|could not find|singular|Timestep too small|aborted", t, re.I)
           and not (may_miss and "Error: measure" in t)]
    if p.returncode or bad:
        sys.exit(f"ngspice 出错（{f.relative_to(HERE)}，返回 {p.returncode}）：\n" + "\n".join(bad[:8] or out.splitlines()[-12:]))
    meas = {m[1]: float(m[2]) for m in re.finditer(rf"^(\w+)\s+=\s+({NUM})", out, re.M)}
    return Result(out, meas)


def parallel(fn, items) -> list:
    """几份网表同时跑（每份是单独的 ngspice 进程）；默认四份，环境变量 JOBS 可以改。"""
    netlists()
    with ThreadPoolExecutor(int(os.environ.get("JOBS") or 4)) as pool:
        return list(pool.map(fn, items))


# ───────────────────────── Liberty ─────────────────────────
def lib_text(corner: str = "tt") -> str:
    f = PDK / "sky130_fd_sc_hd" / "timing" / f"{LIB}{LIBFILE[corner]}.lib"
    if not f.exists():
        sys.exit("没有找到 Liberty 文件。先在课程根目录运行：python3 tools/setup.py --pdk")
    return f.read_text(encoding="utf-8")


def lib_cell(name: str, corner: str = "tt") -> str:
    """一个单元在 .lib 里的那一段原文。"""
    text = lib_text(corner)
    a = text.index(f'cell ("{LIB}{name}")')
    return text[a:text.index("\n    }\n", a)]


def groups(text: str, kind: str) -> list[str]:
    """text 里所有名为 kind 的组的内容（按大括号配对）。"""
    out = []
    for m in re.finditer(rf'\b{kind}\s*\([^)]*\)\s*\{{', text):
        depth, k = 1, m.end()
        while depth:
            c = text[k]
            depth += (c == "{") - (c == "}")
            k += 1
        out.append(text[m.start():k])
    return out


def attr(text: str, name: str, default: str = "") -> str:
    m = re.search(rf'^\s*{name}\s*:\s*"?([^";]+)"?\s*;', text, re.M)
    return m[1].strip() if m else default


def lut(group: str) -> tuple[list[float], list[float], list[list[float]]]:
    """一张查找表：(index_1, index_2, 值[行][列])。只有 index_1 的一维表，index_2 是空的，值只有一行。"""
    def nums(s):
        return [float(x) for x in s.replace("\\", " ").replace("\n", " ").split(",")]
    idx = {k: nums(v) for k, v in re.findall(r'index_(\d)\s*\("([^"]+)"\)', group)}
    vals = [nums(v) for v in re.findall(r'"([^"]+)"', group[group.index("values"):])]
    return idx.get("1", []), idx.get("2", []), vals


def timing(name: str, pin: str, related: str, corner: str = "tt", kind: str = "") -> str:
    """单元 name 里，输出（或被约束的）引脚 pin 相对 related 的那个 timing 组。"""
    for p in groups(lib_cell(name, corner), "pin"):
        if not p.startswith(f'pin ("{pin}")'):
            continue
        for t in groups(p, "timing"):
            if attr(t, "related_pin") == related and kind in attr(t, "timing_type", "combinational"):
                return t
    raise KeyError(f"{name}: {related} → {pin} {kind}")


def table(name: str, pin: str, related: str, what: str, corner: str = "tt", kind: str = ""):
    """例如 table("inv_1", "Y", "A", "cell_rise")。"""
    return lut(groups(timing(name, pin, related, corner, kind), what)[0])


def lookup(tab, x: float, y: float) -> float:
    """在查找表上做双线性插值，和时序工具的算法一样。"""
    def at(xs, v):
        k = max(0, min(sum(a <= v for a in xs) - 1, len(xs) - 2))
        return k, (v - xs[k]) / (xs[k + 1] - xs[k])
    (i, u), (j, w) = at(tab[0], x), at(tab[1], y)
    t = tab[2]
    return (1 - u) * ((1 - w) * t[i][j] + w * t[i][j + 1]) + u * ((1 - w) * t[i + 1][j] + w * t[i + 1][j + 1])

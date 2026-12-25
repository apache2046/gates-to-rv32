#!/usr/bin/env python3
"""把改造的每一步量一遍，打印成表。

    python3 steps.py cost      加两盏灯，每一步的版本各要改几行、几处
    python3 steps.py           再加上：几个文件、几行、最长的模块、lint 警告、综合出来的触发器和单元数

行数不算空行和只有注释的行。三件现成的零件（uart_rx、fifo、uart_tx）不计入行数，但计入触发器和单元数。
"""
import difflib
import re
import subprocess
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
NAMES = ["第一版", "起名字", "结构体", "generate", "小模块"]


def code(path: Path) -> list[str]:
    """去掉注释和空行之后的代码行。"""
    lines = [re.sub(r"//.*", "", t).rstrip() for t in path.read_text(encoding="utf-8").splitlines()]
    return [t for t in lines if t.strip()]


def files(step: int) -> list[Path]:
    r = subprocess.run(["make", "-s", "files", f"STEP={step}"], cwd=HERE, stdout=subprocess.PIPE, text=True, check=True)
    return [HERE / f for f in r.stdout.split()]


def cost(step: int) -> tuple[int, int]:
    """四路改成六路：要改动或新增几行，分布在几处。"""
    a, b = HERE / f"step{step}/panel.sv", HERE / f"step{step}/panel6.sv"
    if not b.exists():
        return 0, 0                       # 灯数是参数，文件不用动
    ops = [o for o in difflib.SequenceMatcher(None, code(a), code(b), autojunk=False).get_opcodes() if o[0] != "equal"]
    return sum(max(j2 - j1, i2 - i1) for _, i1, i2, j1, j2 in ops), len(ops)


def longest(paths: list[Path]) -> int:
    best = 0
    for p in paths:
        n = None
        for t in code(p):
            if re.match(r"\s*module\b", t):
                n = 0
            if n is not None:
                n += 1
            if re.match(r"\s*endmodule\b", t):
                best, n = max(best, n), None
    return best


def make(target: str, step: int) -> str:
    r = subprocess.run(["make", "-s", target, f"STEP={step}"], cwd=HERE, stdout=subprocess.PIPE, stderr=subprocess.STDOUT)
    return r.stdout.decode("utf-8", "replace")


def pad(s: str, n: int) -> str:
    """按显示宽度补空格：n 为正靠右，为负靠左。汉字占两格。"""
    gap = " " * (abs(n) - sum(2 if ord(c) > 0x2E7F else 1 for c in s))
    return gap + s if n > 0 else s + gap


def main() -> None:
    if sys.argv[1:] == ["cost"]:
        for k, name in enumerate(NAMES):
            lines, places = cost(k)
            print(f"第 {k} 步  {pad(name, -8)}  " + (f"改动 {lines} 行，分布在 {places} 处" if lines else "不用改文件，写 N_LAMP = 6 就行"))
        return
    heads = ["步骤", "文件", "代码行", "最长的模块", "lint 警告", "加两盏灯改几行", "触发器", "单元"]
    widths = [14, 6, 8, 12, 11, 16, 8, 8]
    print("".join(pad(h, w) for h, w in zip(heads, widths)))
    for k, name in enumerate(NAMES):
        fs = files(k)
        lint = len(re.findall(r"^%Warning", make("lint-panel", k), re.M))
        stat = make("synth-panel", k)
        ffs = sum(int(n) for n in re.findall(r"^\s*(\d+)\s+\$_S?DFF\w*_", stat, re.M))
        cells = int(re.search(r"^\s*(\d+) cells", stat, re.M).group(1))
        row = [f"{k} {name}", len(fs), sum(len(code(f)) for f in fs), longest(fs), lint, cost(k)[0], ffs, cells]
        print("".join(pad(str(v), w) for v, w in zip(row, widths)), flush=True)


main()

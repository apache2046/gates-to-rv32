#!/usr/bin/env python3
"""这个目录的自检（make check 调用）：不用版图工具的全部内容，加上每样检查“要能失败”的那一半。"""
import re
import subprocess
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
PY = [sys.executable, "-B"]
bad = 0


def run(what: str, cmd: list[str], want: str, ok: bool = True) -> None:
    """ok=False：这条命令应当失败，并且说出 want。"""
    global bad
    r = subprocess.run([*PY, *cmd], cwd=HERE, stdin=subprocess.DEVNULL, stdout=subprocess.PIPE, stderr=subprocess.STDOUT, text=True, errors="replace")
    good = (r.returncode == 0) == ok and re.search(want, r.stdout) is not None
    bad += not good
    print(f"{'PASS' if good else 'FAIL'}  {what}" + ("" if good else f"：返回 {r.returncode}\n" + r.stdout.strip()[-600:]), flush=True)


run("小布局程序：每种起点搜索以后都更短，摆法合法", ["small.py", "--moves", "20000"], r"PASS  摆法合法")
run("用来比的几份网表，功能都对", ["circuits.py"], r"PASS  decoder")
run("寄存器堆：992 对存储门接法相同", ["rf_check.py", "pairs"], "^PASS")
for bug, say in (("swap", "x9 的第 3 位"), ("loop", "x9 的第 3 位")):
    run(f"故意弄坏（{bug}），查接法能发现", ["rf_check.py", "pairs", "--bug", bug], say, ok=False)
for w in ("low", "high"):
    run(f"证明和 RTL 一样（{w}）", ["rf_check.py", "formal", "--write", w], "PASS  归纳法成立")
for bug in ("select", "strobe"):
    run(f"故意弄坏（{bug}），证明不通过", ["rf_check.py", "formal", "--bug", bug], "FAIL  找到反例", ok=False)
run("仿真 4000 个周期", ["rf_check.py", "sim", "--cycles", "4000"], "PASS")
run("故意弄坏（loop），仿真能发现", ["rf_check.py", "sim", "--cycles", "1000", "--bug", "loop"], r"FAIL .* \d+ 处不同", ok=False)
run("写成 RTL 的两种，综合以后也和 RTL 一样：证明、仿真", ["rf_check.py", "rtl", "--cycles", "2000"], r"aoi[\s\S]*归纳法成立[\s\S]*ord[\s\S]*归纳法成立")
run("故意弄坏（swap），这两种也能发现", ["rf_check.py", "rtl", "--cycles", "200", "--bug", "swap"], "FAIL  2 对存储门的接法不对", ok=False)
run("网页部件和 Python 算的线长一样", ["widget_check.py"], r"(?m)^PASS|没有 Node")
for e in ("legal", "order", "array", "faster", "port"):
    run(f"练习 {e}：骨架不能过", ["grader.py", e, "ex"], "^FAIL", ok=False)
if (HERE / "rec").exists() and (HERE / "runs.py").exists():
    run("录下来的结果和现在的源文件对得上", ["runs.py", "check"], "PASS")
print("CHECK PASS：asic/hand/place" if not bad else f"FAIL  {bad} 项不对")
sys.exit(bool(bad))

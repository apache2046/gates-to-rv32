"""运行一份 ngspice 网表，把结果取回来。

    r = run("名字", [元件…], [.control 里的命令…])
    r["data"]["a.txt"]      wrdata 写出来的几列数：[横坐标, 值1, 值2 …]
    r["meas"]["tphl"]       meas、print 量到的数

生成的网表留在 build/名字.sp，可以打开看；想自己再跑一遍：cd build，然后 ngspice -b 名字.sp。
"""
from __future__ import annotations

import re
import shutil
import subprocess
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[1]
B = HERE / "build"
SKY130 = ROOT / ".tools" / "pdk" / "sky130_spice" / "models_tt.spice"
NUM = r"[-+]?\d+(?:\.\d+)?(?:[eE][-+]?\d+)?"
INIT = "set ngbehavior=hsa\nset skywaterpdk\nset ng_nomodcheck\nset num_threads=1\noption noinit\noption klu\n"       # 和 asic/spice/.spiceinit 相同


def program() -> str | None:
    return shutil.which("ngspice") or next((p for p in ("/opt/homebrew/bin/ngspice", "/usr/local/bin/ngspice") if Path(p).exists()), None)


def sky130() -> str:
    """SKY130 晶体管模型的 .include 一行。"""
    if not SKY130.exists():
        sys.exit("没有找到 SKY130 的晶体管模型。先在课程根目录运行：python3 tools/setup.py --spice")
    return f'.include "{SKY130}"'


def run(name: str, lines: list[str], control: list[str]) -> dict:
    exe = program() or sys.exit("没有找到 ngspice：macOS 运行 brew install ngspice，Ubuntu 运行 sudo apt install ngspice")
    B.mkdir(exist_ok=True)
    (B / ".spiceinit").write_text(INIT, encoding="utf-8")
    (B / f"{name}.sp").write_text("\n".join([f"* {name}", *lines, ".control", *control, ".endc", ".end", ""]), encoding="utf-8")
    files = [B / f for f in re.findall(r"^\s*wrdata\s+(\S+)", "\n".join(control), re.M)]
    for f in files:
        f.unlink(missing_ok=True)
    p = subprocess.run([exe, "-b", f"{name}.sp"], cwd=B, stdout=subprocess.PIPE, stderr=subprocess.STDOUT, timeout=600)
    out = p.stdout.decode("utf-8", "replace")
    (B / f"{name}.log").write_text(out, encoding="utf-8")
    bad = [t for t in out.splitlines() if re.search(r"^Error|fatal|unknown (subckt|model)|could not find|singular|Timestep too small|aborted", t, re.I)]
    if p.returncode or bad or not all(f.exists() for f in files):
        sys.exit(f"ngspice 出错（build/{name}.sp，返回 {p.returncode}）：\n" + "\n".join(bad[:8] or out.splitlines()[-12:]))
    data = {}
    for f in files:
        cols = list(zip(*[[float(x) for x in t.split()] for t in f.read_text().splitlines() if t.strip()]))
        data[f.name] = [list(cols[0])] + [list(c) for c in cols[1::2]]
    return {"out": out, "data": data, "meas": {m[1]: float(m[2]) for m in re.finditer(rf"^(\w+)\s+=\s+({NUM})", out, re.M)}}

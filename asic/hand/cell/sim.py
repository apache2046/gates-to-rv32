"""运行 ngspice：拼网表，运行，把量到的数取回来。模型和 asic/spice 用的是同一份（python3 tools/setup.py --spice）。

    r = run("名字", 网表的各行, .control 里的各行, corner="tt")
    r["tpd"]            meas 的结果，单位照 SPICE（秒、伏、安）；没量到的不在里面
    r.rows("ROW")       echo "ROW …" 打印的行，已经拆成数

五个工艺角：tt ss ff 是库里也有的三个；sf、fs 是一种管子快、另一种慢，靠两种管子互相较劲的电路要看这两个。
"""
from __future__ import annotations

import os
import re
import shutil
import subprocess
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[2]
MODELS = ROOT / ".tools" / "pdk" / "sky130_spice"
WORK = HERE / "build" / "spice"
CORNER = {"tt": (1.8, 25), "ss": (1.6, 100), "ff": (1.95, -40), "sf": (1.6, 25), "fs": (1.6, 25)}        # 电压、温度。sf、fs 库里没有，取低电压：两种管子较劲时，低电压最难
NUM = r"[-+]?\d+(?:\.\d+)?(?:[eE][-+]?\d+)?"


class Result(dict):
    text = ""

    def rows(self, tag: str) -> list[list[float]]:
        return [[float(x) for x in re.findall(NUM, t[len(tag):])] for t in self.text.splitlines() if t.startswith(tag + " ")]


def ngspice() -> str:
    got = shutil.which("ngspice") or next((p for p in ("/opt/homebrew/bin/ngspice", "/usr/local/bin/ngspice") if Path(p).exists()), None)
    if not got or not MODELS.is_dir():
        sys.exit("要有 ngspice 和 sky130 的晶体管模型：见书里“真实的晶体管：用 SPICE 量一个门”那一章的开头")
    return got


def run(name: str, lines: list[str], control: list[str], corner: str = "tt", vdd: float | None = None, temp: float | None = None, may_miss: bool = True, limit: int = 1800) -> Result:
    v, t = CORNER[corner]
    vdd, temp = vdd or v, t if temp is None else temp
    WORK.mkdir(parents=True, exist_ok=True)
    init = WORK / ".spiceinit"
    if not init.exists():
        init.write_text((ROOT / "asic/spice/.spiceinit").read_text(encoding="utf-8"), encoding="utf-8")
    text = "\n".join([f"* {name}", f'.include "{os.path.relpath(MODELS / f"models_{corner}.spice", WORK)}"', f".temp {temp:g}", f".param vdd={vdd:g}", f"vvdd vdd 0 {vdd:g}",
                      *lines, ".control", *control, ".endc", ".end", ""])
    f = WORK / f"{name}.sp"
    f.write_text(text, encoding="utf-8")
    p = subprocess.run([ngspice(), "-b", f.name], cwd=WORK, stdout=subprocess.PIPE, stderr=subprocess.STDOUT, timeout=limit)
    out = p.stdout.decode("utf-8", "replace")
    bad = [x for x in out.splitlines() if re.search(r"^Error|fatal|unknown (subckt|model)|could not find|singular|Timestep too small|aborted", x, re.I) and not (may_miss and "measure" in x)]
    if p.returncode or bad:
        raise RuntimeError(f"ngspice 出错（{f}）：\n" + "\n".join(bad[:6] or out.splitlines()[-10:]))
    r = Result({m[1]: float(m[2]) for m in re.finditer(rf"^(\w+)\s+=\s+({NUM})", out, re.M)})
    r.text = out
    return r

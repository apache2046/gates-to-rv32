"""运行 ngspice，把结果取回来。用法：

    r = run("xtalk.sp", {"len": 1000, "ka": 4})         换掉 xtalk.sp 里同名的 .param，再运行
    r.meas["vmax"]                                       meas 的结果
    r.wave                                               wrdata 写出来的几列：[时间, 第一个量, 第二个量 …]
    r = text(整份网表的文字, "名字")                       网表由程序拼出来时用这个
"""
from __future__ import annotations

import itertools
import os
import re
import shutil
import subprocess
import sys
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
from types import SimpleNamespace

HERE = Path(__file__).resolve().parent
B = HERE / "build"
NUM = r"[-+]?\d+(?:\.\d+)?(?:[eE][-+]?\d+)?"
_no = itertools.count()


def ngspice() -> str:
    """PATH 里没有的话，再看看 Homebrew 的两个老地方。"""
    found = shutil.which("ngspice") or next((p for p in ("/opt/homebrew/bin/ngspice", "/usr/local/bin/ngspice") if Path(p).exists()), None)
    return found or sys.exit("没有找到 ngspice：macOS 运行 brew install ngspice，Ubuntu 运行 sudo apt install ngspice")


def ready() -> bool:
    """ngspice 和 sky130 的晶体管模型都在不在。"""
    if not (HERE.parents[1] / ".tools" / "pdk" / "sky130_spice" / "models_tt.spice").exists():
        sys.exit("没有找到 sky130 的晶体管模型。先在课程根目录运行：python3 tools/setup_spice.py")
    return bool(ngspice())


def text(deck: str, name: str, waves: str = "") -> SimpleNamespace:
    ready()
    B.mkdir(exist_ok=True)
    tag = f"{name}_{os.getpid()}_{next(_no)}"               # 几份同时跑，各用各的文件
    sp, out = B / f"{tag}.sp", B / f"{tag}.txt"
    sp.write_text(re.sub(r"build/\w+\.txt", f"build/{out.name}", deck), encoding="utf-8")
    p = subprocess.run([ngspice(), "-b", f"build/{sp.name}"], cwd=HERE, stdout=subprocess.PIPE, stderr=subprocess.STDOUT, timeout=900)
    log = p.stdout.decode("utf-8", "replace")
    bad = [t for t in log.splitlines() if re.search(r"^Error|fatal|unknown (subckt|model)|could not find|singular|Timestep too small|aborted", t, re.I) and "measure" not in t]
    if p.returncode or bad:
        sys.exit(f"ngspice 出错（build/{sp.name}）：\n" + "\n".join(bad[:8] or log.splitlines()[-12:]))
    r = SimpleNamespace(log=log, meas={m[1]: float(m[2]) for m in re.finditer(rf"^(\w+)\s+=\s+({NUM})", log, re.M)}, wave=[])
    if out.exists():
        cols = list(zip(*([float(x) for x in t.split()] for t in out.read_text().splitlines() if t.strip())))
        r.wave = [list(cols[0])] + [list(c) for c in cols[1::2]]
        out.unlink()
    (B / f"{name}.sp").write_text(sp.read_text(encoding="utf-8"), encoding="utf-8")     # 留一份给人看
    sp.unlink()
    return r


def run(deck: str, params: dict | None = None) -> SimpleNamespace:
    t = (HERE / deck).read_text(encoding="utf-8")
    for k, v in (params or {}).items():
        t, n = re.subn(rf"^(\.param\b.*?\b{k}=)[^\s;]+", lambda m, v=v: f"{m[1]}{v}", t, count=1, flags=re.M)
        if not n:
            raise KeyError(f"{deck} 里没有 .param {k}")
    return text(t, Path(deck).stem)


def many(fn, items) -> list:
    """几份网表同时跑；默认四份，环境变量 JOBS 可以改。"""
    with ThreadPoolExecutor(int(os.environ.get("JOBS") or 4)) as pool:
        return list(pool.map(fn, items))


def cross(t: list[float], v: list[float], level: float, last: bool = True) -> float | None:
    """v 最后一次（或第一次）穿过 level 的时刻。"""
    hits = [t[k] + (level - v[k]) * (t[k + 1] - t[k]) / (v[k + 1] - v[k]) for k in range(len(t) - 1) if (v[k] - level) * (v[k + 1] - level) < 0]
    return (hits[-1] if last else hits[0]) if hits else None

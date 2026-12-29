"""这个目录里各个脚本共用的几样东西：工艺库装在哪里，工具怎样启动，表格怎样对齐。只用标准库。

    from kit import FULL, path, read, need, pad
    read("libs.tech/magic/sky130A-extract.tech")      原文；装了全套工艺库就读它，没装就读 data/ 里的小样
    need("magic")                                     没有装就说一句、正常退出（退出码 0），不算出错

全套工艺库有 610 MB，用 python3 tools/setup.py --gds 装。data/ 里是从它抄出来的十几个小文件，只读文件的实验用它们就够了。
"""
from __future__ import annotations

import functools
import os
import shutil
import subprocess
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[1]
B, DATA, REC = HERE / "build", HERE / "data", HERE / "rec"
LIBRELANE = ROOT / ".tools" / "librelane"
VENV = LIBRELANE / "venv"
SPICE = ROOT / ".tools" / "pdk" / "sky130_spice"                         # python3 tools/setup.py --spice 装的那一份模型
FULL = next(iter(sorted((LIBRELANE / "pdk" / "ciel" / "sky130" / "versions").glob("*/sky130A"))), None)
SMALL = {   # 全套工艺库里的路径 → data/ 里的小样
    "libs.ref/sky130_fd_sc_hd/techlef/sky130_fd_sc_hd__nom.tlef": "sky130_fd_sc_hd__nom.tlef",
    "libs.ref/sky130_fd_sc_hd/lef/sky130_fd_sc_hd.lef": "cells.lef",
    "libs.ref/sky130_fd_sc_hd/gds/sky130_fd_sc_hd.gds": "cells.gds",
    "libs.tech/magic/sky130A-extract.tech": "sky130A-extract.tech",
    "libs.tech/magic/sky130A-drc.tech": "sky130A-drc.tech",
    "libs.tech/librelane/rules.openrcx.sky130A.nom.calibre": "rules.openrcx.sky130A.nom.calibre",
    "libs.tech/librelane/sky130_fd_sc_hd/tracks.info": "tracks.info",
}
TLEF, CELL_LEF, CELL_GDS, EXTRACT, DRC, RCX, TRACKS = SMALL
CONT = "combined_models/continuous"                                      # 晶体管模型：在 --spice 装的那一份里，相对 models/


def path(rel: str) -> Path:
    if FULL and (FULL / rel).exists():
        return FULL / rel
    if rel in SMALL:
        return DATA / SMALL[rel]
    sys.exit(f"没有 {rel}：先在课程根目录运行 python3 tools/setup.py --gds")


def model(name: str) -> Path:
    """晶体管模型库里的一个文件，例如 parameters_res_nom.spice。"""
    f = SPICE / "models" / CONT / name
    if not f.exists():
        sys.exit("没有找到器件的模型。在课程根目录运行（装过旧版的也再运行一次）：python3 tools/setup.py --spice")
    return f


@functools.lru_cache(None)
def read(rel: str) -> str:
    return path(rel).read_text(encoding="utf-8", errors="replace")


def have(what: str) -> bool:
    if what in ("magic", "openroad", "klayout"):
        return FULL is not None and (VENV / "bin" / ("python" if what == "klayout" else what)).exists()
    if what == "full":
        return FULL is not None
    return ngspice(False) is not None and (SPICE / "analog_tt.spice").exists()


def recorded(name: str, why: str) -> None:
    """工具没有装：打印录下来的那一份，然后结束。"""
    print(f"（{why}，下面是录下来的结果）")
    print((REC / f"{name}.txt").read_text(encoding="utf-8").rstrip())
    sys.exit(0)


def ngspice(must: bool = True) -> str | None:
    """PATH 里没有的话，再看看 Homebrew 的两个老地方。"""
    found = shutil.which("ngspice") or next((p for p in ("/opt/homebrew/bin/ngspice", "/usr/local/bin/ngspice") if Path(p).exists()), None)
    if not found and must:
        sys.exit("没有找到 ngspice：macOS 运行 brew install ngspice，Ubuntu 运行 sudo apt install ngspice")
    return found


def tool(cmd: list[str], cwd: Path = B, timeout: int = 600) -> str:
    """在流程的环境里运行 magic、openroad 或 python（带 klayout 模块的那个），返回打印的全部文字。"""
    sys.path.insert(0, str(ROOT / "tools"))
    from gds import native_env                                           # 流程自己的环境：主目录换成空的，读不到你的 .magicrc
    cwd.mkdir(parents=True, exist_ok=True)
    env = native_env(1) | {"PDK_ROOT": str(FULL.parent), "PDK": "sky130A"}
    p = subprocess.run([str(VENV / "bin" / cmd[0]), *cmd[1:]], cwd=cwd, env=env, stdin=subprocess.DEVNULL, stdout=subprocess.PIPE, stderr=subprocess.STDOUT, timeout=timeout)
    out = p.stdout.decode("utf-8", "replace")
    if p.returncode:
        sys.exit(f"{cmd[0]} 出错（退出码 {p.returncode}）：\n" + out[-1500:])
    return out


def width(s: str) -> int:
    """在终端里占几格：一个汉字占两格。"""
    return sum(2 if ord(c) > 0x2e80 else 1 for c in s)


def pad(s: str, n: int, right: bool = False) -> str:
    gap = " " * max(0, n - width(s))
    return gap + s if right else s + gap


def table(head: list[str], rows: list[list[str]], left: int = 1) -> str:
    """前 left 列靠左，其余靠右。"""
    every = [head, *rows]
    w = [max(width(r[k]) for r in every) for k in range(len(head))]
    return "\n".join("  " + "  ".join(pad(c, w[k], k >= left) for k, c in enumerate(r)).rstrip() for r in every)


def jobs() -> int:
    return int(os.environ.get("JOBS") or 2)

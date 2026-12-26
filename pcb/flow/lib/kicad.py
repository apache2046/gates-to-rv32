"""在哪里找 KiCad，怎样安静地运行它。

从不打开窗口，也从不读写你自己的 KiCad 设置：这里运行的 KiCad 只看工作目录里的一份
（<工作目录>/kicad_home）。

    cli("sch", "erc", "x.kicad_sch")     运行 kicad-cli，返回 (退出码, 它说的话)
    py("kipcb.py", "place", "count4")    用 KiCad 自带的 Python 运行：只有它能 import pcbnew

环境变量 KICAD_CLI、KICAD_PYTHON、KICAD_SHARE 可以指定位置；不设，就到惯常的地方去找。
KICAD_CLI=none 就当作没有装 KiCad。
"""
from __future__ import annotations

import os
import re
import shutil
import subprocess
import sys
from functools import lru_cache
from pathlib import Path

FLOW = Path(__file__).resolve().parent.parent
OWN = FLOW / "library"                                 # 我们自己画的符号和封装
MAC = "/Applications/KiCad/KiCad.app/Contents/"
WIN = "C:/Program Files/KiCad/10.0/"
PLACES = {
    "KICAD_CLI": [MAC + "MacOS/kicad-cli", "kicad-cli", "/opt/homebrew/bin/kicad-cli",
                  "/usr/bin/kicad-cli", WIN + "bin/kicad-cli.exe"],
    "KICAD_PYTHON": [MAC + "Frameworks/Python.framework/Versions/Current/bin/python3",
                     WIN + "bin/python.exe", "/usr/bin/python3"],
    "KICAD_SHARE": [MAC + "SharedSupport", "/usr/share/kicad", WIN + "share/kicad"],
}
home = FLOW / "build" / "kicad_home"                   # board.load() 会把它换到各自的工作目录里


@lru_cache(maxsize=None)
def where(what: str) -> str:
    """KICAD_CLI、KICAD_PYTHON、KICAD_SHARE 在哪里；没有就返回空字符串。"""
    own = os.environ.get(what)
    if own:
        return own if Path(own).exists() else ""
    for p in PLACES[what]:
        found = shutil.which(p) if "/" not in p else p if Path(p).exists() else None
        if found:
            return found
    return ""


def share() -> Path:
    """KiCad 自带的库：symbols/、footprints/、3dmodels/、template/。"""
    return Path(where("KICAD_SHARE"))


@lru_cache(maxsize=None)
def missing() -> str:
    """能不能用 KiCad：能就返回空字符串，不能就返回原因。"""
    if not where("KICAD_CLI") or not where("KICAD_SHARE"):
        return "没有找到 KiCad"
    rc, text = cli("version")
    version = text.strip().split("\n")[-1]
    if rc or not version.startswith("10."):
        return f"这里的文件是给 KiCad 10 写的，找到的是“{version[:40]}”"
    return ""


def need(what: str) -> None:
    """没有 KiCad 10 就说一句话，正常退出：现成的结果在 out/ 里，别的步骤照样能做。"""
    if missing():
        print(f"跳过：{what}要用 KiCad 10，{missing()}。现成的结果在 out/ 里。")
        sys.exit(0)


def env() -> dict[str, str]:
    """给 KiCad 准备的环境：设置目录、字体设置、库的清单都是我们自己的一份。"""
    home.mkdir(parents=True, exist_ok=True)
    fonts = home / "fonts.conf"                        # 不给这一份，它会为系统里的旧设置抱怨一长串
    if not fonts.exists():
        dirs = "".join(f"<dir>{d}</dir>" for d in ("/System/Library/Fonts", "/usr/share/fonts",
                                                   "C:/Windows/Fonts") if Path(d).exists())
        fonts.write_text('<?xml version="1.0"?><!DOCTYPE fontconfig SYSTEM "fonts.dtd">'
                         f"<fontconfig>{dirs}<cachedir>{home}/fc</cachedir></fontconfig>\n",
                         encoding="utf-8")
    for table in ("sym-lib-table", "fp-lib-table"):    # 少了库的清单，ERC 会说“没有这个库”
        t = home / "10.0" / table
        if not t.exists():
            t.parent.mkdir(exist_ok=True)
            shutil.copyfile(share() / "template" / table, t)
    e = {k: v for k, v in os.environ.items() if k != "PYTHONPATH"}
    e.update(KICAD_CONFIG_HOME=str(home), FONTCONFIG_FILE=str(fonts), PYTHONDONTWRITEBYTECODE="1",
             KICAD10_SYMBOL_DIR=str(share() / "symbols"),
             KICAD10_FOOTPRINT_DIR=str(share() / "footprints"),
             KICAD10_3DMODEL_DIR=str(share() / "3dmodels"))
    return e


def _run(cmd: list[str]) -> tuple[int, str]:
    p = subprocess.run(cmd, env=env(), stdin=subprocess.DEVNULL, stdout=subprocess.PIPE,
                       stderr=subprocess.STDOUT)
    lines = p.stdout.decode("utf-8", "replace").splitlines()
    return p.returncode, "\n".join(t for t in lines if not re.match(r"Fontconfig ", t))


def cli(*args) -> tuple[int, str]:
    return _run([where("KICAD_CLI"), *map(str, args)])


def py(script, *args) -> tuple[int, str]:
    return _run([where("KICAD_PYTHON"), "-B", str(script), *map(str, args)])


def must(result: tuple[int, str], what: str) -> str:
    """命令没有成功就停下，把它说的话全打印出来。"""
    rc, out = result
    if rc:
        sys.exit(f"{what} 没有成功（退出码 {rc}）：\n{out}")
    return out

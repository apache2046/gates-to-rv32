"""两个仿真器的帮手：给一组文件，编译、运行，返回（退出码, 输出）。verif.py、recipes.py 都用它。

Verilator 编译一次要几秒到几十秒，所以做两件事省时间，仿真本身每次都真的跑：
  · 它自己的运行库和你的代码无关。准备几个固定的 build 目录轮流用，同一个 -Mdir、同一组开关，第二次起运行库不用重编。
    别的文件每次先删掉：macOS 自带的 make 3.81 比较新旧只看到秒，上一个程序刚编译完，这一个在同一秒开始，它就以为没有变，把上一个的程序交出来。
  · 编译好的程序按“源文件的内容 + 开关 + 工具版本”记账，放在 build/vbin/；都没有变就直接拿来运行。
"""
from __future__ import annotations

import concurrent.futures as cf
import hashlib
import queue
import re
import shutil
import subprocess
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parents[1] / "tools"))
from env import ROOT, tool_env  # noqa: E402

ENV = tool_env()
B = HERE / "build"
B.mkdir(exist_ok=True)
JOBS = 3
SLOTS: queue.Queue[int] = queue.Queue()
for _i in range(JOBS):
    SLOTS.put(_i)

SORRY = "sorry: constant selects in always_"                      # Icarus 的一句无害的提示
NOISE = re.compile(r"^- |\$finish called at|^$")                  # Verilator 结尾的统计、Icarus 的 $finish 提示
VFLAGS = ["--binary", "--timing", "--assert", "--quiet", "-Wno-fatal", "-Wno-lint", "-Wno-style", "-Wno-TIMESCALEMOD", "-I.", "-CFLAGS", "-O0", "--prefix", "Vtop", "-o", "sim"]


def sh(cmd: list[str], timeout: int = 3000, cwd: Path = HERE) -> tuple[int, str]:
    try:
        r = subprocess.run([str(c) for c in cmd], cwd=cwd, env=ENV, stdin=subprocess.DEVNULL, stdout=subprocess.PIPE, stderr=subprocess.STDOUT, timeout=timeout)
        return r.returncode, r.stdout.decode("utf-8", "replace").rstrip("\n")
    except subprocess.TimeoutExpired:
        return 124, f"（{timeout} 秒还没有结束）"


def tidy(text: str) -> str:
    return "\n".join(t for t in text.split("\n") if not NOISE.search(t))


def icarus(name: str, top: str, files: list[str], defs: list[str] = (), args: list[str] = ()) -> tuple[int, str]:
    exe = B / f"{name}.vvp"
    rc, out = sh(["iverilog", "-g2012", "-I.", *defs, "-s", top, "-o", exe, *files])
    if rc:
        return rc, "编译不过：" + out
    return sh(["vvp", "-n", exe, *args])


def _key(top: str, files: list[str], defs: list[str]) -> str:
    h = hashlib.sha256("\0".join([top, *files, *defs, *VFLAGS]).encode())
    ver = ROOT / ".tools" / "oss-cad-suite" / "VERSION"
    if ver.is_file():
        h.update(ver.read_bytes())
    heads = sorted(p for d in ("lang", "verif") for p in (HERE / d).rglob("*.svh"))             # 可能被 include 进来的，都算上
    for p in [HERE / f for f in files] + heads:
        h.update(p.read_bytes())
    return h.hexdigest()[:20]


def build(top: str, files: list[str], defs: list[str] = ()) -> tuple[Path | None, str]:
    """用 Verilator 编译，返回（程序, 编译时说的话）。编译不过时程序是 None。"""
    exe = B / "vbin" / _key(top, list(files), list(defs))
    if exe.exists():
        return exe, ""
    slot = SLOTS.get()
    try:
        mdir = B / f"vl{slot}{'c' if any('coverage' in d for d in defs) else ''}"               # 带不带覆盖率，运行库是两样的
        for old in mdir.glob("*") if mdir.is_dir() else ():
            if not old.name.startswith("verilated"):
                old.unlink()
        rc, out = sh(["verilator", *VFLAGS, *defs, "-Mdir", mdir, "--top-module", top, *files])
        if rc:
            return None, out
        exe.parent.mkdir(exist_ok=True)
        part = exe.with_name(f"{exe.name}.{slot}.part")
        shutil.copy2(mdir / "sim", part)
        part.replace(exe)
        return exe, out
    finally:
        SLOTS.put(slot)


def verilator(name: str, top: str, files: list[str], defs: list[str] = (), args: list[str] = ()) -> tuple[int, str]:
    exe, out = build(top, files, defs)
    if exe is None:
        return 1, "编译不过：" + out
    return sh([exe, *args])


def pool(fn, jobs) -> list:
    with cf.ThreadPoolExecutor(JOBS) as p:
        return list(p.map(fn, jobs))

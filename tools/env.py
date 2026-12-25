"""找到课程用的开源工具，给出一份 PATH 排好的环境。

查找次序：先是课程目录下的 .tools/（由 tools/setup.py 装好），再是系统 PATH。
别的脚本用 tool_env() 取环境；在自己的终端里想直接敲工具名，运行一次：

    eval "$(python3 tools/env.py)"
"""
from __future__ import annotations

import fcntl
import os
import shutil
import subprocess
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
LOCAL = ROOT / ".tools"


def local_bin_dirs() -> list[Path]:
    """.tools/ 下面放可执行文件的目录，越靠前优先级越高。"""
    dirs = [
        LOCAL / "oss-cad-suite" / "bin",            # yosys verilator iverilog sby eqy mcy nextpnr openocd cocotb …
        LOCAL / "node" / "node_modules" / ".bin",   # netlistsvg
        LOCAL / "opensta" / "bin",                  # sta
    ]
    dirs += sorted(LOCAL.glob("xpack-riscv-none-elf-gcc-*/bin"), reverse=True)   # riscv-none-elf-gcc / gdb
    return [d for d in dirs if d.is_dir()]


def tool_env(base: dict[str, str] | None = None) -> dict[str, str]:
    env = dict(os.environ if base is None else base)
    env["PATH"] = os.pathsep.join([str(d) for d in local_bin_dirs()] + [env.get("PATH", "")])
    env["LC_ALL"] = "C.UTF-8" if os.uname().sysname == "Linux" else "en_US.UTF-8"   # 工具一律输出英文信息，中文文件名和注释照常
    env["LANGUAGE"] = "C"
    env["PYTHONDONTWRITEBYTECODE"] = "1"
    return env


def bare_env() -> dict[str, str]:
    """一台干净电脑上的环境：只有系统自带的命令。用来确认实验不会悄悄用到本机另外装的工具。"""
    env = {k: v for k, v in os.environ.items() if k in ("HOME", "USER", "TMPDIR", "TERM", "LANG", "LC_ALL")}
    env["PATH"] = "/usr/bin:/bin:/usr/sbin:/sbin"
    return env


def which(name: str) -> str | None:
    return shutil.which(name, path=tool_env()["PATH"])


def riscv_prefix() -> str | None:
    """已安装的 RISC-V GCC 的命令前缀，例如 'riscv-none-elf-'；没有就返回 None。"""
    for p in ("riscv-none-elf-", "riscv64-unknown-elf-", "riscv64-elf-", "riscv32-unknown-elf-"):
        if which(p + "gcc"):
            return p
    return None


def iss_bin() -> Path:
    """指令集模拟器 iss/build/iss。还没有编译过，或者 iss/ 里的源文件改过，就先编译。"""
    home = ROOT / "iss"
    (home / "build").mkdir(exist_ok=True)
    env = {k: v for k, v in tool_env().items() if k not in ("MAKEFLAGS", "MAKEOVERRIDES", "MFLAGS")}      # 外层 make 的变量不要带进去
    with open(home / "build/lock", "w") as lock:              # 几个程序同时要用时，只编译一次
        fcntl.flock(lock, fcntl.LOCK_EX)
        p = subprocess.run(["make", "-s", "-C", str(home), "all"], env=env, stdin=subprocess.DEVNULL, stdout=subprocess.PIPE, stderr=subprocess.STDOUT, text=True)
    if p.returncode:
        raise SystemExit(f"FAIL  指令集模拟器没有编译成功（make -C iss）：\n{p.stdout}")
    return home / "build/iss"


if __name__ == "__main__":
    print('export PATH="' + os.pathsep.join([str(d) for d in local_bin_dirs()] + ["$PATH"]) + '"')

#!/usr/bin/env python3
"""从源码编译开源的静态时序分析工具 OpenSTA，装进 .tools/opensta/。

    python3 tools/setup.py --sta        下载（钉在固定提交上）、编译、安装；已装好就什么也不做
    python3 tools/setup_sta.py --force  重新编译

OSS CAD Suite 和各家的包管理器都没有 OpenSTA，只能自己编，几分钟。它依赖：
    CMake、Bison ≥ 3.2、Flex、SWIG、Tcl 8.6、Eigen3   —— macOS 上用 Homebrew 装：
        brew install cmake bison flex swig tcl-tk@8 eigen
      （Xcode 自带的 Bison、Flex、Tcl 太旧，不能用；Homebrew 的 bison、flex 不进 PATH，这里自己找）
    CUDD 3.0.0（二元决策图库）           —— Homebrew 没有，这里一起从源码编
Linux 上把这些换成发行版的包（Ubuntu：cmake bison flex swig tcl-dev libeigen3-dev），本脚本照样能用。
"""
from __future__ import annotations

import os
import shutil
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
SRC = ROOT / ".tools" / "src"
PREFIX = ROOT / ".tools" / "opensta"
STA = PREFIX / "bin" / "sta"
REPOS = {   # 目录名: (仓库, 提交)
    "OpenSTA": ("https://github.com/The-OpenROAD-Project/OpenSTA", "39f9dec68a07d658b38d7d99a493479e077c1c30"),
    "cudd": ("https://github.com/cuddorg/cudd", "f54f533303640afd5dbe47a05ebeabb3066f2a25"),     # 标签 3.0.0
}
ENV = dict(os.environ, no_proxy="*", NO_PROXY="*")      # 直连 GitHub


def run(cmd: list[str], cwd: Path, env: dict | None = None) -> None:
    print(f"$ {' '.join(cmd)}    （在 {cwd.relative_to(ROOT) if cwd.is_relative_to(ROOT) else cwd}）", flush=True)
    r = subprocess.run(cmd, cwd=cwd, env=env or ENV)
    if r.returncode != 0:
        sys.exit(f"失败（返回 {r.returncode}）：{' '.join(cmd)}")


def fetch(name: str) -> Path:
    url, sha = REPOS[name]
    d = SRC / name
    head = subprocess.run(["git", "rev-parse", "HEAD"], cwd=d, capture_output=True, text=True).stdout.strip() if (d / ".git").exists() else ""
    if head == sha:
        return d
    if d.exists():
        shutil.rmtree(d)
    d.mkdir(parents=True)
    run(["git", "init", "-q"], d)
    run(["git", "remote", "add", "origin", url], d)
    run(["git", "fetch", "-q", "--depth", "1", "origin", sha], d)
    run(["git", "checkout", "-q", "FETCH_HEAD"], d)
    return d


def settle(d: Path) -> None:
    """git 不记文件时间，取出来谁先谁后全凭运气。CUDD 的 configure 等几个文件是 automake 生成好、一起放在仓库里的，一旦看上去比来源旧，
    make 就要重新生成，机器上没有 automake 就停在那里。照生成的先后，把时间排好。"""
    files = [f for f in d.rglob("*") if f.is_file() and ".git" not in f.relative_to(d).parts]
    t = max(f.stat().st_mtime for f in files)
    for k, name in enumerate(("aclocal.m4", "config.h.in", "configure", "Makefile.in"), 1):
        os.utime(d / name, (t + k, t + k))


def brew_prefix(formula: str) -> Path | None:
    if not shutil.which("brew"):
        return None
    r = subprocess.run(["brew", "--prefix", formula], capture_output=True, text=True, env=dict(ENV, HOMEBREW_NO_AUTO_UPDATE="1"))
    p = Path(r.stdout.strip())
    return p if r.returncode == 0 and p.exists() else None


def main(check: bool = False) -> None:
    if check:
        for name, (url, sha) in REPOS.items():
            print(f"  {name}：{url}，提交 {sha}")
        return
    if STA.exists() and "--force" not in sys.argv:
        print(f"已经装好：{STA.relative_to(ROOT)}")
        return
    jobs = str(min(os.cpu_count() or 4, 16))
    env = dict(ENV)
    cmake_args = [f"-DCMAKE_INSTALL_PREFIX={PREFIX}", "-DCMAKE_BUILD_TYPE=Release", "-DBUILD_TESTS=OFF"]
    bison, flex, tcl = brew_prefix("bison"), brew_prefix("flex"), brew_prefix("tcl-tk@8")
    if sys.platform == "darwin":
        missing = [n for n, p in (("bison", bison), ("flex", flex), ("tcl-tk@8", tcl)) if p is None]
        missing += [n for n in ("cmake", "swig") if not shutil.which(n)]
        if missing:
            sys.exit("缺少依赖，请先运行：brew install " + " ".join(missing + ["eigen"]))
        env["PATH"] = f"{bison}/bin:{flex}/bin:" + env["PATH"]
        env["CMAKE_INCLUDE_PATH"] = f"{flex}/include"
        env["CMAKE_LIBRARY_PATH"] = f"{flex}/lib;{bison}/lib"
        # 指明 Homebrew 的 Tcl 8.6：PATH 里可能还有别的 Tcl（比如 conda 的），不能让 CMake 自己挑
        cmake_args += [f"-DTCL_LIBRARY={tcl}/lib/libtcl8.6.dylib", f"-DTCL_HEADER={tcl}/include/tcl-tk/tcl.h"]

    elif missing := [n for n in ("cmake", "bison", "flex", "swig") if not shutil.which(n)]:
        sys.exit(f"缺少编译用的工具：{'、'.join(missing)}。请先用系统的包管理器装好，Ubuntu 是\n"
                 "    sudo apt install cmake bison flex swig tcl-dev libeigen3-dev\n"
                 "装不了系统包也不要紧：版图工具（python3 tools/setup.py --gds）里自带一份 OpenSTA，在 .tools/librelane/venv/bin/sta。")

    # 1. CUDD
    cudd = fetch("cudd")
    cudd_prefix = PREFIX / "cudd"
    if not (cudd_prefix / "lib" / "libcudd.a").exists():
        settle(cudd)
        run(["./configure", f"--prefix={cudd_prefix}", "--quiet"], cudd, env)
        run(["make", f"-j{jobs}", "-s"], cudd, env)
        run(["make", "install", "-s"], cudd, env)

    # 2. OpenSTA
    sta = fetch("OpenSTA")
    build = sta / "build"
    run(["cmake", "-S", ".", "-B", "build", f"-DCUDD_DIR={cudd_prefix}", *cmake_args], sta, env)
    run(["cmake", "--build", "build", "-j", jobs], sta, env)
    run(["cmake", "--install", "build"], sta, env)
    print(f"\n完成：{STA.relative_to(ROOT)}（OpenSTA {REPOS['OpenSTA'][1][:10]}，CUDD 3.0.0）")


if __name__ == "__main__":
    main()

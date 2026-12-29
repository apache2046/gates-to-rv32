#!/usr/bin/env python3
"""把课程用到的开源工具装进课程目录的 .tools/，不改动你的系统。删掉 .tools/ 就等于全部卸载。

    python3 tools/setup.py              第一章就要用的：OSS CAD Suite（macOS 约 500 MB，Linux 约 700 MB）和 netlistsvg

学到后面再装的，各是一个参数（可以一次写几个）：
    --riscv      RISC-V 的 GCC 和 GDB，约 400 MB            从“指令集模拟器与工具链”起
    --uvm        UVM 的参考实现，约 5 MB                    “UVM”
    --cocotb     cocotb 的总线模型，约 0.1 MB               “cocotb”
    --freertos   FreeRTOS 内核的二十个文件，约 1.2 MB       “写一个小内核”
    --linux      不带 MMU 的 RV32 Linux 镜像，约 1.4 MB     “启动 Linux”
    --pdk        sky130 标准单元库的一部分，约 40 MB        从“芯片的一生与工艺库”起
    --ics55      55 nm 的 ICsprout55 的一部分，约 190 MB    “综合到标准单元”
    --ihp        130 nm 的 IHP SG13G2 的一部分，约 7 MB     “综合到标准单元”
    --spice      sky130 的晶体管模型和网表，约 15 MB        “用 SPICE 看标准单元”
    --asap7      7 nm 预测工艺 ASAP7 的单元库，约 10 MB     “更小的晶体管”
    --sta        从源码编译 OpenSTA                         “静态时序分析”
    --gds        从网表到版图的整套工具，约 310 MB          “从网表到版图”
    --chip       带焊盘和 SRAM 的 IHP 工艺库，约 580 MB     “整颗芯片”
    --cores      六颗开源处理器的源代码，约 16 MB           “读懂开源处理器”
    --all        以上全部

    加 --check 只列出要下载什么，不下载；加 --latest 换成 OSS CAD Suite 的最新版

OSS CAD Suite 是 YosysHQ 每日构建的工具合集：Yosys、SymbiYosys、nextpnr、Icarus Verilog、Verilator、GTKWave、
cocotb、OpenOCD 和几个求解器，一个压缩包，解压即用。这里默认钉在写书时用的那一天，这样你看到的输出和书上一致。
支持 Linux x64 / arm64 与 macOS x64 / arm64；Windows 请在 WSL 里运行。
"""
from __future__ import annotations

import importlib
import json
import platform
import shutil
import subprocess
import sys
import tarfile
import urllib.error
import urllib.request
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
DEST = ROOT / ".tools"
# 写书时用的版本。不要随手换新：2026-12-24 那一版里的 Icarus 会悄悄算错只读了信号一部分的 always_comb
#（tools/doctor.py 会检查这一点；用法和现象见“工具命令与支持矩阵”）
PINNED = "2026-11-24"
API = "https://api.github.com/repos/YosysHQ/oss-cad-suite-build/releases/"
NET = (urllib.error.URLError, TimeoutError, ConnectionError)
PARTS = ["riscv", "uvm", "cocotb", "freertos", "linux", "pdk", "ics55", "ihp", "spice", "asap7", "sta", "gds", "chip", "cores"]     # --riscv 由 tools/setup_riscv.py 安装，其余照此类推


def platform_tag() -> str:
    system = {"Darwin": "darwin", "Linux": "linux"}.get(platform.system())
    arch = {"arm64": "arm64", "aarch64": "arm64", "x86_64": "x64", "AMD64": "x64"}.get(platform.machine())
    if not system or not arch:
        sys.exit(f"暂不支持的平台：{platform.system()} {platform.machine()}（Windows 请使用 WSL）")
    return f"{system}-{arch}"


def asset(tag: str, latest: bool) -> tuple[str, str, int]:
    if not latest:                                   # 版本钉死了，文件名就是定的：直接问那个文件多大。GitHub 的接口按 IP 限次数，几个人共用一个出口时常常已经用完
        name = f"oss-cad-suite-{tag}-{PINNED.replace('-', '')}.tgz"
        url = f"https://github.com/YosysHQ/oss-cad-suite-build/releases/download/{PINNED}/{name}"
        with urllib.request.urlopen(urllib.request.Request(url, method="HEAD", headers={"User-Agent": "svlab-setup"}), timeout=60) as resp:
            return name, url, int(resp.headers["Content-Length"])
    req = urllib.request.Request(API + "latest", headers={"User-Agent": "svlab-setup", "Accept": "application/vnd.github+json"})
    with urllib.request.urlopen(req, timeout=60) as resp:
        release = json.load(resp)
    for a in release["assets"]:
        if f"-{tag}-" in a["name"] and a["name"].endswith(".tgz"):
            return a["name"], a["browser_download_url"], a["size"]
    sys.exit(f"发布 {release['tag_name']} 里没有 {tag} 的压缩包")


def download(url: str, dest: Path, size: int) -> None:
    """断点续传：中途断了，重新运行就从断开的地方接着下。"""
    dest.parent.mkdir(parents=True, exist_ok=True)
    have = dest.stat().st_size if dest.exists() else 0
    if have == size:
        print(f"已下载：{dest.name}")
        return
    req = urllib.request.Request(url, headers={"User-Agent": "svlab-setup", **({"Range": f"bytes={have}-"} if have else {})})
    print(f"下载 {dest.name}（{size / 2**20:.0f} MB{f'，从 {have / 2**20:.0f} MB 处继续' if have else ''}）…")
    with urllib.request.urlopen(req, timeout=120) as resp:
        if have and resp.status != 206:
            have = 0
        with open(dest, "ab" if have else "wb") as out:
            done = have
            while chunk := resp.read(1 << 20):
                out.write(chunk)
                done += len(chunk)
                print(f"\r  {done / 2**20:6.0f} / {size / 2**20:.0f} MB", end="", flush=True)
    print()
    if dest.stat().st_size != size:
        sys.exit("下载没有完成，请重新运行本命令，会接着下载。")


def base(check: bool, latest: bool) -> None:
    tag = platform_tag()
    name, url, size = asset(tag, latest)
    print(f"平台 {tag}，{'最新版' if latest else '写书时用的版本'}：{name}")
    if check:
        print(f"  {url}（{size / 2**20:.0f} MB）")
        return
    suite, half = DEST / "oss-cad-suite", DEST / "unpack"
    if suite.exists() and not (suite / "VERSION").exists():
        print("上次没有解压完，重新来过…")
        shutil.rmtree(suite)
    if suite.exists():
        print(f"{suite.relative_to(ROOT)} 已存在（{(suite / 'VERSION').read_text().strip()}）；要换版本请先删除它。")
    else:
        archive = DEST / "dl" / name
        download(url, archive, size)
        print("解压…")
        shutil.rmtree(half, ignore_errors=True)          # 先解到旁边，完整了再改名：中途打断也不会留下半套工具
        with tarfile.open(archive) as tar:
            try:
                tar.extractall(half, filter="tar")       # Python 3.12 起：拒绝写到目标目录之外的成员
            except TypeError:
                tar.extractall(half)
        (half / "oss-cad-suite").rename(suite)
        shutil.rmtree(half)
        archive.unlink()
    if shutil.which("npm"):
        print("安装 netlistsvg（画原理图）…")
        subprocess.run(["npm", "install", "--no-fund", "--no-audit", "--prefix", str(DEST / "node"), "netlistsvg@1.0.2"], check=False)
    else:
        print("没有找到 npm：netlistsvg 没有安装，“make sch-…”暂时不能用。装好 Node.js 之后重新运行本脚本即可，别的实验不受影响。")
    print("\n完成。接着运行：python3 tools/doctor.py")


def part(name: str, check: bool) -> None:
    main_of = importlib.import_module(f"setup_{name}").main
    try:
        r = main_of(["--check"] if check else []) if name == "gds" else main_of(check)       # gds 的选项多，自己解析命令行
    except NET as e:
        sys.exit(f"\n网络不通（{getattr(e, 'reason', e)}）。已经下好的不会丢，换个网络，重新运行同一条命令。")
    if r and not check:
        sys.exit(f"--{name} 没有装好")


def main() -> int:
    args = sys.argv[1:]
    if "-h" in args or "--help" in args:
        print(__doc__)
        return 0
    known = {f"--{p}" for p in PARTS} | {"--all", "--check", "--latest"}
    unknown = [a for a in args if a not in known]
    if unknown:
        sys.exit(f"不认识的参数：{' '.join(unknown)}（python3 tools/setup.py --help 看用法）")
    check, everything = "--check" in args, "--all" in args
    chosen = PARTS if everything else [p for p in PARTS if f"--{p}" in args]
    if everything or not chosen:
        try:
            base(check, "--latest" in args)
        except NET as e:
            sys.exit(f"\n连不上 GitHub（{getattr(e, 'reason', e)}）。换个网络再试，或者设好 https_proxy；也可以用浏览器从\n"
                     f"  https://github.com/YosysHQ/oss-cad-suite-build/releases/tag/{PINNED}\n"
                     f"下载名字里带 {platform_tag()} 的压缩包，解压到 {DEST}，里面出现 oss-cad-suite/bin 就行了。")
    failed = []
    for p in chosen:
        if len(chosen) > 1:
            print(f"\n── --{p} ──")
        try:
            part(p, check)
        except SystemExit as e:              # 一样装不上，不耽误后面几样
            if len(chosen) == 1:
                raise
            print(e)
            failed.append(f"--{p}")
    if failed:
        sys.exit(f"\n没有装好的：{' '.join(failed)}。看上面各自的提示，解决以后单独重跑。")
    return 0


if __name__ == "__main__":
    sys.path.insert(0, str(Path(__file__).resolve().parent))
    sys.exit(main())

#!/usr/bin/env python3
"""下载“读懂工业级的开源处理器”那一章要读的六个开源核，放到 .tools/cores/<名字>/。

    python3 tools/setup_cores.py                 全部下载；已经装好的跳过
    python3 tools/setup_cores.py ibex serv       只要这两个
    python3 tools/setup_cores.py --check         只检查装好了没有、有没有被改动过，不联网
    python3 tools/setup_cores.py --from 目录      用已经下载好的压缩包（目录里是 ibex.tar.gz 这样的文件）
    python3 tools/setup_cores.py --force         删掉重装

每个核都钉在一个确定的提交（commit）上：书里引用的行号、量出来的周期数和面积，都是这一版的。
下载的是上游仓库在 GitHub 上自动打的包，一共约 16 MB；只留下要读、要编译的源代码、文档和许可证，约 3.5 MB。
校验的是“留下的每个文件的内容”，不是压缩包本身：GitHub 不保证同一个提交的包每次压出来都一个字节不差。
"""
from __future__ import annotations

import argparse
import fnmatch
import hashlib
import io
import shutil
import sys
import tarfile
import time
import urllib.request
from pathlib import Path, PurePosixPath

ROOT = Path(__file__).resolve().parents[1]
DEST = ROOT / ".tools" / "cores"

# 名字: 仓库、提交、它对应的版本和日期、许可证、留下哪些文件、留下的文件合起来的校验和
CORES: dict[str, dict] = {
    "picorv32": dict(
        repo="YosysHQ/picorv32", commit="ef203c2b0a3fb793280f5114941416c425c5b461", version="2026-09-07 的最后一个提交（仓库已归档）",
        licence="ISC", keep=["picorv32.v", "README.md", "COPYING"],
        sha256="c2ade319f566034215ccc99db807c04394722dbef9c03c617b177c6580fb0d22"),
    "serv": dict(
        repo="olofk/serv", commit="7d9cde4e6ca4f4c84d7512a752a4c187537dd373", version="1.4.0（2025-10-15）",
        licence="ISC", keep=["rtl/*.v", "README.md", "LICENSE", "doc/*.rst"],
        sha256="082751a90b442f4d45b1f91938d6f3dcdaafeb28bf1ae6da5f2f43f4e4d33e12"),
    "hazard3": dict(
        repo="Wren6991/Hazard3", commit="8af992930f71a69b0e06c38734c1094f41a05ca0", version="v1.1.1（2026-03-13）",
        licence="Apache-2.0", keep=["hdl/*", "Readme.md", "LICENSE", "Contributing.md"],
        sha256="f8bc93c32508461e645ddf250b32d8d99aace0935fc0c162de93c8329b10bada"),
    "ibex": dict(
        repo="lowRISC/ibex", commit="38c070939183cc10940b66c8e9e04eeca6b65470", version="v2.1.0（2026-09-29）",
        licence="Apache-2.0",
        keep=["rtl/*", "doc/*.rst", "README.md", "LICENSE", "CREDITS.md", "CONTRIBUTING.md", "ibex_configs.yaml", "*.core", "syn/*",
              "vendor/lowrisc_ip/ip/prim/rtl/*", "vendor/lowrisc_ip/ip/prim_generic/rtl/*", "vendor/lowrisc_ip/dv/sv/dv_utils/*.svh"],
        sha256="a37a5db22674769bb50d22c3646e28660ba1cfd3e8779906231414e382110c3c"),
    "vexriscv": dict(
        repo="litex-hub/pythondata-cpu-vexriscv", commit="642ecfed1c84460555d6d803d660cc60cfc1ecb6", version="2026-06-02 的提交，由 SpinalHDL 1.9.4 生成",
        licence="MIT", keep=["pythondata_cpu_vexriscv/verilog/VexRiscv_Min.v", "pythondata_cpu_vexriscv/verilog/VexRiscv_Lite.v",
                             "pythondata_cpu_vexriscv/verilog/README.md", "pythondata_cpu_vexriscv/verilog/Makefile",
                             "pythondata_cpu_vexriscv/verilog/src/*.scala", "LICENSE"],
        sha256="5dca69660c08f4ffdb9ad362fd2b2aba3e0e9eb3c8ad2afd0f9a0b5ae4d94e2b"),
    "femtorv32": dict(
        repo="BrunoLevy/learn-fpga", commit="f5ada24ae6cca67d99889daec2c4ee44a6e59417", version="2026-10-30 的提交",
        licence="BSD-3-Clause", files=["FemtoRV/RTL/PROCESSOR/femtorv32_quark.v", "LICENSE"],      # 仓库很大，只取这两个文件
        sha256="68c32c1a5047864e74e671a501a3dbc9609c1159a376eaa40998689290612fbf"),
}


def tree_hash(files: dict[str, bytes]) -> str:
    """把 路径 → 内容 变成一个数：任何一个文件改了一个字节、多一个、少一个，它都会变。"""
    h = hashlib.sha256()
    for name in sorted(files):
        h.update(f"{hashlib.sha256(files[name]).hexdigest()}  {name}\n".encode())
    return h.hexdigest()


def installed(name: str) -> str:
    """空字符串表示装好了，而且和钉住的版本一字不差；否则是问题在哪里"""
    base = DEST / name
    if not (base / "SOURCE.txt").is_file():
        return "没有安装"
    files = {p.relative_to(base).as_posix(): p.read_bytes() for p in base.rglob("*") if p.is_file() and p.name not in ("SOURCE.txt", ".DS_Store")}
    return "" if tree_hash(files) == CORES[name]["sha256"] else "和钉住的版本不一样（可能改动过源文件）；要恢复原样，加 --force 重装"


def fetch(url: str) -> bytes:
    print(f"  下载 {url}")
    opener = urllib.request.build_opener(urllib.request.ProxyHandler({}))       # 直连，不走代理
    req = urllib.request.Request(url, headers={"User-Agent": "curl/8"})
    last = None
    for turn in range(3):
        try:
            with opener.open(req, timeout=120) as r:
                return r.read()
        except OSError as e:
            last = e
            print(f"  第 {turn + 1} 次失败：{e}")
            time.sleep(2 * (turn + 1))
    raise SystemExit(f"下载失败：{last}")


def collect(name: str, folder: Path | None) -> dict[str, bytes]:
    c = CORES[name]
    if "files" in c:                                 # 一个一个地取
        def one(path: str) -> bytes:
            local = folder / name / PurePosixPath(path).name if folder else None
            return local.read_bytes() if local else fetch(f"https://raw.githubusercontent.com/{c['repo']}/{c['commit']}/{path}")
        return {PurePosixPath(p).name: one(p) for p in c["files"]}
    data = (folder / f"{name}.tar.gz").read_bytes() if folder else fetch(f"https://codeload.github.com/{c['repo']}/tar.gz/{c['commit']}")
    files: dict[str, bytes] = {}
    with tarfile.open(fileobj=io.BytesIO(data), mode="r:gz") as tar:            # 压缩包是外来的数据：只收普通文件，不收链接
        for m in tar:
            path = "/".join(PurePosixPath(m.name).parts[1:])                    # 去掉顶层目录名
            if m.isfile() and ".." not in PurePosixPath(path).parts and any(fnmatch.fnmatchcase(path, k) for k in c["keep"]):
                src = tar.extractfile(m)
                files[path] = src.read() if src else b""
    return files


def install(name: str, folder: Path | None) -> None:
    c = CORES[name]
    files = collect(name, folder)
    got = tree_hash(files)
    if got != c["sha256"]:
        raise SystemExit(f"{name}：校验和不对，没有安装。\n  期望 {c['sha256']}\n  得到 {got}（{len(files)} 个文件）")
    base = DEST / name
    if base.exists():
        shutil.rmtree(base)
    for path, data in files.items():
        target = (base / path).resolve()
        if base.resolve() not in target.parents:
            raise SystemExit(f"{name}：压缩包里有不该有的路径 {path}")
        target.parent.mkdir(parents=True, exist_ok=True)
        target.write_bytes(data)
    (base / "SOURCE.txt").write_text(
        f"{name}\n来源     https://github.com/{c['repo']}\n提交     {c['commit']}\n版本     {c['version']}\n许可证   {c['licence']}，原文在本目录里\n"
        f"校验和   {got}（{len(files)} 个文件）\n改动     没有改动，只留下了仓库的一部分（安装脚本 tools/setup_cores.py）\n", encoding="utf-8")
    print(f"  装好了：{base.relative_to(ROOT)}（{len(files)} 个文件，{sum(map(len, files.values())) / 1e6:.1f} MB，{c['licence']}）")


def main(check: bool | None = None) -> int:
    """check：由 tools/setup.py 调用时传进来；单独运行时是 None，看命令行"""
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("names", nargs="*", help="哪几个核；不写就是全部")
    ap.add_argument("--check", action="store_true")
    ap.add_argument("--force", action="store_true")
    ap.add_argument("--from", dest="folder", default="")
    a = ap.parse_args() if check is None else ap.parse_args(["--check"] if check else [])
    unknown = [n for n in a.names if n not in CORES]
    if unknown:
        sys.exit(f"没有 {' '.join(unknown)}；有：{' '.join(CORES)}")
    bad = 0
    for name in a.names or CORES:
        c, state = CORES[name], installed(name)
        print(f"{name:<10} {c['version']}：{state or '已经装好'}")
        if a.check:
            bad += bool(state)
        elif state or a.force:
            install(name, Path(a.folder) if a.folder else None)
    if a.check and bad:
        print("运行 python3 tools/setup_cores.py 安装")
    return 1 if bad else 0


if __name__ == "__main__":
    sys.exit(main())

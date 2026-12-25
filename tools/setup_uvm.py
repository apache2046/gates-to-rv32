#!/usr/bin/env python3
"""下载 UVM 的参考实现（Accellera，IEEE 1800.2-2020，版本 2020.3.2），放到 .tools/uvm/。

    python3 tools/setup_uvm.py                 下载、核对校验和、解开；已经装好就什么也不做
    python3 tools/setup_uvm.py --check         只检查是否装好，不联网
    python3 tools/setup_uvm.py --from 文件.gz   用已经下载好的压缩包（离线安装）
    python3 tools/setup_uvm.py --force         删掉重装

UVM 是一个用 SystemVerilog 写的类库，全部是源代码，没有要编译安装的东西：解开就能用。
2020.3.2 是第一个自带 Verilator 后端（src/dpi/uvm_hdl_verilator.c）的版本，2026 年 8 月发布。
许可证 Apache-2.0，压缩包约 0.75 MB，解开约 5 MB。
"""
from __future__ import annotations

import argparse
import hashlib
import io
import shutil
import sys
import tarfile
import time
import urllib.request
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
DEST = ROOT / ".tools" / "uvm"

VERSION = "2020.3.2"
TOPDIR = "1800.2-2020.3.2"                       # 压缩包里的顶层目录名
URL = "https://www.accellera.org/images/downloads/standards/uvm/1800.2-2020.3.2%20Release.gz"
SHA256 = "4664ac015f23c72106dd785906aa874d70932ea63f74b85de1e32fa5339c15eb"
PAGE = "https://www.accellera.org/downloads/standards/uvm"
# 装好以后一定要有的文件，--check 就看它们
MUST = ["src/uvm_pkg.sv", "src/uvm_macros.svh", "src/dpi/uvm_dpi.cc", "src/dpi/uvm_hdl_verilator.c", "LICENSE.txt"]


def installed() -> bool:
    return all((DEST / TOPDIR / name).is_file() for name in MUST)


def fetch() -> bytes:
    print(f"下载 {URL}")
    opener = urllib.request.build_opener(urllib.request.ProxyHandler({}))       # 直连，不走代理
    req = urllib.request.Request(URL, headers={"User-Agent": "curl/8"})
    last = None
    for turn in range(3):
        try:
            with opener.open(req, timeout=60) as r:
                return r.read()
        except OSError as e:
            last = e
            print(f"  第 {turn + 1} 次失败：{e}")
            time.sleep(2 * (turn + 1))
    sys.exit(f"下载失败：{last}\n可以用浏览器从 {PAGE} 下载 “UVM v2020.3.2 Library Code”，"
             f"再运行 python3 tools/setup_uvm.py --from 下载的文件")


def unpack(data: bytes) -> None:
    got = hashlib.sha256(data).hexdigest()
    if got != SHA256:
        sys.exit(f"校验和不对，没有安装。\n  期望 {SHA256}\n  得到 {got}")
    DEST.mkdir(parents=True, exist_ok=True)
    base = (DEST / TOPDIR).resolve()
    with tarfile.open(fileobj=io.BytesIO(data), mode="r:gz") as tar:
        for m in tar.getmembers():
            # 压缩包是外来的数据：只收普通文件和目录，只许写进自己的目录
            target = (DEST / m.name).resolve()
            if not (m.isfile() or m.isdir()) or (target != base and base not in target.parents):
                sys.exit(f"压缩包里有不该有的东西：{m.name}")
            if m.isdir():
                target.mkdir(parents=True, exist_ok=True)
                continue
            target.parent.mkdir(parents=True, exist_ok=True)
            src = tar.extractfile(m)
            target.write_bytes(src.read() if src else b"")
    (DEST / "SOURCE.txt").write_text(
        "UVM 参考实现（Accellera Universal Verification Methodology, IEEE 1800.2-2020）\n"
        f"版本     {VERSION}\n"
        f"来源     {URL}\n"
        f"页面     {PAGE}\n"
        f"SHA-256  {SHA256}\n"
        "许可证   Apache-2.0，见 1800.2-2020.3.2/LICENSE.txt 和 NOTICE.txt\n"
        "改动     没有改动，解开后原样使用（安装脚本 tools/setup_uvm.py）\n", encoding="utf-8")


def main(check: bool | None = None) -> int:
    """check：由 tools/setup.py 调用时传进来；单独运行时是 None，看命令行"""
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--check", action="store_true")
    ap.add_argument("--force", action="store_true")
    ap.add_argument("--from", dest="file", default="")
    a = ap.parse_args() if check is None else ap.parse_args(["--check"] if check else [])
    if a.check:
        print(f"UVM {VERSION}：" + (f"已安装，{DEST / TOPDIR}" if installed() else "没有安装，运行 python3 tools/setup_uvm.py"))
        return 0 if installed() else 1
    if installed() and not a.force:
        print(f"UVM {VERSION} 已经装好：{DEST / TOPDIR}")
        return 0
    data = Path(a.file).read_bytes() if a.file else fetch()
    if (DEST / TOPDIR).exists():
        shutil.rmtree(DEST / TOPDIR)
    unpack(data)
    n = sum(1 for p in (DEST / TOPDIR / "src").rglob("*") if p.is_file())
    print(f"UVM {VERSION} 装好了：{DEST / TOPDIR}（src/ 下 {n} 个文件）")
    return 0


if __name__ == "__main__":
    sys.exit(main())

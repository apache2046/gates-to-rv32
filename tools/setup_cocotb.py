#!/usr/bin/env python3
"""下载两个 cocotb 的扩展包，放到 .tools/cocotbext/。cocotb 本身已经在 OSS CAD Suite 里，不用装。

    python3 tools/setup_cocotb.py            下载、核对校验和、解开；已经装好就什么也不做
    python3 tools/setup_cocotb.py --check    只检查，不联网
    python3 tools/setup_cocotb.py --force    删掉重装

    cocotbext-axi 0.1.28   现成的 AXI / AXI-Lite / AXI-Stream 总线模型（MIT）
    cocotb-bus    0.3.0    上面那个包依赖的底层小工具（BSD-3-Clause）

两个都是纯 Python 包，加起来不到 100 KB。wheel 文件就是 zip，解开即可用，不需要 pip；
运行测试时由 labs/cocotb/run.py 把这个目录加进 PYTHONPATH。
"""
from __future__ import annotations

import argparse
import hashlib
import io
import shutil
import sys
import time
import urllib.request
import zipfile
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
DEST = ROOT / ".tools" / "cocotbext"
HOST = "https://files.pythonhosted.org/packages/"
PACKAGES = [
    ("cocotbext-axi 0.1.28", "MIT", "https://github.com/alexforencich/cocotbext-axi",
     HOST + "29/eb/d1c1f727a52ef2b7d0a2e4ff31817add1ccd42155642ba971b49d9ee089c/cocotbext_axi-0.1.28-py3-none-any.whl",
     "aff88b528733e4e59359f06b8cc30524cc75bf31ee951ed8a573694b26816eb2", "cocotbext/axi/__init__.py"),
    ("cocotb-bus 0.3.0", "BSD-3-Clause", "https://github.com/cocotb/cocotb-bus",
     HOST + "ea/43/8b3f96cf401c2a7f6e907ccc86d3b73433eeaf5525df90b630d8c112474b/cocotb_bus-0.3.0-py3-none-any.whl",
     "b4f06cce2462a8f9487b42c46b0ff3afd253f0fa4f67a0c382ebe0ba614229eb", "cocotb_bus/__init__.py"),
]


def installed() -> bool:
    return all((DEST / probe).is_file() for *_, probe in PACKAGES)


def fetch(url: str) -> bytes:
    opener = urllib.request.build_opener(urllib.request.ProxyHandler({}))       # 直连，不走代理
    last = None
    for turn in range(3):
        try:
            with opener.open(url, timeout=60) as r:
                return r.read()
        except OSError as e:
            last = e
            print(f"  第 {turn + 1} 次失败：{e}")
            time.sleep(2 * (turn + 1))
    sys.exit(f"下载失败：{last}")


def main(check: bool | None = None) -> int:
    """check：由 tools/setup.py 调用时传进来；单独运行时是 None，看命令行"""
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--check", action="store_true")
    ap.add_argument("--force", action="store_true")
    a = ap.parse_args() if check is None else ap.parse_args(["--check"] if check else [])
    if a.check:
        print("cocotbext-axi、cocotb-bus：" + ("已安装" if installed() else "没有安装，运行 python3 tools/setup_cocotb.py"))
        return 0 if installed() else 1
    if installed() and not a.force:
        print(f"已经装好：{DEST}")
        return 0
    shutil.rmtree(DEST, ignore_errors=True)
    DEST.mkdir(parents=True)
    note = ["cocotb 的扩展包，由 tools/setup_cocotb.py 安装，没有改动。", ""]
    for name, licence, home, url, sha, _ in PACKAGES:
        print(f"下载 {name}")
        data = fetch(url)
        got = hashlib.sha256(data).hexdigest()
        if got != sha:
            sys.exit(f"{name} 的校验和不对，没有安装。\n  期望 {sha}\n  得到 {got}")
        with zipfile.ZipFile(io.BytesIO(data)) as z:
            for info in z.infolist():
                target = (DEST / info.filename).resolve()
                if DEST.resolve() not in target.parents:                        # 外来的压缩包：不许写到别处去
                    sys.exit(f"压缩包里有不该有的路径：{info.filename}")
                if not info.is_dir():
                    target.parent.mkdir(parents=True, exist_ok=True)
                    target.write_bytes(z.read(info))
        note += [name, f"    许可证   {licence}", f"    主页     {home}", f"    来源     {url}", f"    SHA-256  {sha}", ""]
    (DEST / "SOURCE.txt").write_text("\n".join(note), encoding="utf-8")
    print(f"装好了：{DEST}")
    return 0


if __name__ == "__main__":
    sys.exit(main())

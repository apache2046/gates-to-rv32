#!/usr/bin/env python3
"""把 RISC-V 交叉编译器装进本目录的 .tools/（不改动系统）。

    python3 tools/setup_riscv.py            下载、校验、解压、试编译一个小程序
    python3 tools/setup_riscv.py --check    只看装好了没有，不下载
    python3 tools/setup_riscv.py --keep     解压后保留下载的压缩包（默认删掉，省约 400 MB）

装的是 xPack GNU RISC-V Embedded GCC：gcc / g++、binutils（as ld objdump objcopy readelf）、
newlib（C 标准库）和 gdb，一个压缩包，解压即用，约 400 MB，解开约 1.6 GB。命令前缀是 riscv-none-elf-。
支持 macOS（Apple 芯片、Intel）和 Linux（x64、arm64）；Windows 请在 WSL 里运行。

读书和做前面的实验不需要它：课程自带汇编器 rvasm，riscv-tests 也附带编译好的 hex。
要自己写 C 程序（SoC、启动 Linux 那几章）时再装。
"""
from __future__ import annotations

import platform
import subprocess
import sys
import tarfile
import tempfile
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from env import LOCAL, ROOT, tool_env, which  # noqa: E402
from rv_fetch import download  # noqa: E402

VERSION = "15.2.0-1"                      # 发布于 2025-10-23；2026-12-25 查到它仍是最新一版
NAME = f"xpack-riscv-none-elf-gcc-{VERSION}"
URL = "https://github.com/xpack-dev-tools/riscv-none-elf-gcc-xpack/releases/download"
SHA256 = {
    "darwin-arm64": "6588e8351455fad8aca37551f0e5a5543f3346bfa9a837cf03cbd3bdd4989f8f",
    "darwin-x64": "98e83f097b10163869dabffd58389ac8e4eb41bae0f67124569158655be593ea",
    "linux-arm64": "4e60e2a54c16385e4e2476d08240f857495d5a61609d97e1ee49f72875a6ec1e",
    "linux-x64": "aaaa8060c914851a3e5ee1ba82cc3d6f80972f90638a05c6e823a37557a33758",
}
DEST = LOCAL / NAME


def platform_tag() -> str:
    system = {"Darwin": "darwin", "Linux": "linux"}.get(platform.system())
    arch = {"arm64": "arm64", "aarch64": "arm64", "x86_64": "x64",
            "AMD64": "x64"}.get(platform.machine())
    tag = f"{system}-{arch}"
    if tag not in SHA256:
        sys.exit(f"没有适合这台机器的压缩包：{platform.system()} {platform.machine()}（Windows 请使用 WSL）")
    return tag


def install(keep: bool) -> None:
    tag = platform_tag()
    file = f"{NAME}-{tag}.tar.gz"
    archive = download(f"{URL}/v{VERSION}/{file}", LOCAL / "dl" / file, SHA256[tag])
    print(f"  解压  → {DEST.relative_to(ROOT)}/ …", flush=True)
    with tempfile.TemporaryDirectory(dir=LOCAL, prefix="unpack-") as tmp:     # 先解到临时目录，完整了再改名
        with tarfile.open(archive) as tar:
            try:
                tar.extractall(tmp, filter="tar")         # Python ≥ 3.12：拒绝写到目标目录之外的成员
            except TypeError:
                tar.extractall(tmp)
        (Path(tmp) / NAME).rename(DEST)
    if not keep:
        archive.unlink()


def run(*cmd: str, **kw) -> str:
    p = subprocess.run(cmd, env=tool_env(), stdout=subprocess.PIPE, stderr=subprocess.STDOUT,
                       text=True, **kw)
    if p.returncode:
        sys.exit(f"运行失败：{' '.join(cmd)}\n{p.stdout}")
    return p.stdout


TRY_C = """#include <stdio.h>
#include <string.h>
int main(void) { char b[32]; snprintf(b, sizeof b, "%d", 6 * 7); return (int)strlen(b) - 2; }
void _exit(int c) { (void)c; for (;;) {} }
"""


def self_test() -> None:
    """编译器、C 库、反汇编器、调试器都真的跑一下。"""
    pre = "riscv-none-elf-"
    print("  " + run(pre + "gcc", "--version").splitlines()[0])
    print("  " + run(pre + "gdb", "--version").splitlines()[0])
    with tempfile.TemporaryDirectory(dir=LOCAL, prefix="try-") as tmp:
        src, elf = Path(tmp) / "t.c", Path(tmp) / "t.elf"
        src.write_text(TRY_C, encoding="utf-8")
        for march in ("rv32i_zicsr", "rv32im_zicsr", "rv32imac_zicsr_zifencei"):
            run(pre + "gcc", f"-march={march}", "-mabi=ilp32", "-Os", "--specs=nano.specs",
                "--specs=nosys.specs",
                "-Wl,--no-warn-rwx-segments", str(src), "-o", str(elf))
            size = run(pre + "size", str(elf)).splitlines()[1].split()
            print(f"  试编译 {march}：text {size[0]} 字节")
        out = run(pre + "gdb", "--batch", "-ex", "info line main", "-ex", "print sizeof(long)",
                  str(elf))
        if "= 4" not in out:
            sys.exit("gdb 的输出不对：\n" + out)
    print("  gdb 能读 RV32 的 ELF：正常")


def main(check: bool = False) -> int:                     # tools/setup.py --riscv 也从这里进来
    if DEST.is_dir():
        print(f"{DEST.relative_to(ROOT)} 已经装好")
    elif check:
        print(f"还没有安装 {NAME}；运行 python3 tools/setup_riscv.py 安装。"
              + (f"\n系统里另有 {which('riscv64-unknown-elf-gcc')}" if which("riscv64-unknown-elf-gcc")
                 else ""))
        return 1
    else:
        print(f"安装 {NAME}（{platform_tag()}）")
        install("--keep" in sys.argv)
    self_test()
    return 0


if __name__ == "__main__":
    sys.exit(main("--check" in sys.argv))

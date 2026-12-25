#!/usr/bin/env python3
"""把指令测试编译成 $readmemh 用的 hex 文件：官方的 riscv-tests，加上课程自己写的几个（course/）。

用法：
    python3 cpu/tests/build.py                    全部重新构建，写进 hex/
    python3 cpu/tests/build.py --check            在临时目录里重新构建，和已有的 hex/ 逐字节比较（不修改 hex/）
    python3 cpu/tests/build.py --elf 目录 [名字…]  另外把 ELF 留在这个目录里（gdb、QEMU、sail 要用）
    名字的写法：platform/rv32um/div、small/rv32ui/add、platform/course/irq_clint；可以给多个，不给就是全部

产物（两种地图各一套，运行环境见 env/small、env/platform）：
    hex/small/rv32ui/*.hex        RAM 从 0 开始，不用 CSR，ebreak 停机；通过时 gp = 1
    hex/platform/rv32*/*.hex      RAM 从 0x8000_0000 开始；结论写到关机口 0x0010_0000：0x5555 = 通过
    hex/platform/course/*.hex     课程自己写的：中断、CSR、原子指令的角落（官方测试没有覆盖的）
    同名的 .dump                  反汇编；程序报出第 n 小项不对时，在里面找标号 test_n
hex 文件每行一个 32 位字（8 位小写十六进制，小端），从 RAM 的起点开始，没有地址标记。

编译器：.tools/ 里的 riscv-none-elf-gcc（python3 tools/setup_riscv.py 安装），或系统里别的 RISC-V GCC。
course/ 用课程的汇编器 rvasm，不需要编译器。没有编译器也不要紧：hex/ 是现成的，只有想改测试时才需要重新构建。
"""
from __future__ import annotations

import argparse
import filecmp
import re
import subprocess
import sys
import tempfile
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parents[1] / "tools"))
import rvasm  # noqa: E402
from env import riscv_prefix, tool_env  # noqa: E402

MARCH = {"rv32ui": "rv32i", "rv32um": "rv32im", "rv32ua": "rv32ia", "rv32uc": "rv32i",
         "rv32mi": "rv32i"}
# 小地图只有 RV32I：不要 fence.i；ma_data 要求硬件直接完成不对齐的访存，只有大地图、只给支持它的处理器用
SMALL_SKIP = {"fence_i", "ma_data"}
CFLAGS = ["-mabi=ilp32", "-static", "-nostdlib", "-nostartfiles", "-mcmodel=medany",
          "-fvisibility=hidden", "-mno-relax",
          "-Wl,--no-relax", "-Wl,--no-warn-rwx-segments", "-Wl,--build-id=none"]
# 小地图的核没有 CSR：反汇编里不允许出现这些指令
SMALL_FORBIDDEN = re.compile(r"\t(csr\w*|ecall|mret|sret|wfi|unimp|fence\.i|sfence\.vma)\b")
RAM_START = {"small": 0, "platform": 0x8000_0000}


def all_tests() -> list[str]:
    names = [f"platform/course/{f.stem}" for f in (HERE / "course").glob("*.s")]
    for suite in MARCH:
        for f in (HERE / "riscv-tests/isa" / suite).glob("*.S"):
            names.append(f"platform/{suite}/{f.stem}")
            if suite == "rv32ui" and f.stem not in SMALL_SKIP:
                names.append(f"small/{suite}/{f.stem}")
    return sorted(names)


def run(*cmd: str) -> str:
    p = subprocess.run(cmd, env=tool_env(), stdout=subprocess.PIPE, stderr=subprocess.STDOUT,
                       text=True)
    if p.returncode:
        raise SystemExit(f"命令失败：{' '.join(cmd)}\n{p.stdout}")
    return p.stdout


def write_hex(out: Path, data: bytes, dump: str) -> int:
    data += bytes(-len(data) % 4)
    out.parent.mkdir(parents=True, exist_ok=True)
    out.write_text("".join(f"{int.from_bytes(data[i:i + 4], 'little'):08x}\n"
                           for i in range(0, len(data), 4)))
    out.with_suffix(".dump").write_text(dump, encoding="utf-8")
    return len(data)


def build_course(name: str, hex_dir: Path) -> int:
    src = HERE / "course" / (name.split("/")[2] + ".s")
    try:
        img = rvasm.assemble(src.read_text(encoding="utf-8"), RAM_START["platform"], src.name)
    except rvasm.AsmError as e:
        raise SystemExit(str(e))
    dump = "".join(f"{addr:08x}  {code:08x}  {text}\n" for addr, code, text in img.listing)
    return write_hex(hex_dir / (name + ".hex"), img.data, dump)


def build_one(name: str, prefix: str, elf_dir: Path, hex_dir: Path) -> int:
    kind, suite, test = name.split("/")
    if suite == "course":
        return build_course(name, hex_dir)
    env = HERE / "env" / kind
    ext = "" if kind == "small" else "_zicsr_zifencei"
    elf = elf_dir / (name + ".elf")
    elf.parent.mkdir(parents=True, exist_ok=True)
    run(prefix + "gcc", f"-march={MARCH[suite]}{ext}", *CFLAGS, f"-I{env}",
        f"-I{HERE / 'riscv-test-env'}",
        f"-I{HERE / 'riscv-tests/isa/macros/scalar'}", f"-T{env / 'link.ld'}",
        str(HERE / "riscv-tests/isa" / suite / (test + ".S")), "-o", str(elf))

    start = re.search(r"^([0-9a-f]+) .*\s_start$", run(prefix + "objdump", "-t", str(elf)), re.M)
    if not start or int(start.group(1), 16) != RAM_START[kind]:
        raise SystemExit(f"{name}：_start 不在 RAM 的起点")
    binary = elf.with_suffix(".bin")
    run(prefix + "objcopy", "-O", "binary", str(elf), str(binary))
    data = binary.read_bytes()
    binary.unlink()
    if kind == "small" and len(data) > 64 * 1024:
        raise SystemExit(f"{name}：{len(data)} 字节，超过 64 KiB")
    dump = run(prefix + "objdump", "-d", "-M", "no-aliases,numeric", str(elf))
    dump = "\n".join(t for t in dump.split("\n") if "file format" not in t)          # 那一行带着文件的路径
    if kind == "small" and SMALL_FORBIDDEN.search(dump):
        raise SystemExit(f"{name}：反汇编里出现了小地图不允许的指令 {SMALL_FORBIDDEN.search(dump).group(1)}")
    return write_hex(hex_dir / (name + ".hex"), data, dump)


def build(names: list[str], elf_dir: Path, hex_dir: Path) -> None:
    prefix = riscv_prefix() or ""
    if not prefix and any("/course/" not in n for n in names):
        raise SystemExit("没有找到 RISC-V 编译器；运行 python3 tools/setup_riscv.py 安装")
    with ThreadPoolExecutor(4) as pool:
        sizes = list(pool.map(lambda n: build_one(n, prefix, elf_dir, hex_dir), names))
    print(f"构建了 {len(names)} 个测试，共 {sum(sizes):,} 字节"
          + (f"（{run(prefix + 'gcc', '--version').splitlines()[0]}）" if prefix else ""))


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__,
                                 formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("names", nargs="*")
    ap.add_argument("--check", action="store_true")
    ap.add_argument("--elf", metavar="目录")
    a = ap.parse_args()
    every = all_tests()
    for n in a.names:
        if n not in every:
            raise SystemExit(f"没有 {n} 这个测试；例如 {every[0]}")
    names = a.names or every
    with tempfile.TemporaryDirectory(prefix="rvtests-") as tmp:
        if not a.check:
            build(names, Path(a.elf) if a.elf else Path(tmp), HERE / "hex")
            return 0
        build(names, Path(tmp), Path(tmp) / "hex")
        files = [n + ext for n in names for ext in (".hex", ".dump")]
        _, differ, missing = filecmp.cmpfiles(Path(tmp) / "hex", HERE / "hex", files, shallow=False)
        for f in differ:
            print(f"不同：hex/{f}")
        for f in missing:
            print(f"缺少：hex/{f}")
        if differ or missing:
            print("FAIL  hex/ 和源文件对不上（也可能只是编译器的版本不同）")
            return 1
        print(f"PASS  {len(files)} 个文件和重新构建的结果逐字节相同")
        return 0


if __name__ == "__main__":
    sys.exit(main())

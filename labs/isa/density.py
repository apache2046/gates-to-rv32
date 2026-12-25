"""同一段 C 程序在五种指令集里是什么样子。

    python3 density.py build            编译 density.c，比较代码的大小
    python3 density.py build --style    编译 style.c 里的一句话，列出各自的指令
    加 --json 输出给画图脚本用的数据

RISC-V 用随课的 GCC，其余用系统里的 clang（macOS 自带；Linux 上 apt install clang）。都用 -Os（尽量小）。
字节数：目标文件（ELF）里标着“可执行”的段。指令数：汇编输出里的指令行。
"""
import json
import re
import struct
import subprocess
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[2] / "tools"))
from env import tool_env  # noqa: E402

build = Path(sys.argv[1])
COMMON = ["-Os", "-ffreestanding", "-fno-builtin", "-fomit-frame-pointer", "-fno-asynchronous-unwind-tables", "-fno-unwind-tables"]
GCC = ["riscv-none-elf-gcc", "-mabi=ilp32", *COMMON]
CLANG = ["clang", "-fno-vectorize", "-fno-slp-vectorize", "-fno-unroll-loops", *COMMON]
# 名字，编译命令，汇编输出里的注释符号
TARGETS = [("RV32I", [*GCC, "-march=rv32i"], "#"), ("RV32IC", [*GCC, "-march=rv32ic"], "#"),
           ("ARM Thumb-2", [*CLANG, "--target=thumbv7m-none-eabi"], "@"), ("ARM AArch64", [*CLANG, "--target=aarch64-none-elf"], "//"),
           ("x86-64", [*CLANG, "--target=x86_64-none-elf", "-masm=intel"], "#")]


def text_bytes(path: Path) -> int:
    """ELF 文件里全部可执行段的字节数（32 位、64 位都认得）。"""
    b = path.read_bytes()
    wide = b[4] == 2
    shoff, = struct.unpack_from("<Q" if wide else "<I", b, 0x28 if wide else 0x20)
    size, count = struct.unpack_from("<HH", b, 0x3A if wide else 0x2E)
    total = 0
    for k in range(count):
        at = shoff + k * size
        flags, = struct.unpack_from("<Q" if wide else "<I", b, at + 8)
        n, = struct.unpack_from("<Q" if wide else "<I", b, at + (0x20 if wide else 0x14))
        total += n if flags & 4 else 0
    return total


style = "--style" in sys.argv
source = "style.c" if style else "density.c"
rows = []
for name, cmd, mark in TARGETS:
    try:
        obj, asm = build / "density.o", build / "density.s"
        subprocess.run([*cmd, "-c", source, "-o", str(obj)], check=True, env=tool_env(), capture_output=True)
        subprocess.run([*cmd, "-S", source, "-o", str(asm)], check=True, env=tool_env(), capture_output=True)
    except (OSError, subprocess.CalledProcessError) as e:
        print(f"  {name}：没有编译成（{getattr(e, 'stderr', b'').decode()[:200] or e}）")
        continue
    insns = [re.sub(r",\s*", ", ", " ".join(t.split(mark)[0].split())) for t in asm.read_text().split("\n") if re.match(r"\s+[a-z]", t)]
    rows.append({"name": name, "bytes": text_bytes(obj), "count": len(insns), "insns": insns if style else []})
if "--json" in sys.argv:
    print(json.dumps(rows, ensure_ascii=False))
else:
    for r in rows:
        print(f"  {r['name']:<12} {r['bytes']:4d} 字节  {r['count']:3d} 条指令  平均每条 {r['bytes'] / r['count']:.1f} 字节" + "".join(f"\n      {t}" for t in r["insns"]))

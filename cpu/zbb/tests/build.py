#!/usr/bin/env python3
"""项目 4 用到的三样东西，都由 GNU 工具链生成（做项目时不需要它：结果已经放在这里）：

    python3 cpu/zbb/tests/build.py            重新生成 hex/ 和 encodings.txt
    python3 cpu/zbb/tests/build.py --check    重新生成一份，和现有的逐字节比较

hex/small/rv32uzbb/    官方的 18 个 Zbb 指令测试（riscv-tests），小地图：RAM 从 0 开始，ebreak 停机，通过时 gp = 1
encodings.txt          18 条指令各配几组操作数，GNU 汇编器给出的机器码；用来核对你填的编码表
../c/sha256_*.hex       同一份 C 程序编译两次，一次不许用 Zbb，一次许用；.dump 是反汇编
"""
from __future__ import annotations

import random
import re
import subprocess
import sys
import tempfile
from pathlib import Path

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[2]
sys.path.insert(0, str(ROOT / "tools"))
from env import riscv_prefix, tool_env  # noqa: E402

BASE = ROOT / "cpu/tests"
HEX = HERE / "hex/small/rv32uzbb"
FLAGS = ["-march=rv32i_zbb", "-mabi=ilp32", "-static", "-nostdlib", "-nostartfiles", "-mcmodel=medany", "-fvisibility=hidden", "-mno-relax",
         "-Wl,--no-relax", "-Wl,--no-warn-rwx-segments", "-Wl,--build-id=none"]
THREE = "andn orn xnor max maxu min minu rol ror".split()              # rd, rs1, rs2
TWO = "clz ctz cpop sext.b sext.h zext.h orc.b rev8".split()           # rd, rs1
ABI = ("zero ra sp gp tp t0 t1 t2 s0 s1 a0 a1 a2 a3 a4 a5 a6 a7 s2 s3 s4 s5 s6 s7 s8 s9 s10 s11 t3 t4 t5 t6").split()


def run(*cmd: str) -> str:
    p = subprocess.run(cmd, env=tool_env(), stdout=subprocess.PIPE, stderr=subprocess.STDOUT, text=True)
    if p.returncode:
        raise SystemExit(f"命令失败：{' '.join(cmd)}\n{p.stdout}")
    return p.stdout


def words(data: bytes) -> list[int]:
    data += bytes(-len(data) % 4)
    return [int.from_bytes(data[i:i + 4], "little") for i in range(0, len(data), 4)]


def tests(gcc: str, tmp: Path, out: Path) -> int:
    out.mkdir(parents=True, exist_ok=True)
    names = sorted(p.stem for p in (HERE / "riscv-tests/isa/rv32uzbb").glob("*.S"))
    env = BASE / "env/small"
    for n in names:
        elf, raw = tmp / f"{n}.elf", tmp / f"{n}.bin"
        run(gcc + "gcc", *FLAGS, f"-I{env}", f"-I{BASE / 'riscv-test-env'}", f"-I{BASE / 'riscv-tests/isa/macros/scalar'}", f"-T{env / 'link.ld'}",
            str(HERE / f"riscv-tests/isa/rv32uzbb/{n}.S"), "-o", str(elf))
        run(gcc + "objcopy", "-O", "binary", str(elf), str(raw))
        (out / f"{n}.hex").write_text("".join(f"{w:08x}\n" for w in words(raw.read_bytes())), encoding="utf-8")
        dump = run(gcc + "objdump", "-d", "-M", "no-aliases,numeric", str(elf))
        (out / f"{n}.dump").write_text("\n".join(t for t in dump.split("\n") if "file format" not in t), encoding="utf-8")
    return len(names)


def encodings(gcc: str, tmp: Path) -> str:
    rng = random.Random(4)
    reg = lambda: rng.choice(ABI)                                       # noqa: E731
    lines = []
    for op in THREE:
        lines += [f"{op} {a}, {b}, {c}" for a, b, c in [("zero", "zero", "zero"), ("t6", "t6", "t6")] + [(reg(), reg(), reg()) for _ in range(6)]]
    for op in TWO:
        lines += [f"{op} {a}, {b}" for a, b in [("zero", "zero"), ("t6", "t6")] + [(reg(), reg()) for _ in range(6)]]
    lines += [f"rori {reg()}, {reg()}, {n}" for n in (0, 1, 31, 16, 8, 24, 5, 27)]
    src, obj, raw = tmp / "enc.s", tmp / "enc.o", tmp / "enc.bin"
    src.write_text("\n".join(lines) + "\n", encoding="utf-8")
    run(gcc + "as", "-march=rv32i_zbb", "-mabi=ilp32", str(src), "-o", str(obj))
    run(gcc + "objcopy", "-O", "binary", "-j", ".text", str(obj), str(raw))
    code = words(raw.read_bytes())
    if len(code) != len(lines):
        raise SystemExit(f"{len(lines)} 条指令汇编出 {len(code)} 个字")
    return "".join(f"{w:08x}  {t}\n" for w, t in zip(code, lines))


def programs(gcc: str, tmp: Path, out: Path) -> list[str]:
    """c/sha256.c：除了 -march 以外，两次的选项完全相同。"""
    src = HERE.parent / "c"
    out.mkdir(parents=True, exist_ok=True)
    names = []
    for kind, march in (("rv32i", "rv32i_zicsr"), ("zbb", "rv32i_zicsr_zbb")):
        elf, raw = tmp / f"{kind}.elf", tmp / f"{kind}.bin"
        run(gcc + "gcc", f"-march={march}", "-mabi=ilp32", "-O2", "-ffreestanding", "-nostdlib", "-static", "-Wall", "-Wno-main", "-mno-relax", "-Wl,--no-relax",
            "-Wl,--build-id=none", f"-T{src / 'small.ld'}", str(src / "start.S"), str(src / "sha256.c"), "-lgcc", "-o", str(elf))
        run(gcc + "objcopy", "-O", "binary", str(elf), str(raw))
        dump = run(gcc + "objdump", "-d", "-M", "no-aliases", "--no-show-raw-insn", str(elf)).expandtabs(8)
        (out / f"sha256_{kind}.hex").write_text("".join(f"{w:08x}\n" for w in words(raw.read_bytes())), encoding="utf-8")
        (out / f"sha256_{kind}.dump").write_text("\n".join(t for t in dump.split("\n") if "file format" not in t), encoding="utf-8")
        names += [f"sha256_{kind}.hex", f"sha256_{kind}.dump"]
    return names


def main() -> int:
    gcc = riscv_prefix()
    if not gcc:
        raise SystemExit("没有找到 RISC-V 编译器；运行 python3 tools/setup_riscv.py 安装")
    version = re.search(r"\d+\.\d+\.\d+", run(gcc + "gcc", "--version")).group()
    with tempfile.TemporaryDirectory(prefix="zbb-") as t:
        tmp = Path(t)
        check = "--check" in sys.argv
        out = tmp / "hex" if check else HEX
        n = tests(gcc, tmp, out)
        enc = encodings(gcc, tmp)
        cdir = HERE.parent / "c"
        prog = programs(gcc, tmp, tmp / "c" if check else cdir)
        if not check:
            (HERE / "encodings.txt").write_text(enc, encoding="utf-8")
            print(f"{n} 个测试，{enc.count(chr(10))} 条编码，{len(prog)} 个 C 程序的文件（GCC {version}）")
            return 0
        bad = [p.name for p in sorted(out.iterdir()) if not (HEX / p.name).exists() or p.read_bytes() != (HEX / p.name).read_bytes()]
        bad += [] if enc == (HERE / "encodings.txt").read_text(encoding="utf-8") else ["encodings.txt"]
        bad += [f for f in prog if not (cdir / f).exists() or (tmp / "c" / f).read_bytes() != (cdir / f).read_bytes()]
    print(f"FAIL  不同：{' '.join(bad)}" if bad else f"PASS  {n} 个测试、编码表和 C 程序与重新生成的逐字节相同（GCC {version}）")
    return 1 if bad else 0


if __name__ == "__main__":
    sys.exit(main())

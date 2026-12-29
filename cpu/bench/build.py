#!/usr/bin/env python3
"""编译性能测试程序，产物在 build/<指令集>/<名字>.elf。

    python3 build.py                        默认指令集 rv32imac 的全部程序
    python3 build.py --isa rv32im sort crc  只编译这两个，用别的指令集
    python3 build.py --check                编译，并在 ISS 上各跑一遍（每个程序自己检查结果）
    python3 build.py --list                 有哪些程序，各测什么
    python3 build.py --verify               CoreMark 的源文件和官方给的 md5 一致吗

指令集写成 rv32i、rv32im、rv32ic、rv32imc、rv32ia、rv32imac …；编译选项统一是 -O2。
"""
from __future__ import annotations

import argparse
import fcntl
import hashlib
import subprocess
import sys
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[1]
sys.path.insert(0, str(ROOT / "tools"))
from env import iss_bin, riscv_prefix, tool_env  # noqa: E402

CM = ["coremark/core_list_join.c", "coremark/core_main.c", "coremark/core_matrix.c", "coremark/core_state.c", "coremark/core_util.c",
      "coremark/port/core_portme.c"]
CM_FLAGS = ["-Icoremark", "-Icoremark/port", "-DPERFORMANCE_RUN=1"]
DHRY = ["dhrystone/dhrystone.c", "dhrystone/dhrystone_main.c"]
DHRY_FLAGS = ["-Idhrystone", "-Idhrystone/port", "-std=gnu89", "-fno-builtin-printf", "-w"]

# 名字: (源文件, 额外的选项, 测什么)
PROGRAMS: dict[str, tuple[list[str], list[str], str]] = {
    "coremark": (CM, CM_FLAGS + ["-DITERATIONS=2"], "CoreMark 的程序跑 2 圈：链表、矩阵、状态机、CRC。太短，不能当 CoreMark 分数"),
    "dhrystone": (DHRY, DHRY_FLAGS, "Dhrystone 2.2，500 圈：过程调用、字符串、赋值"),
    "sort": (["kernels/sort.c"], [], "排序：难猜的分支"),
    "matmul": (["kernels/matmul.c"], ["-DORDER=0"], "矩阵乘法 i-j-k：乘法、跨行的访存"),
    "matmul_ikj": (["kernels/matmul.c"], ["-DORDER=1"], "矩阵乘法 i-k-j：只顺着行走"),
    "matmul_blk": (["kernels/matmul.c"], ["-DORDER=2"], "矩阵乘法，分块"),
    "fib": (["kernels/fib.c"], [], "递归：函数进出"),
    "list": (["kernels/list.c"], [], "打乱的链表：每步都 miss，下一步要等它"),
    "interp": (["kernels/interp.c"], [], "解释器：间接跳转"),
    "crc": (["kernels/crc.c"], [], "查表的短循环：流水线本身有多顺"),
    "copy": (["kernels/copy.c"], [], "成块写和抄：store 密集"),
    "divide": (["kernels/divide.c"], [], "除法和取余"),
}
# 只在专门的地方用：为了合乎规则的 CoreMark 成绩，要跑满 10 秒（按 40 MHz 算是 4 亿个周期）
LONG = {
    "coremark_long": (CM, CM_FLAGS + ["-DITERATIONS=1800"], "CoreMark 性能测试，跑满 10 秒"),
    "coremark_valid": ([*CM], ["-Icoremark", "-Icoremark/port", "-DVALIDATION_RUN=1", "-DITERATIONS=1800"], "CoreMark 验证用的种子，跑满 10 秒"),
}
COMMON = ["-O2", "-mabi=ilp32", "-ffreestanding", "-fno-common", "-ffunction-sections", "-fdata-sections", "-Iruntime"]
LINK = ["-nostartfiles", "-static", "-Truntime/link.ld", "-Wl,--gc-sections", "-Wl,--no-warn-rwx-segments", "-Wl,--build-id=none"]


def march(isa: str) -> str:
    return isa + "_zicsr_zifencei"


def build(name: str, isa: str) -> Path:
    sources, flags, _ = {**PROGRAMS, **LONG}[name]
    out = HERE / "build" / isa / f"{name}.elf"
    prefix = riscv_prefix()
    if not prefix:
        raise SystemExit("没有找到 RISC-V 编译器；运行 python3 tools/setup_riscv.py 安装")
    shown = f"-O2 -march={isa} -mabi=ilp32"
    gcc = [prefix + "gcc", f"-march={march(isa)}", *COMMON]
    # 每个源文件单独编译再链接：Dhrystone 是 1988 年的写法，要用旧的语言标准，运行环境不跟着它
    steps, objects = [], []
    for src in ["runtime/crt0.S", "runtime/rt.c", *sources]:
        obj = out.with_name(f"{name}-{Path(src).stem}.o")
        own = ["-std=gnu17", "-Wall", "-Wextra"] if src.startswith("runtime/") else [f'-DCOMPILER_FLAGS="{shown}"', *flags]
        steps.append([*gcc, *own, "-c", src, "-o", str(obj)])
        objects.append(str(obj))
    steps.append([*gcc, *LINK, *objects, "-o", str(out), "-lc", "-lgcc"])
    h = hashlib.sha256(repr(steps).encode())
    for f in sorted(HERE.glob("runtime/*")) + [HERE / s for s in sources] + sorted((HERE / sources[0]).parent.glob("**/*.h")):
        h.update(f.read_bytes())
    stamp = out.with_suffix(".stamp")
    out.parent.mkdir(parents=True, exist_ok=True)
    with open(out.with_suffix(".lock"), "w") as lock:
        fcntl.flock(lock, fcntl.LOCK_EX)                        # 几个线程同时要同一个程序：一个去编译，别的等它编完。不等的话，会拿到只写了一半的文件，仿真永远不结束
        if out.exists() and stamp.exists() and stamp.read_text() == h.hexdigest():
            return out
        stamp.unlink(missing_ok=True)
        for cmd in steps:
            p = subprocess.run(cmd, cwd=HERE, env=tool_env(), stdout=subprocess.PIPE, stderr=subprocess.STDOUT, text=True)
            if p.returncode:
                raise SystemExit(f"{name}（{isa}）编译失败：\n{p.stdout}")
            if p.stdout.strip():
                print(f"{name}（{isa}）：\n{p.stdout}")
        stamp.write_text(h.hexdigest())
    return out


def check(name: str, isa: str) -> tuple[str, int, str]:
    elf = build(name, isa)
    letters = isa[5:]
    p = subprocess.run([str(iss_bin()), "--isa", f"rv32i{letters}_zicsr_zifencei_zicntr", str(elf)],
                       stdout=subprocess.PIPE, stderr=subprocess.STDOUT, text=True, stdin=subprocess.DEVNULL)
    return name, p.returncode, p.stdout


def verify() -> int:
    """coremark.md5 是官方的：一行一个 md5 和文件名"""
    bad = []
    lines = [x.split() for x in (HERE / "coremark/coremark.md5").read_text().splitlines() if x.strip()]
    for digest, name in lines:
        if hashlib.md5((HERE / "coremark" / name).read_bytes()).hexdigest() != digest:
            bad.append(name)
    print(f"{'FAIL' if bad else 'PASS'}  CoreMark 的 {len(lines)} 个源文件" + (f"，被改动过：{' '.join(bad)}" if bad else "，和官方的校验值一致"))
    return 1 if bad else 0


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("names", nargs="*")
    ap.add_argument("--isa", default="rv32imac")
    ap.add_argument("--check", action="store_true")
    ap.add_argument("--list", action="store_true")
    ap.add_argument("--verify", action="store_true")
    a = ap.parse_args()
    if a.verify:
        return verify()
    if a.list:
        for name, (_, _, why) in {**PROGRAMS, **LONG}.items():
            print(f"{name:<16} {why}")
        return 0
    names = a.names or list(PROGRAMS)
    bad = 0
    with ThreadPoolExecutor(4) as pool:
        if not a.check:
            for elf in pool.map(lambda n: build(n, a.isa), names):
                print(elf.relative_to(HERE))
            return 0
        for name, rc, out in pool.map(lambda n: check(n, a.isa), names):
            last = out.strip().splitlines()[-1] if out.strip() else ""
            print(f"{'PASS' if rc == 0 else 'FAIL'}  {name:<14} {last}" + ("" if rc == 0 else f"\n{out}"))
            bad += rc != 0
    return 1 if bad else 0


if __name__ == "__main__":
    sys.exit(main())

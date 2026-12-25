"""把一份 C 源文件编译成内存映像，再在 rvsim 上单独调用其中的一个函数。下面几个脚本共用。"""
from __future__ import annotations

import subprocess
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parents[1] / "tools"))
import rvsim  # noqa: E402
from env import riscv_prefix, tool_env  # noqa: E402

HOME, STACK = 0xF000, 0xE000                                # 函数返回到这个地址就算做完；栈顶


def tool(name: str, *args) -> str:
    prefix = riscv_prefix()
    if not prefix:
        sys.exit("没有找到 RISC-V 编译器；运行 python3 tools/setup_riscv.py 安装")
    p = subprocess.run([prefix + name, *map(str, args)], env=tool_env(), capture_output=True, text=True)
    if p.returncode:
        raise RuntimeError(p.stderr.strip())
    return p.stdout


class Program:
    def __init__(self, source: Path, build: Path, arch: str = "rv32i", opt: str = "-O2", base: int = 0):
        """编译 source 并和 libgcc 链接在一起，从地址 base 放起。"""
        build.mkdir(parents=True, exist_ok=True)
        elf = build / f"{source.stem}_{arch}{opt}.elf"
        tool("gcc", f"-march={arch}", "-mabi=ilp32", opt, "-ffreestanding", "-Wall", "-nostdlib", "-nostartfiles", f"-Wl,-Ttext={base:#x},-e,{base},--no-warn-rwx-segments",
             source, "-lgcc", "-o", elf)
        tool("objcopy", "-O", "binary", elf, elf.with_suffix(".bin"))
        self.code, self.base, self.arch = elf.with_suffix(".bin").read_bytes(), base, arch
        self.symbols = {t[2]: int(t[0], 16) for t in (line.split() for line in tool("nm", elf).splitlines()) if len(t) == 3}
        self.sizes = {t[3]: int(t[1], 16) for t in (line.split() for line in tool("nm", "-S", elf).splitlines()) if len(t) == 4}

    def call(self, name: str, *args: int, mem: dict[int, bytes] | None = None, limit: int = 1_000_000, watch=None) -> tuple[int, int, rvsim.Sim]:
        """调用一个函数，返回（a0 的有符号值，执行了几条指令，模拟器）。watch：每执行一条指令，就用它的退休记录调用一次。"""
        sim = rvsim.Sim(isa=self.arch)
        sim.ram[self.base:self.base + len(self.code)] = self.code
        for addr, data in (mem or {}).items():
            sim.ram[addr:addr + len(data)] = data
        sim.x[1], sim.x[2], sim.pc = HOME, STACK, self.symbols[name]
        for i, v in enumerate(args):
            sim.x[10 + i] = v & 0xFFFF_FFFF
        count = 0
        while sim.pc != HOME:
            r = sim.step()
            count += 1
            if watch:
                watch(r)
            if count > limit:
                raise RuntimeError(f"{name} 执行了 {limit} 条指令还没有返回")
        return rvsim.s32(sim.x[10]), count, sim

"""三种 memcpy 抄 1000 个字节，平均每个字节用几条指令。

    python3 memcpy_cost.py build        （平时用 make memcpy-cost）

逐个字节抄的循环、参考答案 sol/memcpy.s，以及 RISC-V GCC 自带的 C 库（newlib）里的 memcpy。
"""
import subprocess
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[2] / "tools"))
import rvasm  # noqa: E402
import rvsim  # noqa: E402
from env import tool_env  # noqa: E402

BYTES = """memcpy: add  t0, a0, a2
        mv   t1, a0
loop:   bgeu t1, t0, done
        lbu  t2, 0(a1)
        sb   t2, 0(t1)
        addi a1, a1, 1
        addi t1, t1, 1
        j    loop
done:   ret
"""
HOME, SRC, DST, N = 0xF000, 0x9000, 0x8000, 1000


def from_asm(text: str) -> tuple[bytes, int]:
    img = rvasm.assemble(text)
    return img.data, img.symbols["memcpy"]


def from_libc(build: Path) -> tuple[bytes, int]:
    """让链接器从 libc.a 里取出 memcpy，再把整个程序转成内存映像。"""
    (build / "call_memcpy.s").write_text(".globl _start\n_start: call memcpy\n", encoding="utf-8")
    elf, image = build / "call_memcpy.elf", build / "call_memcpy.bin"

    def tool(name, *args):
        return subprocess.run([f"riscv-none-elf-{name}", *map(str, args)], check=True, env=tool_env(), capture_output=True, text=True).stdout
    tool("gcc", "-march=rv32i", "-mabi=ilp32", "-nostartfiles", "-Wl,-Ttext=0", build / "call_memcpy.s", "-o", elf)
    tool("objcopy", "-O", "binary", elf, image)
    entry = next(line.split()[0] for line in tool("nm", elf).splitlines() if line.endswith(" T memcpy"))
    return image.read_bytes(), int(entry, 16)


def cost(program: tuple[bytes, int], dst: int, src: int) -> int:
    """调用一次，返回执行的指令条数；抄错了就报错退出。"""
    code, entry = program
    sim = rvsim.Sim()
    sim.ram[:len(code)] = code
    data = bytes(1 + k * 37 % 255 for k in range(N))
    sim.ram[src:src + N] = data
    sim.x[1], sim.x[2], sim.x[10], sim.x[11], sim.x[12], sim.pc = HOME, 0xE000, dst, src, N, entry
    count = 0
    while sim.pc != HOME:
        sim.step()
        count += 1
    if bytes(sim.ram[dst:dst + N]) != data or sim.x[10] != dst:
        sys.exit(f"抄错了：dst = {dst:x}，src = {src:x}")
    return count


programs = [("逐个字节抄", from_asm(BYTES)), ("参考答案 sol/memcpy.s", from_asm(Path("sol/memcpy.s").read_text(encoding="utf-8"))),
            ("编译器自带的 C 库", from_libc(Path(sys.argv[1])))]
print("抄 1000 个字节，平均每个字节几条指令（各种对齐里最慢的一种）")
for name, program in programs:
    same = max(cost(program, DST + k, SRC + k) for k in range(4))
    diff = max(cost(program, DST + d, SRC + s) for d in range(4) for s in range(4) if d != s)
    print(f"  两个地址除以 4 的余数相同 {same / N:.2f}   余数不同 {diff / N:.2f}   {name}")

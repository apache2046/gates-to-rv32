"""用你写的模拟器运行一个程序（六步都做完之后）。

    python3 mysim.py ../isa/fact.s             .s 先汇编；.hex 直接装进存储器
    python3 mysim.py ../isa/fact.s --trace     每条指令打印一行
    --from sol   用参考答案          --regs   结束时打印全部寄存器          --max N   最多执行 N 条
    --mext       接上 mext.py，认识乘除法指令（最后那道练习做完之后）
"""
import sys
from pathlib import Path

from check import HERE, Build, rvasm, rvsim
from helper import SimError, Todo


def main() -> int:
    args = sys.argv[1:]
    path = Path(args[0])
    folder, mext = HERE / (args[args.index("--from") + 1] if "--from" in args else "ex"), "--mext" in args
    m = Build(folder, more="mext" if mext else "").m
    legal = m.legal_m if mext else m.legal
    limit = int(args[args.index("--max") + 1]) if "--max" in args else 1_000_000
    words = rvasm.assemble(path.read_text(encoding="utf-8"), filename=str(path)).words if path.suffix == ".s" else rvsim.read_hex(path)
    cpu, trace, count = m.Cpu(words), "--trace" in args, 0
    try:
        while not cpu.halted and count < limit:
            pc, before = cpu.pc, list(cpu.x)
            m.run(cpu, 1, legal)
            count += 1
            if trace:
                insn = int.from_bytes(cpu.ram[pc:pc + 4], "little")
                changed = "  ".join(f"{rvsim.ABI[r]} = {cpu.x[r]:08x}" for r in range(32) if cpu.x[r] != before[r])
                print(f"{count:6d}  {pc:08x}  {insn:08x}  {rvsim.disasm(insn, pc):<28} {changed}".rstrip())
    except SimError as e:
        print(f"你的模拟器停下来报告：{e}")
        return 2
    except Todo as e:
        print(f"{e} 还没有写：先做完六步（make ex-step1 … ex-step6），或者加上 SOL=1 看参考答案")
        return 2
    if cpu.uart:
        print(cpu.uart.decode("utf-8", "replace").rstrip("\n"))
    print(f"{'停机' if cpu.halted else '没有停机'}，pc = 0x{cpu.pc:08x}，共执行 {count} 条指令，a0 = {rvsim.s32(cpu.x[10])}")
    if "--regs" in args:
        print(rvsim.format_regs(cpu.x))
    return 0 if cpu.halted else 3


if __name__ == "__main__":
    sys.exit(main())

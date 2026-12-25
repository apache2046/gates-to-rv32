"""把 rvsim 当成一个库来用：运行 sum.s，只看哪几条指令改了 a0。"""
import sys

sys.path.insert(0, "../../tools")
import rvasm
import rvsim

sim = rvsim.Sim()
sim.load_words(rvasm.assemble(open("../isa/sum.s", encoding="utf-8").read()).words)
while not sim.halted:
    r = sim.step()                      # 执行一条，得到一份退休记录
    if r.rd == 10:                      # 这条指令写了 x10，也就是 a0
        print(f"第 {r.order:2d} 条  pc = {r.pc:#04x}  {rvsim.disasm(r.insn):<18} a0 = {r.rd_val}")

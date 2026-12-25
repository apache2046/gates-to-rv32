"""跑一个“逐步点亮”的小测试：处理器和模拟器各执行一遍同一个程序，一条一条地比（make step1 … step5 调用）。

用法：python3 steps/run.py --vvp build/step1.vvp steps/step1.s
程序开头可以写  # 初值 a0=100 a1=7  ，由测试台预先放进寄存器，模拟器也从同样的值开始。
"""
import argparse
import re
import subprocess
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[3] / "tools"))
import rvasm  # noqa: E402
import rvsim  # noqa: E402
from env import tool_env  # noqa: E402


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--vvp", required=True)
    ap.add_argument("--quiet", action="store_true", help="一致时只打印最后一行")
    ap.add_argument("src")
    a = ap.parse_args()
    text = Path(a.src).read_text(encoding="utf-8")
    words = rvasm.assemble(text, filename=a.src).words
    hexf = Path("build") / (Path(a.src).stem + ".hex")
    hexf.write_text("".join(f"{w:08x}\n" for w in words + [0] * (256 - len(words))))
    m = re.search(r"^# 初值 (.*)$", text, re.M)
    init = {rvsim.REG_INDEX[k]: int(v, 0) & rvsim.MASK for k, v in (t.split("=") for t in m.group(1).split())} if m else {}

    run = subprocess.run(["vvp", "-n", a.vvp, f"+hex={hexf}"] + [f"+r{r}={v:x}" for r, v in init.items()],
                         capture_output=True, text=True, env=tool_env())
    rows = [t.split()[1:] for t in run.stdout.split("\n") if t.startswith("S ")]
    if not rows:
        print("FAIL  仿真没有输出：\n" + (run.stdout + run.stderr)[-600:])
        return 1

    sim = rvsim.Sim()
    sim.load_words(words)
    for r, v in init.items():
        sim.x[r] = v
    if init and not a.quiet:
        print("初值：" + "  ".join(f"{rvsim.ABI[r]} = {rvsim.s32(v)}" for r, v in init.items()))
    n = 0
    for pc, insn, rd, val, addr, strb, wdata in rows:
        want = sim.step()
        got = f"{rvsim.ABI[int(rd)]} = {val}" if rd != "0" else ""
        ref = f"{rvsim.ABI[want.rd]} = {want.rd_val:08x}" if want.rd else ""
        if strb != "0000":
            got = f"mem[{addr}] = {wdata}，字节 {strb}"
        if want.mem_wmask:                            # 换算成总线上的样子：整个字的地址、通道、数据
            lane = want.mem_addr & 3
            mask = want.mem_wmask << lane & 15
            ref = f"mem[{want.mem_addr & ~3:08x}] = {{}}，字节 {mask:04b}"
            keep = "".join(wdata[2 * (3 - i):2 * (3 - i) + 2] if not mask >> i & 1 else f"{want.mem_wdata >> 8 * (i - lane) & 255:02x}" for i in (3, 2, 1, 0))
            ref = ref.format(keep)                    # 不写的通道上是什么都行，照抄处理器的
        same = pc == f"{want.pc:08x}" and got == ref
        if not a.quiet or not same:
            print(f"  {pc[-3:]}  {rvsim.disasm(int(insn, 16), int(pc, 16)) if 'x' not in insn else insn:<22} {got}".rstrip())
        if not same:
            print(f"  {want.pc:03x}  {rvsim.disasm(want.insn, want.pc):<22} {ref or '（不写寄存器）'}   ← 模拟器")
            print(f"FAIL  {Path(a.src).stem}：地址 {pc[-3:]} 的指令和模拟器不一致")
            return 1
        n += 1
        if sim.halted:
            print(f"PASS  {Path(a.src).stem}：{n} 条指令，和模拟器逐条一致")
            return 0
    print(f"FAIL  {Path(a.src).stem}：跑了 {n} 个周期还没有遇到 ebreak")
    return 1


if __name__ == "__main__":
    sys.exit(main())

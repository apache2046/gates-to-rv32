"""把一份设计综合成门级网表：只用与、或、非、异或门和最普通的 D 触发器。

    python3 -B gate.py 设计.sv 顶层名 输出.v

带复位、带使能的触发器都拆开，复位和使能变成触发器前面的门。这样网表里没有一个 if，x 会怎么走一目了然。
"""
import sys

from lab import run


def synth(src, top, out):
    code, text = run(["yosys", "-q", "-p", f"read_verilog -sv {src}; synth -top {top} -flatten; dfflegalize -cell $_DFF_P_ x; techmap; "
          f"abc -g AND,OR,XOR; opt_clean -purge; write_verilog -noattr {out}"])
    if "initialized D flip-flops" in text:
        sys.exit(f"FAIL  {src} 里有寄存器靠声明时的初值或者 initial。芯片上的触发器没有初值，这样的网表做不出来，要用复位给它一个值")
    if code:
        sys.exit(f"{text}\nFAIL  {src} 没有综合通过")


if __name__ == "__main__":
    synth(*sys.argv[1:4])

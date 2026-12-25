"""练习 nopper：给一段汇编程序垫上 nop，让它在朴素的流水线（FORWARD=0 STALL=0 FLUSH=0）上也能算对。

检查：make ex-nopper（它会读入几个程序，调用下面的 pad，再真的拿到处理器上去跑）。垫好的程序在 build/pad_*.s。
"""


def pad(prog: list) -> list:
    """prog 是一个程序，按源文件里的先后。里面有两种东西：
        标号    字符串，例如 "loop:"
        指令    有这几个属性：
                x.text     原文，例如 "add   a0, a0, t0"
                x.reads    要读的寄存器编号，一个集合，不含 x0，例如 {10, 5}
                x.writes   写的寄存器编号，不写就是 0，例如 10
                x.jumps    是不是分支或跳转
    返回新的列表：原来的东西一样不少、次序不变，在需要的地方插入字符串 "nop"。
    """
    out = []
    for x in prog:
        if isinstance(x, str):        # 标号
            out.append(x)
            continue
        # 在这里算一算：x 要读的寄存器，最近一次是几条指令之前写的？不够 4 条就垫 nop
        out.append(x)
        # 在这里想一想：x 如果是分支或跳转，它后面两个位置上的指令一定会被执行
    return out

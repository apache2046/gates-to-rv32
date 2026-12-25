"""练习 nopper 的参考答案。"""


def pad(prog: list) -> list:
    out: list = []
    n = 0                                      # 已经放了几条指令（标号不算）
    wrote: dict[int, int] = {}                 # 寄存器 → 最近一次是第几条写的
    # 跳转指令写的寄存器，也就是返回地址
    linked = {x.writes for x in prog if not isinstance(x, str) and x.jumps} - {0}
    entry = False                              # 前面刚放过标号：可能有人跳到这里来
    for x in prog:
        if isinstance(x, str):
            out.append(x)
            entry = True
            continue
        # 数据 hazard：要读的寄存器至少是 4 条指令之前写的
        gap = max((4 - (n - wrote[r]) for r in x.reads if r in wrote), default=0)
        # 跳到这里来的那条 jal 离得只有 3 条：如果这条指令要读它写的返回地址，还得再垫一条
        if entry and x.reads & linked:
            gap = max(gap, 1)
        for _ in range(gap):
            out.append("nop")
            n += 1
        out.append(x)
        if x.writes:
            wrote[x.writes] = n
        n += 1
        # 控制 hazard：后面两个位置一定会被执行，放 nop
        if x.jumps:
            out += ["nop", "nop"]
            n += 2
        entry = False
    return out

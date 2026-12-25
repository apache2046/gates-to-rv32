"""参考答案：取数指令的目的寄存器就是它自己的基址。

s 是执行一条指令前后的情况，和 tools/rvcover.py 里的一样：
    s.name                      指令的名字，例如 "lw"
    s.i.rd  s.i.rs1  s.i.rs2    寄存器的编号，0 – 31
    s.a  s.b                    执行之前，rs1 和 rs2 的值
g 是随机程序的生成器，就是 tools/rvgen.py 里的 Generator：
    g.temp()                    随便借一个可以改写的寄存器，返回名字，例如 "a3"
    g.offset(4)                 数据区里的一个位置，是相对 s0 的偏移，保证是 4 的倍数
    g.pick([…])                 从清单里随机挑一个
"""
LOADS = ["lb", "lbu", "lh", "lhu", "lw"]


def event(s) -> bool:
    return s.name in LOADS and s.i.rd == s.i.rs1 != 0


def block(g) -> list[str]:
    t, at = g.temp(), g.offset(4)
    near = 4 * g.pick(range(-8, 9))              # 偏移分成两份：一份先加进基址，一份留给取数指令
    return [f"addi {t}, s0, {at - near}", f"{g.pick(LOADS)} {t}, {near}({t})"]

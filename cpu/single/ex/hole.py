"""练习 hole：补上一个覆盖洞。补全下面两个函数。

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
    """这条指令是不是漏测的那种情形？"""
    return False


def block(g) -> list[str]:
    """一小段一定会碰到那种情形的指令，每行一条。"""
    return ["nop"]

"""练习：给一段直线代码排次序的小工具。检查：make ex-sched

schedule(block, branch) 收到循环体里的指令（不含末尾的分支），按你认为最快的先后排好再返回。
每条指令是一个对象 x，用得着的有：
    x.reads    要读的寄存器编号，集合，不含 x0          x.writes   写的寄存器编号，不写是 0
    x.load  x.store  x.mul   是不是取数、存数、乘除      x.late     结果要晚一个周期才有（取数和乘除）
    x.text     原文，只为打印
branch 是末尾的那条分支，也是这样的对象。不许增减指令，也不许改写。

检查分两步：五个真的循环，比结果，也比快慢；两百小段随便凑的指令，只比结果，那里两个指针指着同一个地方。
"""


def depends(a, b) -> bool:
    """a 在前、b 在后。它们的先后换不得，就返回 True。"""
    return True                                      # 补：四种情形。现在谁也不许动


def schedule(block, branch):
    return list(block)                               # 补：现在原样返回

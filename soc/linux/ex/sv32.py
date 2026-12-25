"""练习 sv32：在页表里查一个虚拟地址。带 MMU 的处理器，取每条指令、每次访存都要先做完这件事（或者从 TLB 里找到以前查过的结果）。

translate(read, root, va, access, user) 的参数：
    read(pa)   从物理地址 pa 读一个 32 位的字（一定是 4 的倍数）
    root       根页表在哪一个物理页：它的物理地址是 root × 4096（也就是 satp 的低 22 位）
    va         32 位的虚拟地址
    access     'r' 读、'w' 写、'x' 取指
    user       True = U 模式，False = S 模式（SUM = 0：S 模式不能碰给用户用的页）
返回物理地址；不允许就 raise PageFault。

页表项（PTE）：第 0 位 V，1 R，2 W，3 X，4 U，5 G，6 A，7 D，8 – 9 留给软件，10 – 31 是物理页号 PPN。
    R、W、X 全是 0：指向下一级页表。  R = 0 而 W = 1：保留的组合，算错。
    在第一级就遇到 R 或 X 为 1 的项：这是一个 4 MiB 的大页，PPN 的低 10 位必须全是 0，否则算错。
    A = 0，或者要写而 D = 0：算错，由内核去补上（规范允许的两种做法里的一种，叫 Svade）。
物理地址有 34 位，Python 的整数不会溢出，照算就行。
"""


class PageFault(Exception):
    pass


def translate(read, root, va, access, user):
    return va

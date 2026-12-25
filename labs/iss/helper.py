"""写模拟器要用的几样现成的东西。你不用改这个文件，但值得看一眼 Cpu 里有什么。"""

MASK = 0xFFFF_FFFF              # 32 个 1：把一个数截成 32 位，就和它做 &


class Cpu:
    """程序看得见的全部状态：寄存器、PC、存储器。"""

    def __init__(self, words=()):
        self.x = [0] * 32                       # 32 个寄存器，每个都是 0 到 2^32 - 1 的整数
        self.pc = 0                             # 正在执行的指令的地址
        self.next_pc = 0                        # 下一条的地址：平时是 pc + 4，跳转指令会改它
        self.ram = bytearray(64 * 1024)         # 64 KiB 存储器，一个元素就是一个字节
        self.halted = False                     # 执行过 ebreak 了吗
        self.uart = bytearray()                 # 程序往串口写的字节
        for i, word in enumerate(words):        # 把程序从地址 0 开始放好，小端序
            self.ram[4 * i:4 * i + 4] = word.to_bytes(4, "little")


class SimError(Exception):
    """程序做了不该做的事（非法指令、地址越界……），模拟器停下来报告。"""


class Todo(Exception):
    """这里还没有写。"""


def todo(name):
    """占位：骨架里每一处要你写的地方都调用它。写好以后把这一行删掉。"""
    raise Todo(name)

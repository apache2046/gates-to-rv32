"""第 4 步：取数和存数。检查：make ex-step4"""
from step3 import *

DEVICES = {}                    # 地址 → 收下一个字节的函数。现在是空的，第 5 步把串口接进来


def check_address(cpu, addr, size):
    """addr 要是 size 的倍数，而且整个落在存储器里，否则 raise SimError(说明)。
    说明里写上地址，以后调试程序时会感谢自己。"""
    todo("check_address")


def load(cpu, addr, size):
    """从 addr 起读 size 个字节（1、2 或 4），小端序，返回不带符号的数。先 check_address。"""
    todo("load")


def store(cpu, addr, size, value):
    """把 value 的低 size 个字节写到 addr 起的地方，小端序。旁边的字节一个都不能动。先 check_address。"""
    todo("store")


def op_load(cpu, insn):
    """lb(0)、lh(1)、lw(2) 做符号扩展；lbu(4)、lhu(5) 高位补 0。括号里是 funct3，它的低两位是大小：1 << 0、1、2。
    地址 = rs1 + 立即数，要截成 32 位。"""
    todo("op_load")


def op_store(cpu, insn):
    """sb(0)、sh(1)、sw(2)。地址 = rs1 + 立即数（是 S 型），要截成 32 位。
    地址如果登记在 DEVICES 里，就调用 DEVICES[addr](cpu, 最低的一个字节)，不碰存储器；否则用 store。"""
    todo("op_store")


EXEC[LOAD] = op_load
EXEC[STORE] = op_store

"""第 4 步：取数和存数。检查：make ex-step4"""
from step3 import *

DEVICES = {}                    # 地址 → 收下一个字节的函数。现在是空的，第 5 步把串口接进来


def check_address(cpu, addr, size):
    """addr 要是 size 的倍数，而且整个落在存储器里，否则 raise SimError(说明)。"""
    if addr % size != 0:
        raise SimError(f"地址 0x{addr:08x} 没有按 {size} 个字节对齐")
    if addr + size > len(cpu.ram):
        raise SimError(f"地址 0x{addr:08x} 不在存储器里")


def load(cpu, addr, size):
    """从 addr 起读 size 个字节（1、2 或 4），小端序，返回不带符号的数。"""
    check_address(cpu, addr, size)
    value = 0
    for i in range(size):
        value |= cpu.ram[addr + i] << (8 * i)
    return value


def store(cpu, addr, size, value):
    """把 value 的低 size 个字节写到 addr 起的地方，小端序。旁边的字节一个都不能动。"""
    check_address(cpu, addr, size)
    for i in range(size):
        cpu.ram[addr + i] = value >> (8 * i) & 0xFF


def op_load(cpu, insn):
    """lb(0)、lh(1)、lw(2) 做符号扩展；lbu(4)、lhu(5) 高位补 0。括号里是 funct3。"""
    rd, funct3, rs1, _ = fields(insn)
    addr = (cpu.x[rs1] + imm_i(insn)) & MASK
    size = 1 << (funct3 & 3)
    value = load(cpu, addr, size)
    if funct3 < 4:
        value = sign_extend(value, 8 * size)
    set_reg(cpu, rd, value)


def op_store(cpu, insn):
    """sb(0)、sh(1)、sw(2)。地址登记在 DEVICES 里，就把最低的字节交给那个设备。"""
    _, funct3, rs1, rs2 = fields(insn)
    addr = (cpu.x[rs1] + imm_s(insn)) & MASK
    if addr in DEVICES:
        DEVICES[addr](cpu, cpu.x[rs2] & 0xFF)
    else:
        store(cpu, addr, 1 << funct3, cpu.x[rs2])


EXEC[LOAD] = op_load
EXEC[STORE] = op_store

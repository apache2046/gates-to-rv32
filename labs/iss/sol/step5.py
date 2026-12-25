"""第 5 步：非法指令、停机和串口。检查：make ex-step5"""
from step4 import *

ECALL, EBREAK = 0x0000_0073, 0x0010_0073


def legal(insn):
    """这 32 位是不是 RV32I 的一条指令？funct3、funct7 也要对得上。"""
    opcode, funct3, funct7 = bits(insn, 6, 0), bits(insn, 14, 12), bits(insn, 31, 25)
    if opcode == OP_REG:
        return funct7 == 0 or funct7 == 0b0100000 and funct3 in (0, 5)
    if opcode == OP_IMM:
        if funct3 == 1:
            return funct7 == 0
        if funct3 == 5:
            return funct7 in (0, 0b0100000)
        return True
    if opcode == BRANCH:
        return funct3 not in (2, 3)
    if opcode == LOAD:
        return funct3 in (0, 1, 2, 4, 5)
    if opcode == STORE:
        return funct3 in (0, 1, 2)
    if opcode in (JALR, FENCE):
        return funct3 == 0
    if opcode == SYSTEM:
        return insn in (ECALL, EBREAK)
    return opcode in (LUI, AUIPC, JAL)


def op_system(cpu, insn):
    """ebreak：停机，pc 留在原地。ecall：没有操作系统可以帮忙，报错。"""
    if insn == EBREAK:
        cpu.halted = True
        cpu.next_pc = cpu.pc
    else:
        raise SimError("ecall：这台机器上没有操作系统")


def op_fence(cpu, insn):
    """只有一个处理器，每条指令都做完才做下一条：fence 什么都不用做。"""


def uart_write(cpu, byte):
    """程序往串口写了一个字节：收进 cpu.uart。"""
    cpu.uart.append(byte)


def run(cpu, limit=1_000_000, ok=legal):
    """执行到停机，或者执行满 limit 条；返回执行了几条。每条先用 ok(insn) 问合不合法。"""
    count = 0
    while not cpu.halted and count < limit:
        insn = fetch(cpu)
        if not ok(insn):
            raise SimError(f"pc = 0x{cpu.pc:08x}：非法指令 0x{insn:08x}")
        step(cpu)
        count += 1
    return count


EXEC[SYSTEM] = op_system
EXEC[FENCE] = op_fence
DEVICES[0x1000_0000] = uart_write

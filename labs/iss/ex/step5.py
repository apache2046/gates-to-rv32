"""第 5 步：非法指令、停机和串口。检查：make ex-step5"""
from step4 import *

ECALL, EBREAK = 0x0000_0073, 0x0010_0073


def legal(insn):
    """这 32 位是不是 RV32I 的一条指令？是返回 True，不是返回 False。只看操作码不够，funct3、funct7 也要对得上：
      OP_REG   funct7 只能是 0000000；funct3 是 0（sub）或 5（sra）时还可以是 0100000
      OP_IMM   funct3 = 1（slli）时 funct7 必须是 0000000；funct3 = 5 时是 0000000（srli）或 0100000（srai）；其余都合法
      BRANCH   funct3 不能是 2、3           LOAD  funct3 只有 0 1 2 4 5        STORE  funct3 只有 0 1 2
      JALR、FENCE   funct3 是 0             SYSTEM  只有 ECALL 和 EBREAK 两种，整个 32 位都要相同
      LUI、AUIPC、JAL  总是合法             别的操作码都不合法"""
    todo("legal")


def op_system(cpu, insn):
    """ebreak：cpu.halted 设成 True，pc 留在原地（next_pc = pc）。ecall：没有操作系统可以帮忙，raise SimError(说明)。"""
    todo("op_system")


def op_fence(cpu, insn):
    """fence 管的是多个处理器之间的次序。这里只有一个，而且每条指令都做完才做下一条：什么都不用做。"""


def uart_write(cpu, byte):
    """程序往串口写了一个字节：添到 cpu.uart 的末尾（bytearray 有 append）。"""
    todo("uart_write")


def run(cpu, limit=1_000_000, ok=legal):
    """一直执行到停机，或者执行满 limit 条；返回执行了几条。
    每条指令执行之前，先取出来问一问 ok(insn)：不合法就 raise SimError(说明)，说明里写上 pc 和机器码。"""
    todo("run")


EXEC[SYSTEM] = op_system
EXEC[FENCE] = op_fence
DEVICES[0x1000_0000] = uart_write

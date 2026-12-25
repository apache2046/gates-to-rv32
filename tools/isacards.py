#!/usr/bin/env python3
"""isacards —— RV32 指令卡：查一条指令，或者把全部卡片核对一遍。附录《RV32 指令卡》就是由它生成的。

    python3 tools/isacards.py addi              这条指令的编码、含义、例子、容易错的地方
    python3 tools/isacards.py 0xffe50513        这个机器码是哪条指令，各个字段是多少
    python3 tools/isacards.py --list            全部指令的名字
    python3 tools/isacards.py --check           核对全部卡片
    python3 tools/isacards.py --selftest        故意写错几处，看 --check 抓不抓得住

编码不是手写的：来自 RISC-V 官方的数据 riscv-opcodes（src/gens/rv32ref_opcodes/，固定的提交，出处见 SOURCE.txt）。
含义那一行也不只是给人看的：它是一种很小的语言，--check 用随机数真的执行它，和指令集模拟器 rvsim 的结果比较
（Zbb 的 17 条 rvsim 没有，和官方的 Sail 模型比较）。写法和 SystemVerilog 相近：
    rs1 rs2           寄存器里的数，32 位，当无符号数          signed(x)   当有符号数
    x[15:0]           取其中几位                              {a, b}      拼起来，a 在高位
    sext(x) zext(x)   按符号位扩展、补 0 扩展到 32 位          >> 和 >>>   右移，高位补 0 和补符号位
    mem8[a] mem16[a] mem32[a]   地址 a 处的 1、2、4 个字节      c ? a : b   c 成立得 a，否则得 b
    ones(x)           1 的个数                                high1(x) low1(x)   最高、最低的那个 1 在第几位
没有写到 pc 的，执行完接着做下一条。结果都只留低 32 位。
"""
from __future__ import annotations

import argparse
import json
import re
import subprocess
import sys
import tempfile
from dataclasses import dataclass, field
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "tools"))
import rv_rvc  # noqa: E402
import rvasm  # noqa: E402
import rvsim  # noqa: E402
from env import riscv_prefix, tool_env, which  # noqa: E402

DATA = ROOT / "src" / "gens" / "rv32ref_opcodes"
MASK = 0xFFFF_FFFF

# ================================================================== 一、卡片
# 组：标识、标题、属于哪个扩展。卡片：名字、含义（@ 开头的是文字，不能执行）、例子、容易错的地方
GROUPS = [
    ("alui", "和常数运算", "RV32I", [
        ("addi", "rd = rs1 + imm", "addi a0, a0, -2", "立即数只有 12 位：−2048 到 2047。没有 `subi`，减 2 就写加 −2。结果超出 32 位时悄悄绕回去，没有任何标志。"),
        ("slti", "rd = signed(rs1) < imm ? 1 : 0", "slti t0, a0, 10", "有符号比较。结果是 0 或 1，不是全 1。"),
        ("sltiu", "rd = rs1 < unsigned(imm) ? 1 : 0", "sltiu t0, a0, 1", "立即数先按符号扩展，再当无符号数：写 −1 是和 0xFFFFFFFF 比。和 1 比就是问“等于 0 吗”（伪指令 `seqz`）。"),
        ("xori", "rd = rs1 ^ imm", "xori a0, a0, -1", "和 −1 异或就是按位取反（伪指令 `not`）。"),
        ("ori", "rd = rs1 | imm", "ori a0, a0, 0x40", "把某几位置 1。立即数按符号扩展：写成负数时，高 20 位也全变成 1。"),
        ("andi", "rd = rs1 & imm", "andi a0, a0, 15", "取最低几位。掩码大于 2047 时放不下：先用 `li` 装进寄存器，再用 `and`。"),
        ("slli", "rd = rs1 << shamt", "slli t0, t0, 2", "移位量是 0 到 31 的常数。左移 n 位等于乘以 2 的 n 次方，移出去的高位就丢了。"),
        ("srli", "rd = rs1 >> shamt", "srli t0, t0, 4", "高位补 0。有符号数不要用它做除法：负数会变成很大的正数。"),
        ("srai", "rd = signed(rs1) >>> shamt", "srai t0, t0, 1", "高位补符号位。负数是向负无穷取整：−7 移 1 位得 −4，而 `div` 得 −3。"),
    ]),
    ("alur", "寄存器之间运算", "RV32I", [
        ("add", "rd = rs1 + rs2", "add a0, a1, a2", "没有进位标志。做 64 位加法时，用 `sltu` 比较“和”与其中一个加数，就得到进位。"),
        ("sub", "rd = rs1 - rs2", "sub a0, a1, a2", "是 rs1 减 rs2，次序写反结果就变号。没有立即数的形式。"),
        ("sll", "rd = rs1 << rs2[4:0]", "sll a0, a0, t0", "只看 rs2 的低 5 位：rs2 是 32 时等于没移，不会得到 0。"),
        ("slt", "rd = signed(rs1) < signed(rs2) ? 1 : 0", "slt t0, a0, a1", "只有“小于”。要“大于”，就交换两个操作数。"),
        ("sltu", "rd = rs1 < rs2 ? 1 : 0", "sltu t0, zero, a0", "按无符号数比。rs1 写 `zero` 就是问“不等于 0 吗”（伪指令 `snez`）。"),
        ("xor", "rd = rs1 ^ rs2", "xor t0, a0, a1", "相同的位得 0，不同的位得 1。结果是 0，就说明两个数相等。"),
        ("srl", "rd = rs1 >> rs2[4:0]", "srl t0, s1, s2", "高位补 0。同样只看 rs2 的低 5 位。"),
        ("sra", "rd = signed(rs1) >>> rs2[4:0]", "sra a0, a0, t0", "高位补符号位。和 `srl` 的机器码只差第 30 位。"),
        ("or", "rd = rs1 | rs2", "or a0, a0, t0", "常用来把几段不重叠的位拼成一个字。"),
        ("and", "rd = rs1 & rs2", "and a0, a0, t0", "想清掉掩码里的位，要先用 `not` 把掩码取反。Zbb 里有一步做完的 `andn`。"),
    ]),
    ("upper", "装入高位", "RV32I", [
        ("lui", "rd = imm20 << 12", "lui a0, 0x12345", "写的是高 20 位本身：例子得到 0x12345000。低 12 位由后面的 `addi` 补，它是有符号的，所以低位不小于 0x800 时高位要先加 1。写 `li`，让汇编器去算。"),
        ("auipc", "rd = pc + (imm20 << 12)", "auipc t0, 0x1", "加的是这条指令自己的地址。后面配 `addi`、`lw` 或 `jalr`，能到达 32 位地址空间的任何地方：`la` 和 `call` 就是这样展开的。"),
    ]),
    ("load", "取数", "RV32I", [
        ("lb", "rd = sext(mem8[rs1 + imm])", "lb t0, -1(a0)", "按符号位扩展。读字符要用 `lbu`：0x80 以上的字节，`lb` 读出来是负数。"),
        ("lh", "rd = sext(mem16[rs1 + imm])", "lh t0, 2(a0)", "地址必须是 2 的倍数，否则引发异常 4。"),
        ("lw", "rd = mem32[rs1 + imm]", "lw ra, 12(sp)", "地址必须是 4 的倍数，否则引发异常 4。读出的数下一条就要用时，五级流水停 1 个周期。"),
        ("lbu", "rd = zext(mem8[rs1 + imm])", "lbu t1, 0(t0)", "高 24 位补 0。读字符、读字节数组用它。"),
        ("lhu", "rd = zext(mem16[rs1 + imm])", "lhu t1, 0(t0)", "高 16 位补 0。地址必须是 2 的倍数。"),
    ]),
    ("store", "存数", "RV32I", [
        ("sb", "mem8[rs1 + imm] = rs2[7:0]", "sb t0, 0(s0)", "只写 1 个字节，旁边的 3 个字节不动。左边的寄存器是要存的数，不是目的地。"),
        ("sh", "mem16[rs1 + imm] = rs2[15:0]", "sh t0, 2(s0)", "地址必须是 2 的倍数，否则引发异常 6。"),
        ("sw", "mem32[rs1 + imm] = rs2", "sw ra, 12(sp)", "地址必须是 4 的倍数，否则引发异常 6。写法和 `lw` 一样，数据流动的方向相反。"),
    ]),
    ("branch", "分支", "RV32I", [
        ("beq", "if (rs1 == rs2) pc = pc + imm", "beq a0, a1, . + 8", "目标离自己不能超过 ±4 KiB。更远的时候反过来写：用 `bne` 跳过一条 `j`。"),
        ("bne", "if (rs1 != rs2) pc = pc + imm", "bne t0, zero, . - 12", "循环末尾最常见的一条：计数器还不是 0，就跳回去（伪指令 `bnez`）。"),
        ("blt", "if (signed(rs1) < signed(rs2)) pc = pc + imm", "blt t0, a1, . - 16", "有符号比较。比较地址要用 `bltu`：0x80000000 以上的地址，当有符号数是负的。"),
        ("bge", "if (signed(rs1) >= signed(rs2)) pc = pc + imm", "bge a0, zero, . + 8", "大于*或等于*。循环多转或者少转一圈，先查 `blt` 和 `bge` 有没有选错。"),
        ("bltu", "if (rs1 < rs2) pc = pc + imm", "bltu t0, t1, . - 12", "检查数组下标只要一条：`bltu i, n, ok`。i 是负数时，当无符号数看非常大，同样不成立。"),
        ("bgeu", "if (rs1 >= rs2) pc = pc + imm", "bgeu a0, a1, . + 12", "和 `bltu` 正好相反。没有 `bgt`、`ble` 这样的真指令：它们是交换了两个操作数的伪指令。"),
    ]),
    ("jump", "跳转", "RV32I", [
        ("jal", "rd = pc + 4;  pc = pc + imm", "jal ra, . + 2048", "目标离自己不能超过 ±1 MiB。只写目标时 rd 是 `ra`；不要返回地址就写伪指令 `j`。"),
        ("jalr", "t = rs1 + imm;  rd = pc + 4;  pc = t & ~1", "jalr zero, 0(ra)", "目标是 rs1 + imm，和 pc 没有关系；最低位会被清成 0。例子就是伪指令 `ret`。"),
    ]),
    ("env", "其他", "RV32I", [
        ("fence", "@前面的 pred 类访存，都排在后面的 succ 类访存之前", "fence rw, w", "字母是 i 设备输入、o 设备输出、r 读、w 写；`fm`、`rs1`、`rd` 都填 0。只有一个核、访存又按次序做的机器用不到；有别的核或设备也在看同一块存储器时，少了它，对方看到的次序可能不对。"),
        ("ecall", "mcause = priv == M ? 11 : 8;  mepc = pc;  pc = mtvec & ~3", "ecall", "`mepc` 是 `ecall` 自己的地址：handler 返回之前要加 4，否则又回到 `ecall`。系统调用的编号按惯例放在 `a7`。"),
        ("ebreak", "mcause = 3;  mepc = pc;  pc = mtvec & ~3", "ebreak", "调试器用它做断点。在书里的小机器上它不引发异常，而是停机。"),
    ]),
    ("muldiv", "乘法和除法", "M", [
        ("mul", "rd = (rs1 * rs2)[31:0]", "mul a0, a0, a1", "有符号、无符号都用它：乘积的低 32 位是一样的。要 64 位的积，再配一条取高位的。"),
        ("mulh", "rd = (signed(rs1) * signed(rs2))[63:32]", "mulh a1, a2, a3", "两个都当有符号数。要 64 位的积时先写它，后写 `mul`，操作数次序相同：有的处理器会把两条合成一次乘法。"),
        ("mulhsu", "rd = (signed(rs1) * rs2)[63:32]", "mulhsu a1, a2, a3", "rs1 有符号，rs2 无符号，次序不能换。多个字的有符号乘法才用得到。"),
        ("mulhu", "rd = (rs1 * rs2)[63:32]", "mulhu a1, a2, a3", "两个都当无符号数。编译器把“除以常数”换成乘法时，用的就是它。"),
        ("div", "rd = rs2 == 0 ? -1 : signed(rs1) / signed(rs2)", "div a0, a0, a1", "向 0 取整：−7 除以 2 得 −3。除以 0 不引发异常，得 −1；−2147483648 除以 −1 还是 −2147483648。"),
        ("divu", "rd = rs2 == 0 ? 0xFFFFFFFF : rs1 / rs2", "divu a0, a0, a1", "除以 0 得 0xFFFFFFFF。除数是 2 的幂时用 `srli`，快得多。"),
        ("rem", "rd = rs2 == 0 ? rs1 : signed(rs1) % signed(rs2)", "rem a0, a0, a1", "余数的符号跟着被除数：−7 除以 2 余 −1。除以 0 得被除数。"),
        ("remu", "rd = rs2 == 0 ? rs1 : rs1 % rs2", "remu a0, a0, a1", "除以 0 得被除数。除数是 2 的幂时用 `andi`。"),
    ]),
    ("atomic", "原子操作", "A", [
        ("lr.w", "rd = mem32[rs1];  reserved = rs1", "lr.w t0, (a0)", "`reserved` 是预约的地址。和 `sc.w` 成对用，中间只放几条普通运算，不要再访问存储器，否则预约可能总是失效。括号前面不能写偏移。"),
        ("sc.w", "rd = reserved == rs1 ? 0 : 1;  if (reserved == rs1) mem32[rs1] = rs2;  reserved = none", "sc.w t1, t0, (a0)", "0 是*成功*，1 是失败，和直觉相反。失败很正常，要跳回 `lr.w` 重试。"),
        ("amoswap.w", "t = mem32[rs1];  mem32[rs1] = rs2;  rd = t", "amoswap.w.aq t0, t1, (a0)", "做自旋锁：换 1 进去，换出来是 0 就抢到了。加锁写 `.aq`，放锁写 `.rl`。"),
        ("amoadd.w", "t = mem32[rs1];  mem32[rs1] = t + rs2;  rd = t", "amoadd.w a0, a1, (a2)", "rd 得到的是*加之前*的值。只想加、不要旧值，rd 写 `zero`。"),
        ("amoxor.w", "t = mem32[rs1];  mem32[rs1] = t ^ rs2;  rd = t", "amoxor.w a0, a1, (a2)", "翻转 rs2 里是 1 的那几位。"),
        ("amoand.w", "t = mem32[rs1];  mem32[rs1] = t & rs2;  rd = t", "amoand.w a0, a1, (a2)", "清 0 的是 rs2 里*是 0* 的那几位：掩码要先取反。"),
        ("amoor.w", "t = mem32[rs1];  mem32[rs1] = t | rs2;  rd = t", "amoor.w a0, a1, (a2)", "把 rs2 里是 1 的那几位置 1。看 rd，就知道是不是自己先置上的。"),
        ("amomin.w", "t = mem32[rs1];  mem32[rs1] = signed(t) < signed(rs2) ? t : rs2;  rd = t", "amomin.w a0, a1, (a2)", "留下较小的，有符号。第二个操作数是数据，第三个才是地址。"),
        ("amomax.w", "t = mem32[rs1];  mem32[rs1] = signed(t) > signed(rs2) ? t : rs2;  rd = t", "amomax.w a0, a1, (a2)", "留下较大的，有符号。"),
        ("amominu.w", "t = mem32[rs1];  mem32[rs1] = t < rs2 ? t : rs2;  rd = t", "amominu.w a0, a1, (a2)", "留下较小的，无符号。"),
        ("amomaxu.w", "t = mem32[rs1];  mem32[rs1] = t > rs2 ? t : rs2;  rd = t", "amomaxu.w a0, a1, (a2)", "留下较大的，无符号。"),
    ]),
    ("csr", "读写 CSR", "Zicsr", [
        ("csrrw", "t = csr;  csr = rs1;  rd = t", "csrrw t0, mscratch, t0", "一步里读出旧值、写进新值：例子把 `t0` 和 `mscratch` 对调，handler 开头常这样写。编号 0xC00 以上的 CSR 只读，写它引发异常 2。"),
        ("csrrs", "t = csr;  csr = t | rs1;  rd = t", "csrrs a0, mcause, zero", "rs1 里是 1 的位置 1，别的位不动。rs1 写 `zero` 就只读不写（伪指令 `csrr`）。"),
        ("csrrc", "t = csr;  csr = t & ~rs1;  rd = t", "csrrc zero, mie, t0", "rs1 里是 1 的位清 0，别的位不动。"),
        ("csrrwi", "t = csr;  csr = uimm;  rd = t", "csrrwi zero, mscratch, 0", "立即数只有 5 位：0 到 31，高位补 0。"),
        ("csrrsi", "t = csr;  csr = t | uimm;  rd = t", "csrrsi zero, mstatus, 8", "只能动最低 5 位。打开中断（第 3 位）正好够；`MPP` 在第 11、12 位，就够不着。"),
        ("csrrci", "t = csr;  csr = t & ~uimm;  rd = t", "csrrci a0, mstatus, 8", "关中断的标准写法：同一条指令里拿到旧值，之后好还原。"),
    ]),
    ("fencei", "指令与数据同步", "Zifencei", [
        ("fence.i", "@之后取到的指令，一定看得见这个核之前写进存储器的内容", "fence.i", "程序改写了指令（装入程序、打断点）之后、跳过去执行之前，要有一条。它只管自己这个核。写着名字的几格都填 0。"),
    ]),
    ("priv", "特权指令", "特权级", [
        ("mret", "pc = mepc;  priv = MPP;  MIE = MPIE;  MPIE = 1;  MPP = U", "mret", "`MIE`、`MPIE`、`MPP` 是 `mstatus` 里的位。它不恢复通用寄存器，那是 handler 自己的事。第一次进 U 态也用它：先设好 `mepc` 和 `MPP`。"),
        ("wfi", "@停下来，等到有中断请求再往下走", "wfi", "醒不醒只看 `mie` 和 `mip`，和 `mstatus.MIE` 无关。规范允许它什么都不等，所以要放在循环里。"),
    ]),
    ("rvc", "压缩指令", "C", [
        ("c.addi4spn", "", "c.addi4spn a0, sp, 16", "取栈上一个变量的地址。"),
        ("c.lw", "", "c.lw a0, 4(a1)", "只有这 8 个寄存器能用，所以编译器爱把常用的指针放在 `a0` 到 `a5` 里。"), ("c.sw", "", "c.sw a0, 4(a1)", ""),
        ("c.nop", "", "c.nop", "立即数的位都是 0。不是 0 的编码也什么都不做，规范把它们留作给处理器的提示（HINT）。"), ("c.addi", "", "c.addi a0, -1", "rd 也是第一个加数，写一次就行。"),
        ("c.jal", "", "c.jal . + 256", "只有 RV32 有：在 RV64 里，同样的编码是另一条指令。返回地址是 pc + 2。"),
        ("c.li", "", "c.li a0, 7", "装入很小的常数；再大就得用 4 个字节的 `li`。"), ("c.addi16sp", "", "c.addi16sp sp, -64", "函数开头和结尾挪动 `sp`。和 `c.lui` 共用一种编码，靠 rd 是不是 2 区分。"),
        ("c.lui", "", "c.lui a0, 0x1", "rd 是 `sp` 的编码归了 `c.addi16sp`。"), ("c.srli", "", "c.srli a0, 4", ""), ("c.srai", "", "c.srai a0, 4", ""), ("c.andi", "", "c.andi a0, 15", "`andi a0, a0, 255` 的常数超出范围，压缩不了。"),
        ("c.sub", "", "c.sub a0, a1", "是 rd 减 rs2。"), ("c.xor", "", "c.xor a0, a1", ""), ("c.or", "", "c.or a0, a1", ""), ("c.and", "", "c.and a0, a1", ""),
        ("c.j", "", "c.j . - 64", "不留返回地址。目标再远，就得用 4 个字节的 `j`。"), ("c.beqz", "", "c.beqz a0, . + 32", "只能和 0 比。"), ("c.bnez", "", "c.bnez a0, . - 32", "只能和 0 比。"),
        ("c.slli", "", "c.slli t0, 2", "右移只能用 8 个寄存器，左移除了 `zero` 都行。"), ("c.lwsp", "", "c.lwsp ra, 12(sp)", "还原寄存器。基址只能是 `sp`，换来更大的偏移。"),
        ("c.jr", "", "c.jr ra", "例子就是压缩的 `ret`。"), ("c.mv", "", "c.mv a0, s0", "展开成 `add`，不是 `addi`。"), ("c.ebreak", "", "c.ebreak", "只有 2 个字节，所以调试器能拿它临时换掉任何一条指令。"),
        ("c.jalr", "", "c.jalr t0", "返回地址是 pc + 2，存进 `ra`。"), ("c.add", "", "c.add a0, a1", ""), ("c.swsp", "", "c.swsp ra, 12(sp)", "保存寄存器。"),
    ]),
    ("zbb", "位操作", "Zbb", [
        ("clz", "rd = rs1 == 0 ? 32 : 31 - high1(rs1)", "clz a0, a0", "从最高位往下数，有几个连着的 0。rs1 是 0 时得 32。"),
        ("ctz", "rd = rs1 == 0 ? 32 : low1(rs1)", "ctz a0, a0", "从最低位往上数，有几个连着的 0，也就是最低的 1 在第几位。"),
        ("cpop", "rd = ones(rs1)", "cpop a0, a0", "数 1 的个数。结果最大是 32，不是 31。"),
        ("min", "rd = signed(rs1) < signed(rs2) ? rs1 : rs2", "min a0, a0, a1", "有符号。省掉一次分支。"),
        ("minu", "rd = rs1 < rs2 ? rs1 : rs2", "minu a0, a0, a1", "无符号。"),
        ("max", "rd = signed(rs1) > signed(rs2) ? rs1 : rs2", "max a0, a0, a1", "有符号。先 `max` 再 `min`，两条就能把一个数夹在范围里。"),
        ("maxu", "rd = rs1 > rs2 ? rs1 : rs2", "maxu a0, a0, a1", "无符号。"),
        ("andn", "rd = rs1 & ~rs2", "andn a0, a0, t0", "取反的是 rs2：把掩码里是 1 的位清掉。"),
        ("orn", "rd = rs1 | ~rs2", "orn a0, a0, t0", "取反的同样是 rs2。"),
        ("xnor", "rd = ~(rs1 ^ rs2)", "xnor a0, a0, a1", "相同的位得 1。"),
        ("rol", "n = rs2[4:0];  rd = rs1 << n | rs1 >> (32 - n)", "rol a0, a0, t0", "从高位移出去的，从低位回来。没有 `roli`：左转 n 位就是右转 32 − n 位，写 `rori`。"),
        ("ror", "n = rs2[4:0];  rd = rs1 >> n | rs1 << (32 - n)", "ror a0, a0, t0", "从低位移出去的，从高位回来。"),
        ("rori", "rd = rs1 >> shamt | rs1 << (32 - shamt)", "rori a0, a0, 8", "移位量是常数的循环右移。"),
        ("rev8", "rd = {rs1[7:0], rs1[15:8], rs1[23:16], rs1[31:24]}", "rev8 a0, a0", "四个字节倒过来：大端和小端互换。字节里面的位不动。"),
        ("sext.b", "rd = sext(rs1[7:0])", "sext.b a0, a0", "没有它时要两条：左移 24 位，再算术右移 24 位。"),
        ("sext.h", "rd = sext(rs1[15:0])", "sext.h a0, a0", "没有它时要两条：左移 16 位，再算术右移 16 位。"),
        ("zext.h", "rd = zext(rs1[15:0])", "zext.h a0, a0", "对应字节的那条不用新指令：`andi a0, a0, 255` 就行（伪指令 `zext.b`）。"),
    ]),
]
# 规范里的章节（RISC-V Instruction Set Manual，已批准的 20260120 版）
SPEC = "20260120"
SITE = f"https://docs.riscv.org/reference/isa/v{SPEC}/"
CHAPTER = {
    "RV32I": ("第一卷 1.1", "RV32I 2.1", "unpriv/rv32.html"), "M": ("第一卷 11.1", "M 2.0", "unpriv/m-st-ext.html"), "A": ("第一卷 12.1", "A 2.1", "unpriv/a-st-ext.html"),
    "Zicsr": ("第一卷 5.1", "Zicsr 2.0", "unpriv/zicsr.html"), "Zicntr": ("第一卷 6.1", "Zicntr 2.0", "unpriv/counters.html"), "Zifencei": ("第一卷 4.1", "Zifencei 2.0", "unpriv/zifencei.html"), "C": ("第一卷 27.1", "C 2.0", "unpriv/c-st-ext.html"),
    "Zbb": ("第一卷 29.1.3", "Zbb 1.0.0", "unpriv/b-st-ext.html"), "特权级": ("第二卷 2.1", "Machine-Level ISA 1.13", "priv/machine.html"),
}

# ================================================================== 二、编码：读 riscv-opcodes
EXTENSIONS = ["rv_i", "rv32_i", "rv_m", "rv_a", "rv_zicsr", "rv_zifencei", "rv_system", "rv_zbb", "rv_zbkb", "rv32_zbkb", "rv32_zbb", "rv_c", "rv32_c"]
# 官方数据里字段的名字 → 卡片上写的
LABELS = {"imm12": "imm[11:0]", "imm12hi": "imm[11:5]", "imm12lo": "imm[4:0]", "bimm12hi": "imm[12|10:5]", "bimm12lo": "imm[4:1|11]", "imm20": "imm[31:12]", "jimm20": "imm[20|10:1|11|19:12]",
          "shamtw": "shamt", "zimm5": "uimm"}
OFFICIAL = {"zext.h": "zext.h.rv32", "rev8": "rev8.rv32", "rori": "rori.rv32"}         # 这几条在官方数据里带着 .rv32


@dataclass
class Code:
    """一条指令的编码：固定的位，和每一段的名字。"""
    size: int
    mask: int = 0
    match: int = 0
    parts: list[tuple[int, int, str]] = field(default_factory=list)          # (最高位, 最低位, 字段名；固定的位是空串)


def _arg_places() -> dict[str, tuple[int, int]]:
    rows = [re.split(r",\s*", t.strip()) for t in (DATA / "arg_lut.csv").read_text().split("\n") if t.strip()]
    return {r[0].strip('"'): (int(r[1]), int(r[2])) for r in rows}


def official_codes() -> dict[str, Code]:
    """官方数据里的全部指令：名字 → 编码。伪指令（$pseudo_op）也收，RV32 的移位就写在那里。"""
    places, out = _arg_places(), {}
    for ext in EXTENSIONS:
        for line in (DATA / "extensions" / ext).read_text().split("\n"):
            words = line.split("#")[0].split()
            if not words or words[0] == "$import":
                continue
            if words[0] == "$pseudo_op":
                words = words[2:]
            name, code, taken = words[0], Code(2 if words[0].startswith("c.") else 4), []
            for w in words[1:]:
                m = re.fullmatch(r"(\d+)(?:\.\.(\d+))?=(\w+)", w)
                if m:
                    hi, lo, v = int(m[1]), int(m[2] or m[1]), int(m[3], 0)
                    code.mask |= (1 << hi - lo + 1) - 1 << lo
                    code.match |= v << lo
                    taken.append((hi, lo, ""))
                else:
                    taken.append((*places[w], w))
            code.parts = sorted(taken, reverse=True)
            out.setdefault(name, code)
    return out


def tidy(code: Code) -> list[tuple[int, int, str]]:
    """把固定的位按习惯分段：opcode 是 6:0，funct5 是 31:27，寄存器和 funct3 的位置各自成段。"""
    out: list[tuple[int, int, str]] = []
    for hi, lo, name in code.parts:
        if not name and out and not out[-1][2] and out[-1][1] == hi + 1 and (hi, lo) in ((1, 0), (28, 27)):
            out[-1] = (out[-1][0], lo, "")
        elif not name and (hi, lo) == (19, 7):
            out += [(19, 15, ""), (14, 12, ""), (11, 7, "")]
        else:
            out.append((hi, lo, name))
    return out


# ================================================================== 三、含义：一种很小的语言
TOKEN = re.compile(r"\s*(>>>|<<|>>|==|!=|>=|<=|0x[0-9A-Fa-f]+|\d+|[A-Za-z_]\w*|[-+*/%&|^~<>?:=;,()\[\]{}])")
LEVELS = [["|"], ["^"], ["&"], ["==", "!="], ["<", ">", ">=", "<="], ["<<", ">>", ">>>"], ["+", "-"], ["*", "/", "%"]]          # 从松到紧，和 SystemVerilog 相同


def parse(text: str) -> list:
    """一行含义 → 语法树：[("=", 目标, 式子) 或 ("if", 条件, 语句), …]"""
    toks, at = [], 0
    while text[at:].strip():
        m = TOKEN.match(text, at)
        if not m:
            raise SyntaxError(f"看不懂 {text[at:]!r}")
        toks.append(m[1])
        at = m.end()
    toks.append("")
    pos = 0

    def take(want: str = "") -> str:
        nonlocal pos
        if want and toks[pos] != want:
            raise SyntaxError(f"{text!r}：这里应当是 {want!r}，而不是 {toks[pos]!r}")
        pos += 1
        return toks[pos - 1]

    def expr():
        cond = binary(0)
        if toks[pos] != "?":
            return cond
        take()
        yes = expr()
        take(":")
        return ("?", cond, yes, expr())

    def binary(level: int):
        if level == len(LEVELS):
            return unary()
        left = binary(level + 1)
        while toks[pos] in LEVELS[level]:
            op = take()
            left = (op, left, binary(level + 1))
        return left

    def unary():
        if toks[pos] in ("~", "-"):
            return ("u" + take(), unary())
        node = primary()
        while toks[pos] == "[":
            take()
            hi = int(take())
            take(":")
            node = ("slice", node, hi, int(take()))
            take("]")
        return node

    def primary():
        t = take()
        if t == "(":
            node = expr()
            take(")")
            return node
        if t == "{":
            items = [expr()]
            while toks[pos] == ",":
                take()
                items.append(expr())
            take("}")
            return ("concat", items)
        if re.match(r"\d", t):
            return ("num", int(t, 0))
        if re.fullmatch(r"mem(8|16|32)", t):
            take("[")
            node = expr()
            take("]")
            return ("mem", int(t[3:]), node)
        if toks[pos] == "(":
            take()
            node = expr()
            take(")")
            return ("call", t, node)
        if not re.match(r"[A-Za-z_]", t):
            raise SyntaxError(f"{text!r}：不该出现 {t!r}")
        return ("name", t)

    def statement():
        if toks[pos] == "if":
            take()
            take("(")
            cond = expr()
            take(")")
            return ("if", cond, statement())
        target = unary()
        take("=")
        return ("=", target, expr())

    out = [statement()]
    while toks[pos] == ";":
        take()
        out.append(statement())
    if toks[pos]:
        raise SyntaxError(f"{text!r}：后面多出 {toks[pos]!r}")
    return out


def width(node) -> int:
    if node[0] == "slice":
        return node[2] - node[3] + 1
    if node[0] == "mem":
        return node[1]
    raise SyntaxError("sext、zext 和拼接只能用在宽度明确的东西上")


def evaluate(node, env: dict, read) -> int | None:
    """算一个式子。数都是任意长的整数，写进寄存器时才截成 32 位。read(地址, 位数) 读存储器。"""
    kind = node[0]
    val = lambda n: evaluate(n, env, read)                              # noqa: E731
    if kind == "num":
        return node[1]
    if kind == "name":
        return env[node[1]]
    if kind == "?":
        return val(node[2]) if val(node[1]) else val(node[3])
    if kind == "slice":
        return val(node[1]) >> node[3] & (1 << node[2] - node[3] + 1) - 1
    if kind == "mem":
        return read(val(node[2]) & MASK, node[1])
    if kind == "concat":
        out = 0
        for n in node[1]:
            out = out << width(n) | val(n)
        return out
    if kind == "call":
        name, x = node[1], val(node[2])
        if name == "signed":
            return rvsim.sx(x, 32)
        if name == "unsigned":
            return x & MASK
        if name == "sext":
            return rvsim.sx(x, width(node[2]))
        if name == "zext":
            return x & (1 << width(node[2])) - 1
        if name == "ones":
            return bin(x & MASK).count("1")
        if name == "high1":
            return (x & MASK).bit_length() - 1
        if name == "low1":
            return (x & -x).bit_length() - 1
        raise SyntaxError(f"没有 {name}() 这个函数")
    if kind == "u~":
        return ~val(node[1]) & MASK
    if kind == "u-":
        return -val(node[1])
    a, b = val(node[1]), val(node[2])
    if kind in ("/", "%"):                                              # 向 0 取整；余数的符号跟着被除数
        q = abs(a) // abs(b) * (1 if (a < 0) == (b < 0) else -1)
        return q if kind == "/" else a - q * b
    return {"|": lambda: a | b, "^": lambda: a ^ b, "&": lambda: a & b, "==": lambda: int(a == b), "!=": lambda: int(a != b), "<": lambda: int(a < b), ">": lambda: int(a > b),
            ">=": lambda: int(a >= b), "<=": lambda: int(a <= b), "<<": lambda: a << b, ">>": lambda: (a & MASK) >> b, ">>>": lambda: a >> b,
            "+": lambda: a + b, "-": lambda: a - b, "*": lambda: a * b}[kind]()


def execute(tree: list, env: dict, read) -> dict:
    """按次序执行几条语句。返回改动过的名字 → 值；写存储器记在 "mem" 里：[(地址, 位数, 值), …]。"""
    env, out = dict(env), {"mem": []}

    def do(s) -> None:
        if s[0] == "if":
            if evaluate(s[1], env, read):
                do(s[2])
            return
        target, v = s[1], evaluate(s[2], env, read)
        if target[0] == "mem":
            out["mem"].append((evaluate(target[2], env, read) & MASK, target[1], v & (1 << target[1]) - 1))
        else:
            env[target[1]] = out[target[1]] = v & MASK if v is not None else None
    for s in tree:
        do(s)
    return out


# ================================================================== 四、把卡片拼起来
SYNTAX = {"R": "rd, rs1, rs2", "I": "rd, rs1, imm", "SH": "rd, rs1, shamt", "L": "rd, imm(rs1)", "S": "rs2, imm(rs1)", "B": "rs1, rs2, 目标", "U": "rd, imm20", "J": "rd, 目标", "CSR": "rd, csr, rs1",
          "CSRI": "rd, csr, uimm", "LR": "rd, (rs1)", "AMO": "rd, rs2, (rs1)", "FENCE": "pred, succ", "SYS": ""}
SHAPE = {"R": "R 型", "I": "I 型", "SH": "I 型", "L": "I 型", "S": "S 型", "B": "B 型", "U": "U 型", "J": "J 型", "CSR": "I 型", "CSRI": "I 型", "LR": "R 型", "AMO": "R 型", "FENCE": "I 型", "SYS": "I 型"}
UNARY = {"clz", "ctz", "cpop", "rev8", "sext.b", "sext.h", "zext.h"}


@dataclass
class Card:
    name: str
    group: str
    ext: str
    meaning: str            # 能执行的写法；文字的以 @ 开头；压缩指令是它展开成的那条
    example: str
    note: str
    kind: str               # rvasm 的操作数类型（R I SH L S B …）；压缩指令是 C
    operands: str
    code: Code
    limits: str = ""        # 压缩指令：寄存器和立即数的限制

    @property
    def shape(self) -> str:
        return "16 位" if self.kind == "C" else "I 型" if self.code.match & 0x7F == 0x13 else SHAPE[self.kind]         # clz 这样只有一个来源的，编码在 I 型里

    def encode(self, **f: int) -> int:
        """按官方数据的字段位置拼出机器码。f 里是 rd、rs1、rs2、imm、csr、uimm、pred、succ、aq、rl。"""
        v = self.code.match
        imm = f.get("imm", 0)
        whole = {"imm12": imm, "imm12hi": imm >> 5, "imm12lo": imm, "bimm12hi": (imm >> 12 & 1) << 6 | imm >> 5 & 63, "bimm12lo": (imm >> 1 & 15) << 1 | imm >> 11 & 1, "imm20": imm,
                 "jimm20": (imm >> 20 & 1) << 19 | (imm >> 1 & 1023) << 9 | (imm >> 11 & 1) << 8 | imm >> 12 & 255, "shamtw": imm, "zimm5": f.get("uimm", 0)}
        for hi, lo, name in self.code.parts:
            if name:
                v |= ((whole[name] if name in whole else f.get(name, 0)) & (1 << hi - lo + 1) - 1) << lo
        return v


def _rvc_card(name: str, codes: dict[str, Code]) -> tuple[str, str, Code, str]:
    """压缩指令：展开成什么、操作数、编码（各段的名字来自 rv_rvc.py，固定的位在 --check 里和官方数据核对）、限制。"""
    row = rv_rvc.BY_NAME[name]
    kind = rvasm.OPCODES[row.like][0]
    regs = [{"0": "zero", "1": "ra", "2": "sp"}.get(r, r) for r in row.regs]
    has = bool(row.imm)
    rd, rs1, rs2 = regs
    imm = ("uimm" if not row.signed else "imm") if has else "0"          # uimm：无符号，高位补 0
    full = {"R": f"{rd}, {rs1}, {rs2}", "I": f"{rd}, {rs1}, {imm}", "SH": f"{rd}, {rs1}, shamt", "L": f"{rd}, {imm}({rs1})", "S": f"{rs2}, {imm}({rs1})", "B": f"{rs1}, {rs2}, 目标", "U": f"{rd}, imm20",
            "J": f"{rd}, 目标", "SYS": ""}[kind]
    code, at = Code(2, row.mask, row.match), 16
    layout = next(t for t in rv_rvc.TABLE.strip().split("\n") if t.split(";")[0].strip() == name).split(";")[1].split()
    for piece in layout:
        n = len(piece) if re.fullmatch("[01]+", piece) else sum(int(a) - int(b or a) + 1 for a, b in re.findall(r"(\d+)(?::(\d+))?", piece[piece.index("["):])) if "[" in piece else 3 if "'" in piece else 5
        code.parts.append((at - 1, at - n, "" if re.fullmatch("[01]+", piece) else piece.replace("uimm", "shamt") if kind == "SH" else piece))
        at -= n
    operands = "" if name == "c.nop" else row.operands.replace("hi20", "imm20").replace("target", "目标")
    operands = re.sub(r"\bimm\b", "shamt" if kind == "SH" else imm, operands)
    small = [r.replace("'", "") for r in ("rd'", "rs1'", "rs2'") if any(r in p for p in layout) and r[:-1] in operands]
    official = [w for *_, w in codes[name].parts]                       # 官方数据的字段名里写着限制：nz 是立即数不能为 0，_n0 是寄存器不能是 x0，_n2 是还不能是 x2
    limits = []
    if small:
        limits.append(f"{'、'.join(small)} 只能是 x8 – x15")
    if has:
        lo, hi, step = row.limits()
        if name == "c.lui":
            limits.append("imm20 是 1 – 31，或 0xFFFE0 – 0xFFFFF")
        elif kind in ("B", "J"):
            limits.append(f"目标在 {lo} 到 +{hi} 字节之间".replace("-", "−"))
        elif name != "c.nop":
            nonzero = any(w.startswith("c_nz") for w in official)
            limits.append((f"{'shamt' if kind == 'SH' else imm} 在 {step if nonzero and lo == 0 else lo} 到 {hi} 之间" + (f"，是 {step} 的倍数" if step > 1 else "") + ("，不能是 0" if nonzero and lo else "")).replace("-", "−"))
    never: dict[str, list[str]] = {}
    for w in official:
        if m := re.fullmatch(r"(?:c_)?(rd|rs1|rs2)(?:_rs1)?_n([02])", w):
            never.setdefault("zero、sp" if m[2] == "2" else "zero", []).append(m[1])
    limits += [f"{'、'.join(r)} 不能是 {what}" for what, r in never.items()]
    return f"{row.like} {full}".strip() if name != "c.nop" else "addi zero, zero, 0", operands, code, "；".join(limits)


def cards() -> list[Card]:
    codes, out = official_codes(), []
    for gid, _, ext, rows in GROUPS:
        for name, meaning, example, note in rows:
            if ext == "C":
                like, operands, code, limits = _rvc_card(name, codes)
                out.append(Card(name, gid, ext, like, example, note, "C", operands, code, limits))
                continue
            code = codes[OFFICIAL.get(name, name)]
            kind = rvasm.OPCODES[name][0] if name in rvasm.OPCODES else "SH" if name == "rori" else "R"
            if name == "fence.i":
                kind = "SYS"
            out.append(Card(name, gid, ext, meaning, example, note, kind, "rd, rs1" if name in UNARY else SYNTAX[kind], code))
    return out


_CARDS: dict[str, Card] = {}


def by_name() -> dict[str, Card]:
    if not _CARDS:
        _CARDS.update({c.name: c for c in cards()})
    return _CARDS


def assemble(text: str, pc: int = 0) -> int:
    """例子的机器码。课程的汇编器不认识的（Zbb）由官方数据拼出来；--check 会拿 GNU as 核对两者。"""
    name = re.sub(r"\.(aq|rl|aqrl)$", "", text.split()[0])
    card = by_name()[name]
    if card.ext != "Zbb":
        if card.kind == "C":
            return int(rvasm.assemble(text + "\n", pc).listing[0][1])
        return rvasm.encode_one(text, pc)
    ops = [o.strip() for o in text.split(None, 1)[1].split(",")]
    reg = rvasm.REGISTERS
    return card.encode(rd=reg[ops[0]], rs1=reg[ops[1]], **({"imm": int(ops[2], 0)} if name == "rori" else {"rs2": reg[ops[2]]} if len(ops) > 2 else {}))


def find(raw: int) -> Card | None:
    """机器码 → 卡片。固定位最多的优先（c.addi16sp 先于 c.lui）。"""
    size = 4 if raw & 3 == 3 else 2
    if size == 2:
        c = rv_rvc.expand(raw) if raw < 1 << 16 else None
        return by_name().get(c.name) if c else None
    hits = [c for c in by_name().values() if c.code.size == 4 and raw & c.code.mask == c.code.match]
    return max(hits, key=lambda c: bin(c.code.mask).count("1"), default=None)


# ================================================================== 五、伪指令、CSR、异常、寄存器
PSEUDO_USE = {           # 伪指令：一组一行，(写法, 用途)
    "常数和地址": [("li a0, 5", "装入常数，12 位放得下"), ("li a0, 0x12345678", "装入任意的 32 位常数"), ("la a0, there", "装入标号的地址"), ("nop", "什么也不做")],
    "运算": [("mv a0, a1", "复制"), ("not a0, a1", "按位取反"), ("neg a0, a1", "取相反数"), ("zext.b a0, a1", "只留最低的字节")],
    "比较，得到 0 或 1": [("seqz a0, a1", "等于 0 吗"), ("snez a0, a1", "不等于 0 吗"), ("sltz a0, a1", "小于 0 吗"), ("sgtz a0, a1", "大于 0 吗")],
    "分支": [("beqz a0, there", "等于 0 就跳"), ("bnez a0, there", "不等于 0 就跳"), ("blez a0, there", "小于等于 0 就跳"), ("bgez a0, there", "大于等于 0 就跳"), ("bltz a0, there", "小于 0 就跳"),
             ("bgtz a0, there", "大于 0 就跳"), ("bgt a0, a1, there", "大于就跳，有符号"), ("ble a0, a1, there", "小于等于就跳，有符号"), ("bgtu a0, a1, there", "大于就跳，无符号"), ("bleu a0, a1, there", "小于等于就跳，无符号")],
    "跳转和调用": [("j there", "跳转"), ("jal there", "调用附近的函数（±1 MiB）"), ("jr a0", "跳到寄存器里的地址"), ("jalr a0", "调用寄存器指着的函数"), ("ret", "函数返回"),
                ("call there", "调用任意远的函数"), ("tail there", "跳到任意远的函数，不再回来（用掉 `t1`）")],
    "CSR 和计数器": [("csrr a0, mepc", "读"), ("csrw mepc, a0", "写"), ("csrs mie, a0", "把几位置 1"), ("csrc mie, a0", "把几位清 0"), ("csrwi mscratch, 0", "写一个小常数"), ("csrsi mstatus, 8", "把低 5 位里的几位置 1"),
                  ("csrci mstatus, 8", "把低 5 位里的几位清 0"), ("rdcycle a0", "读周期数的低 32 位"), ("rdcycleh a0", "读周期数的高 32 位"), ("rdtime a0", "读时间的低 32 位"), ("rdtimeh a0", "读时间的高 32 位"),
                  ("rdinstret a0", "读指令数的低 32 位"), ("rdinstreth a0", "读指令数的高 32 位")],
    "其他": [("fence", "最强的一种：前面的访存全部先于后面的"), ("fence.tso", "`fence` 的一种，限制少一些"), ("pause", "自旋等待的循环里放一条，提示处理器省点电"), ("unimp", "一定引发异常 2，放在不该走到的地方")],
}


def expand_pseudo(text: str) -> list[int]:
    """一条伪指令 → 机器码。there 离它 64 个字节。"""
    words = rvasm.assemble(f"{text}\n.org 64\nthere: nop\n").words
    n = 2 if text.split()[0] in ("la", "call", "tail") or text == "li a0, 0x12345678" else 1
    return words[:n]


FENCES = {"fence.tso": ("fence rw, rw（fm = 1000）", {"fm": 8, "pred": 3, "succ": 3}), "pause": ("fence w, 0", {"fm": 0, "pred": 1, "succ": 0})}         # fence 的两种特殊编码


def pseudo_text(raw: int, pc: int) -> str:
    if rvsim.disasm(raw) in FENCES:
        return FENCES[rvsim.disasm(raw)][0]
    return re.sub(r"\b0x40\b", "there", rvsim.disasm(raw, pc)) if rvsim.decode(raw) and rvsim.decode(raw).name in (*rvsim.TAKEN, "jal") else rvsim.disasm(raw, pc)


REGISTERS_USE = [        # (寄存器, 用途, 函数调用之后还在吗)。psABI 1.0
    ("x0", "zero", "恒为 0，写进去也没用", "—"), ("x1", "ra", "返回地址", "否"), ("x2", "sp", "栈指针，总是 16 的倍数", "是"), ("x3", "gp", "全局指针，由链接器安排，程序不要动", "—"),
    ("x4", "tp", "线程指针，程序不要动", "—"), ("x5 – x7", "t0 – t2", "临时值", "否"), ("x8", "s0 / fp", "保存值；要用帧指针时就是它", "是"), ("x9", "s1", "保存值", "是"),
    ("x10 – x11", "a0 – a1", "第 1、2 个参数；返回值也放在这里", "否"), ("x12 – x17", "a2 – a7", "第 3 – 8 个参数", "否"), ("x18 – x27", "s2 – s11", "保存值", "是"), ("x28 – x31", "t3 – t6", "临时值", "否"),
]
CSR_USE = {              # 我们的处理器实现的 CSR：用途，和其中每一段（名字, 最高位, 最低位, 含义）
    "mstatus": ("处理器的状态", [("MIE", 3, 3, "M 态的中断总开关"), ("MPIE", 7, 7, "进 trap 之前的 `MIE`"), ("MPP", 12, 11, "进 trap 之前的特权级：11 是 M，00 是 U；写 01 或 10，得到的是 00"),
                          ("MPRV", 17, 17, "能写，在我们的处理器上没有作用"), ("TW", 21, 21, "1：U 态执行 `wfi` 引发异常 2")]),
    "misa": ("有哪些扩展", [("MXL", 31, 30, "1 表示 32 位"), ("扩展", 25, 0, "第 0 位是 A，第 2 位是 C，第 8 位是 I，第 12 位是 M，第 20 位是 U")]),
    "mie": ("各种中断单独的开关", [("MSIE", 3, 3, "软件中断"), ("MTIE", 7, 7, "定时器中断"), ("MEIE", 11, 11, "外部中断")]),
    "mtvec": ("handler 的地址", [("BASE", 31, 2, "地址的高 30 位，所以 handler 要 4 字节对齐"), ("MODE", 1, 0, "0：都到 BASE；1：中断 n 到 BASE + 4n，异常仍到 BASE")]),
    "mcounteren": ("U 态能读哪些计数器", [("CY", 0, 0, "`cycle`"), ("TM", 1, 1, "`time`"), ("IR", 2, 2, "`instret`")]),
    "mstatush": ("`mstatus` 的高 32 位", []), "menvcfg": ("U 态环境的配置", []),
    "mscratch": ("留给 handler 随便用的一个字", []),
    "mepc": ("从哪里来：被打断或者出错的指令的地址", []), "mcause": ("为什么来", [("中断", 31, 31, "1 是中断，0 是异常"), ("编号", 30, 0, "见下一节的表")]),
    "mtval": ("附加的信息：出错的地址或者机器码", []),
    "mip": ("现在有哪些中断在等", [("MSIP", 3, 3, "软件中断"), ("MTIP", 7, 7, "定时器中断"), ("MEIP", 11, 11, "外部中断")]),
    "mcycle": ("周期数，低 32 位", []), "minstret": ("执行完的指令数，低 32 位", []), "mcycleh": ("周期数，高 32 位", []), "minstreth": ("执行完的指令数，高 32 位", []),
    "cycle": ("`mcycle` 的只读副本。`mcounteren` 里对应的位是 1 时，U 态也能读；下面几个一样", []), "time": ("时间（CLINT 的 `mtime`），低 32 位", []), "instret": ("`minstret` 的只读副本", []),
    "cycleh": ("`cycle` 的高 32 位", []), "timeh": ("`time` 的高 32 位", []), "instreth": ("`instret` 的高 32 位", []),
    "mvendorid": ("厂商编号", []), "marchid": ("微结构编号", []), "mimpid": ("版本编号", []), "mhartid": ("这是第几个核", []), "mconfigptr": ("配置信息的地址", []),
}
CAUSE_USE = {            # 编号：(中文名, 什么时候, mtval 里是什么, 引发它的程序, 用哪种机器)
    0: ("取指地址未对齐", "跳转的目标不是 4 的倍数。有压缩指令的处理器上不会发生", "目标地址", "li t0, 0x102\njr t0", "rv32i_zicsr"),
    1: ("取指访问错误", "pc 指到了没有存储器的地方", "取指的地址", "li t0, 0x40000000\njr t0", ""),
    2: ("非法指令", "机器码不认识；CSR 不存在、不许访问、只读却去写", "出错的机器码", ".insn 0xffffffff", ""),
    3: ("断点", "`ebreak`", "0", "ebreak", ""),
    4: ("读地址未对齐", "`lw` 的地址不是 4 的倍数，`lh` 的不是 2 的倍数", "出错的地址", "li t0, 0x80000101\nlw a0, 0(t0)", ""),
    5: ("读访问错误", "从什么都没有的地址读", "出错的地址", "li t0, 0x40000000\nlw a0, 4(t0)", ""),
    6: ("写地址未对齐", "`sw`、`sh`、`sc.w`、`amo` 的地址没有对齐", "出错的地址", "li t0, 0x80000102\nsw a0, 0(t0)", ""),
    7: ("写访问错误", "往什么都没有的地址写", "出错的地址", "li t0, 0x40000000\nsw a0, 8(t0)", ""),
    8: ("U 态的 ecall", "用户程序请求系统调用", "0", "USER\necall", ""),
    11: ("M 态的 ecall", "M 态自己执行了 `ecall`", "0", "ecall", ""),
}
RAISE = {                # 怎样让每一种中断请求响应（t1 里是 1）；11 之前先有人在串口上敲了一个键
    3: "li t0, 0x02000000\nsw t1, 0(t0)\n",
    7: "li t0, 0x02004000\nsw zero, 0(t0)\nsw zero, 4(t0)\n",
    11: "li t0, 0x0C000028\nsw t1, 0(t0)\nli t0, 0x0C002000\nli t2, 0x400\nsw t2, 0(t0)\nli t0, 0x10000000\nsb t1, 1(t0)\n",
}
IRQ_USE = {3: ("软件中断", "CLINT 的 `msip` 写了 1（多核之间互相叫）"), 7: ("定时器中断", "`mtime` 追上了 `mtimecmp`"), 11: ("外部中断", "PLIC 送来的：串口等设备")}


def official_csrs() -> dict[str, int]:
    out = {}
    for f in ("csrs.csv", "csrs32.csv"):
        for t in (DATA / f).read_text().split("\n"):
            if m := re.match(r'\s*(0x\w+),\s*"(\w+)"', t):
                out[m[2]] = int(m[1], 16)
    return out


def official_causes() -> dict[int, str]:
    return {int(m[1], 16): m[2] for t in (DATA / "causes.csv").read_text().split("\n") if (m := re.match(r'\s*(0x\w+),\s*"([^"]+)"', t))}


def measure_csrs() -> dict[str, tuple[int, int]]:
    """每个 CSR 的复位值，和真正写得进去的位（先写全 1 再写全 0，看哪些位变）。在模拟器的 M 态里量。"""
    out = {}
    for num, name in rvsim.CSR_NAMES.items():
        reset = rvsim.Sim("platform").csr_read(num)
        seen = []
        for v in (MASK, 0):
            s = rvsim.Sim("platform")
            s.x[5] = v
            s.load_words([rvasm.encode_one(f"csrrw zero, {name}, t0")])
            s.csr["mtvec"] = 0x8000_0100
            seen.append(s.csr_read(num) if s.step().trap is None else None)
        writable = 0 if None in seen else seen[0] ^ seen[1]
        out[name] = (reset, writable)
    return out


def measure_cause(n: int) -> tuple[int, int, int, int]:
    """真的引发一次：返回 (mcause, mtval, mepc, 出事那条指令的地址)。"""
    program, isa = CAUSE_USE[n][3:5]
    user = program.startswith("USER\n")
    base = 0 if isa else 0x8000_0000
    text = "la t1, handler\ncsrw mtvec, t1\n" + ("la t1, user\ncsrw mepc, t1\ncsrw mstatus, zero\nmret\nuser:\n" if user else "") + program.removeprefix("USER\n") + "\nnop\n.align 2\nhandler: nop\n"
    img = rvasm.assemble(text, base)
    s = rvsim.Sim("small" if isa else "platform", isa or None)
    s.load_words(img.words)
    for _ in range(40):
        r = s.step()
        if r.trap is not None:
            return s.csr["mcause"], s.csr["mtval"], s.csr["mepc"], r.pc
    raise RuntimeError(f"异常 {n} 没有发生")


def measure_irq(sources, enabled) -> tuple[int, int, int, int]:
    """让几种设备同时请求中断，mie 只开其中几种。返回先响应的那个：(mcause, mtval, mepc, 还没有执行的那条指令的地址)。"""
    text = "la t1, handler\ncsrw mtvec, t1\nli t1, 1\n" + "".join(RAISE[n] for n in sources) + f"li t1, {sum(1 << n for n in enabled)}\ncsrw mie, t1\ncsrsi mstatus, 8\nnext: nop\n.align 2\nhandler: nop\n"
    img = rvasm.assemble(text, 0x8000_0000)
    s = rvsim.Sim("platform")
    s.load_words(img.words)
    s.dev.rx += b"x"
    for _ in range(60):
        if s.step().intr:
            return s.csr["mcause"], s.csr["mtval"], s.csr["mepc"], img.symbols["next"]
    raise RuntimeError(f"没有响应中断：{sources}")


def irq_order() -> list[int]:
    """几种中断同时来，按什么次序响应：三种一起请求，每次关掉已经响应过的那种再来一遍。"""
    left, out = list(IRQ_USE), []
    while left:
        out.append(measure_irq(IRQ_USE, left)[0] & 31)
        left.remove(out[-1])
    return out


# ================================================================== 六、核对
class Wrong(Exception):
    """核对时发现不一致。"""


def operand_text(card: Card, f: dict) -> str:
    """字段的值 → 汇编写法（寄存器用编号，GNU as 和课程的汇编器都认）。"""
    r = {k: f"x{f[k]}" for k in ("rd", "rs1", "rs2")}
    here = f". {'-' if f['imm'] < 0 else '+'} {abs(f['imm'])}"
    order = ["", ".rl", ".aq", ".aqrl"][f["aq"] << 1 | f["rl"]] if card.kind in ("LR", "AMO") else ""
    letters = lambda v: "".join(c for k, c in enumerate("iorw") if v >> 3 - k & 1)                      # noqa: E731
    words = card.operands.replace("rd", r["rd"]).replace("rs1", r["rs1"]).replace("rs2", r["rs2"]).replace("目标", here).replace("imm20", hex(f["imm"])).replace("uimm", str(f["uimm"])) \
        .replace("shamt", str(f["imm"])).replace("imm", str(f["imm"])).replace("csr", f["csrname"]).replace("pred", letters(f["pred"])).replace("succ", letters(f["succ"]))
    return f"{card.name}{order} {words}".strip()


def random_fields(card: Card, rng, k: int) -> dict:
    reg = lambda: rng.choice([0, 1, 2, 5, 10, 31, rng.randrange(32)])                                    # noqa: E731
    imm = {"SH": rng.randrange(32), "B": 2 * rng.randrange(-2048, 2048), "J": 2 * rng.randrange(-(1 << 19), 1 << 19), "U": rng.randrange(1 << 20)}.get(card.kind, rng.randrange(-2048, 2048))
    edge = {"SH": [0, 31], "B": [-4096, 4094, 2048, -2], "J": [-(1 << 20), (1 << 20) - 2, 2048, 4096], "U": [0, 0xFFFFF, 0x80000]}.get(card.kind, [-2048, 2047, 0, -1])
    if k < len(edge):
        imm = edge[k]
    name = rng.choice(list(rvsim.CSR_NUMBERS))
    return {"rd": reg(), "rs1": reg(), "rs2": reg(), "imm": imm, "uimm": rng.randrange(32), "csr": rvsim.CSR_NUMBERS[name], "csrname": name, "pred": rng.randrange(1, 16), "succ": rng.randrange(1, 16),
            "aq": rng.randrange(2), "rl": rng.randrange(2)}


def gnu_as(lines: list[str], folder: Path, rvc: bool = False) -> list[int]:
    """GNU as 把每一行汇编成一条指令，返回机器码。每行各占一个节，互不影响。要压缩时前后各留 4 KiB：跳转目标落在节里面，汇编器才肯压缩。"""
    src, obj = folder / "x.s", folder / "x.o"
    room = ".skip 4096" if rvc else ""
    src.write_text(".option norelax\n" + (".option rvc\n" if rvc else ".option norvc\n") + "".join(f".section .t{i}, \"ax\"\n{room}\n{t}\n{room}\n" for i, t in enumerate(lines)), encoding="utf-8")
    prefix = riscv_prefix()
    r = subprocess.run([prefix + "as", "-march=rv32imac_zicsr_zifencei_zicntr_zihintpause_zbb", "-mabi=ilp32", "-o", str(obj), str(src)], capture_output=True, text=True, env=tool_env())
    if r.returncode:
        bad = re.search(r":(\d+): (.*)", r.stderr)
        raise Wrong(f"GNU as 不认：{lines[(int(bad[1]) - 3) // 4] if bad else ''}　{r.stderr[:200]}")
    size = 4 if not rvc else 2                                         # 压缩时先只看两个字节：最低两位是 11，说明没有压缩成
    at = 4096 if rvc else 0
    dump = subprocess.run([prefix + "objdump", "-s", f"--start-address={at}", f"--stop-address={at + size}", *[f"--section=.t{i}" for i in range(len(lines))], str(obj)], capture_output=True, text=True,
                          env=tool_env()).stdout
    codes = {int(m[1]): int.from_bytes(bytes.fromhex(m[2]), "little") for m in re.finditer(r"Contents of section \.t(\d+):\n [0-9a-f]+ ([0-9a-f]+)", dump)}
    return [codes[i] for i in range(len(lines))]


def objdump(codes: list[tuple[int, int]], folder: Path) -> list[str]:
    """每个机器码单独反汇编（地址都是 0），返回“名字 操作数”，去掉空格。codes 里是 (机器码, 字节数)。"""
    src, obj = folder / "d.s", folder / "d.o"
    src.write_text("".join(f".section .t{i}, \"ax\"\n.{'4' if n == 4 else '2'}byte {c:#x}\n" for i, (c, n) in enumerate(codes)), encoding="utf-8")
    prefix = riscv_prefix()
    subprocess.run([prefix + "as", "-march=rv32imac_zicsr_zifencei_zicntr_zihintpause_zbb", "-mabi=ilp32", "-o", str(obj), str(src)], check=True, env=tool_env())
    text = subprocess.run([prefix + "objdump", "-D", "-M", "no-aliases,numeric", *[f"--section=.t{i}" for i in range(len(codes))], str(obj)], capture_output=True, text=True, env=tool_env()).stdout
    out = {}
    for m in re.finditer(r"section \.t(\d+):\n\n0+ <[^>]+>:\n\s+0:\s+([0-9a-f]+)\s+(.*)", text):
        out[int(m[1])] = re.sub(r"\s*<.*?>|\s*#.*$", "", m[3]).strip()
    return [out.get(i, "") for i in range(len(codes))]


def check_codes(rng) -> str:
    """三家的机器码相同：官方数据、课程的汇编器、GNU as；objdump 认出来的名字和操作数也对。"""
    every, lines, want = [c for c in cards() if c.kind != "C"], [], []
    for card in every:
        for k in range(24):
            f = random_fields(card, rng, k)
            if card.name in ("lr.w",):
                f["rs2"] = 0
            text = operand_text(card, f)
            code = card.encode(**{**f, "rs1": f["rs1"], "fm": 0})
            if card.name in ("fence", "fence.i"):
                code = card.code.match | (f["pred"] << 24 | f["succ"] << 20 if card.name == "fence" else 0)
            if card.ext != "Zbb" and rvasm.encode_one(text, 0x4000_0000) != code:
                raise Wrong(f"{text}：官方数据拼出 {code:08x}，课程的汇编器给出 {rvasm.encode_one(text, 0x4000_0000):08x}")
            lines.append(text)
            want.append((card, f, code))
    note = "GNU as 和 objdump 没有装，跳过"
    if riscv_prefix():
        with tempfile.TemporaryDirectory() as tmp:
            for text, code, (_, _, w) in zip(lines, gnu_as(lines, Path(tmp)), want):
                if code != w:
                    raise Wrong(f"{text}：官方数据拼出 {w:08x}，GNU as 给出 {code:08x}")
            for text, seen, (card, f, w) in zip(lines, objdump([(w, 4) for _, _, w in want], Path(tmp)), want):
                name = seen.split()[0] if seen else ""
                if name != text.split()[0]:
                    raise Wrong(f"{w:08x} 应当是 {text}，objdump 认成 {seen!r}")
                a, b = [re.findall(r"\bx\d+", t) for t in (text, seen)]
                if a != b:
                    raise Wrong(f"{w:08x}：{text} 的寄存器，objdump 认成 {seen!r}")
        note = "官方数据、课程的汇编器、GNU as 三家的机器码相同，objdump 认得出"
    zbb = sum(c.ext == "Zbb" for c in every)
    return f"{len(every)} 条 32 位指令，{len(lines)} 种写法：{note}（Zbb 的 {zbb} 条，课程的汇编器不认识，只比另外两家）"


def check_rvc(rng) -> str:
    """压缩指令：固定的位和官方数据相同；立即数的范围把 65536 个编码全试一遍；把卡片上展开的那条交给 GNU as 去压缩，得到的正是它。"""
    codes, every, reach = official_codes(), [c for c in cards() if c.kind == "C"], {}
    for raw in range(1 << 16):
        if raw & 3 != 3 and (c := rv_rvc.expand(raw)):
            reach.setdefault(c.name, set()).add(c.imm)
    texts, wide, want = [], [], []
    for card in every:
        o = codes[card.name]
        if (o.mask, o.match) != (card.code.mask, card.code.match):
            raise Wrong(f"{card.name}：官方数据的固定位是 {o.mask:04x}/{o.match:04x}，卡片上是 {card.code.mask:04x}/{card.code.match:04x}")
        m = re.search(r"在 (−?\d+) 到 \+?(\d+) (?:字节)?之间(?:，是 (\d+) 的倍数)?(，不能是 0)?", card.limits)
        if (m is None) != (reach[card.name] == {0} or card.name in ("c.nop", "c.lui")):
            raise Wrong(f"{card.name}：有立即数，却没有写范围（或者反过来）：{card.limits}")
        if m:
            lo, hi, step = int(m[1].replace("−", "-")), int(m[2]), int(m[3] or (2 if "目标" in card.limits else 1))
            fits = {v for v in range(lo, hi + 1, step) if v or lo <= 0 and not m[4]}
            if fits != reach[card.name] - ({0} if m[4] or lo > 0 else set()):
                raise Wrong(f"{card.name}：卡片说“{m[0]}”，编码能表示的却是 {min(reach[card.name])} 到 {max(reach[card.name])}")
        n = 0
        while n < 12:                                                   # 随机填满不固定的位，合法的才要
            raw = card.code.match | rng.getrandbits(16) & ~card.code.mask & 0xFFFF
            if card.name in ("c.nop", "c.ebreak"):
                raw, n = card.code.match, 12                            # 没有操作数；立即数不是 0 的 c.nop 是 HINT，汇编器不会用
            c = rv_rvc.expand(raw)
            hint = c and (c.rd == 0 and c.name in ("c.li", "c.lui", "c.slli", "c.mv", "c.add") or c.imm == 0 and c.name in ("c.slli", "c.srli", "c.srai", "c.addi")
                          or c.name == "c.addi16sp" and -32 <= c.imm < 32)                    # 最后一种用 c.addi 也写得出，GNU as 会选它
            if c is None or c.name != card.name or hint:
                continue
            n += 1
            far = f". {'-' if c.imm < 0 else '+'} {abs(c.imm)}"
            value = {"rd": f"x{c.rd}", "rs1": f"x{c.rs1}", "rs2": f"x{c.rs2}", "imm20": f"{c.imm >> 12 & 0xFFFFF:#x}", "imm": str(c.imm), "uimm": str(c.imm), "shamt": str(c.imm), "目标": far}
            text = re.sub(r"\brd\b|\brs1\b|\brs2\b|imm20|uimm|imm|shamt|目标", lambda m: value[m[0]], card.meaning)
            # GNU as 只压缩跳转的短写法（j、jal 目标、jr、jalr 寄存器），长写法原样留着
            brief = {("jal", 0): f"j {far}", ("jal", 1): f"jal {far}", ("jalr", 0): f"jr x{c.rs1}", ("jalr", 1): f"jalr x{c.rs1}"}.get((c.like, c.rd), text)
            if rvasm.encode_one(text, 0x8000) != rvasm.encode_one(brief, 0x8000):
                raise Wrong(f"{card.name}：{text} 和 {brief} 不是同一条")
            texts.append(card.name)
            wide.append(brief)
            want.append(raw)
    if riscv_prefix():
        with tempfile.TemporaryDirectory() as tmp:
            for name, text, got, raw in zip(texts, wide, gnu_as(wide, Path(tmp), rvc=True), want):
                if got != raw:
                    raise Wrong(f"{name}：{raw:04x} 应当等于 {text}，GNU as 把后者压缩成 {got:04x}")
            for name, seen, raw in zip(texts, objdump([(r, 2) for r in want], Path(tmp)), want):
                if seen.split()[:1] != [name] and name != "c.nop":        # objdump 把 0001 叫作 c.addi x0,0，是同一个编码
                    raise Wrong(f"{raw:04x} 应当是 {name}，objdump 认成 {seen!r}")
    return f"{len(every)} 条压缩指令，{len(want)} 种写法：固定的位和官方数据相同；展开的那条让 GNU as 压缩，得到的正是它"


INTERESTING = [0, 1, 2, 31, 32, 0x7F, 0x80, 0xFF, 0x7FFF, 0x8000, 0xFFFF, 0x7FFF_FFFF, 0x8000_0000, 0x8000_0001, 0xFFFF_FFFE, 0xFFFF_FFFF]


def run_card(card: Card, tree: list, f: dict, rng) -> None:
    """同一个起点，模拟器执行这条指令，伪码也执行一遍，比较改动。"""
    sim = rvsim.Sim("platform")
    value = lambda: rng.choice(INTERESTING) if rng.random() < 0.4 else rng.getrandbits(32)                # noqa: E731
    sim.x = [0] + [value() for _ in range(31)]
    sim.pc = 0x8004_0000 + 4 * rng.randrange(1024)
    if card.kind in ("L", "S", "LR", "AMO") and card.name != "jalr":
        f["rs1"] = f["rs1"] or 9
        size = 1 if card.name in ("lb", "lbu", "sb") else 2 if card.name in ("lh", "lhu", "sh") else 4
        f["imm"] = 0 if card.kind in ("LR", "AMO") else f["imm"]
        sim.x[f["rs1"]] = 0x8001_0000 + size * rng.randrange(4096) - f["imm"]
        at = sim.x[f["rs1"]] + f["imm"] - sim.base & ~3
        sim.ram[at:at + 4] = value().to_bytes(4, "little")
        sim.reserved = rng.choice([sim.x[f["rs1"]], None, 0x8001_0000])
    if card.name == "jalr":
        sim.x[f["rs1"]] = 0 if f["rs1"] == 0 else 0x8000_0000 + rng.getrandbits(18)
    if card.kind in ("CSR", "CSRI"):
        f["csr"] = rvsim.CSR_NUMBERS["mscratch"]
        sim.csr["mscratch"] = value()
    sim.csr.update(mtvec=0x8000_0400 | rng.randrange(2), mepc=0x8000_0800, mstatus=rng.getrandbits(32) & 0x1888 | (0x1800 if rng.random() < 0.5 else 0))
    sim.csr["mstatus"] = sim.csr["mstatus"] & 0x88 | (0x1800 if sim.csr["mstatus"] & 0x1800 == 0x1800 else 0)
    sim.priv = rng.choice([0, 3]) if card.name in ("ecall", "ebreak") else 3
    st = sim.csr["mstatus"]
    env = {"rs1": sim.x[f["rs1"]], "rs2": sim.x[f["rs2"]], "imm": f["imm"], "imm20": f["imm"], "shamt": f["imm"], "uimm": f["uimm"], "pc": sim.pc, "csr": sim.csr["mscratch"], "reserved": sim.reserved,
           "none": None, "priv": sim.priv, "M": 3, "U": 0, "mtvec": sim.csr["mtvec"], "mepc": sim.csr["mepc"], "MPP": st >> 11 & 3, "MPIE": st >> 7 & 1, "MIE": st >> 3 & 1}
    before = bytes(sim.ram)
    want = execute(tree, env, lambda a, n: int.from_bytes(before[a - sim.base:a - sim.base + n // 8], "little"))
    raw = card.encode(**f)
    sim.load_words([raw], sim.pc)
    r = sim.step(irq=0)
    got = {"rd": r.rd_val if r.rd else 0, "pc": r.next_pc, "mem": [(r.mem_addr, {1: 8, 3: 16, 15: 32}[r.mem_wmask], r.mem_wdata)] if r.mem_wmask else []}
    exp = {"rd": want.get("rd", 0) if f["rd"] else 0, "pc": want.get("pc", env["pc"] + 4), "mem": want["mem"]}
    if card.kind in ("CSR", "CSRI"):
        got["csr"], exp["csr"] = sim.csr["mscratch"], want["csr"]
    if card.kind in ("LR", "AMO") and card.name in ("lr.w", "sc.w"):
        got["reserved"], exp["reserved"] = sim.reserved, want["reserved"]
    if card.name in ("ecall", "ebreak"):
        got.update(mcause=sim.csr["mcause"], mepc=sim.csr["mepc"])
        exp.update(mcause=want["mcause"], mepc=want["mepc"])
    if card.name == "mret":
        st = sim.csr["mstatus"]
        got.update(priv=sim.priv, MIE=st >> 3 & 1, MPIE=st >> 7 & 1, MPP=st >> 11 & 3)
        exp.update({k: want[k] for k in ("priv", "MIE", "MPIE", "MPP")})
    if got != exp:
        raise Wrong(f"{rvsim.disasm(raw)}（rs1 = {env['rs1']:#x}，rs2 = {env['rs2']:#x}）：含义“{card.meaning}”算出 {exp}，模拟器是 {got}")


def check_meaning(rng) -> str:
    """每张卡片的含义执行几百次，和模拟器比较。"""
    done, words, n = 0, [], 300
    for card in cards():
        if card.kind == "C" or card.ext == "Zbb":
            continue
        if card.meaning.startswith("@"):
            words.append(card.name)
            continue
        tree = parse(card.meaning)
        for k in range(n):
            run_card(card, tree, random_fields(card, rng, k), rng)
        done += 1
    return f"{done} 条指令的含义各执行 {n} 次，和 rvsim 的结果相同；{'、'.join(words)} 的含义是文字，不能执行"


def check_zbb(rng) -> str:
    """Zbb：把一个随机程序交给官方的 Sail 模型，每条结果和含义算出来的比较。"""
    import rv_sail
    every = [c for c in cards() if c.ext == "Zbb"]
    for c in every:
        parse(c.meaning)
    if rv_sail.simulator() is None:
        return f"{len(every)} 条：没有装 Sail 模型，跳过（python3 tools/rv_sail.py --install）"
    words, want = [], []
    for card in every:
        for k in range(60):
            a, b, shamt = (rng.choice(INTERESTING) if rng.random() < 0.5 else rng.getrandbits(32) for _ in range(3))
            shamt &= 31
            words += rvasm.assemble(f"li t0, {a}\nli t1, {b}\n").words
            words.append(card.encode(rd=7, rs1=5, rs2=6, imm=shamt))
            out = execute(parse(card.meaning), {"rs1": a, "rs2": b, "shamt": shamt}, None)
            want.append((card, a, b, shamt, words[-1], out["rd"]))
    stop = 0x8000_0000 + 4 * len(words)
    data = b"".join(w.to_bytes(4, "little") for w in words) + b"\x13\0\0\0" * 4
    keep = rv_sail.KEEP
    with tempfile.TemporaryDirectory() as tmp:
        try:
            rv_sail.KEEP = keep | {"Zbb"}
            rv_sail.write_elf(Path(tmp) / "z.elf", data)
            rv_sail.run(Path(tmp) / "z.elf", stop, Path(tmp) / "z.sail")
        finally:
            rv_sail.KEEP = keep
        lines = [t.split() for t in rv_sail.retire_lines(Path(tmp) / "z.sail")]
    got = [(int(t[1], 16), int(t[3], 16)) for t in lines if t[2] == "x07" and len(t) == 7]
    if len(got) != len(want):
        raise Wrong(f"Sail 只执行完 {len(got)} 条 Zbb 指令，应当有 {len(want)} 条")
    for (raw, v), (card, a, b, shamt, w, exp) in zip(got, want):
        if raw != w or v != exp:
            raise Wrong(f"{card.name}（rs1 = {a:#x}，rs2 = {b:#x}，shamt = {shamt}）：含义“{card.meaning}”算出 {exp:#x}，Sail 是 {v:#x}")
    return f"{len(every)} 条的含义各执行 60 次，和官方的 Sail 模型 {rv_sail.VERSION} 相同"


def check_pseudo(rng) -> str:
    """每条伪指令展开成的机器码和 GNU as 相同；没有漏掉汇编器认得的。"""
    texts = [t for rows in PSEUDO_USE.values() for t, _ in rows]
    shown = {t.split()[0] for t in texts}
    missing = sorted(({n for n, _ in rvasm.PSEUDO} | {"li"}) - shown)
    if missing:
        raise Wrong(f"汇编器认得、表里却没有的伪指令：{' '.join(missing)}")
    for name, (_, fields) in FENCES.items():
        if expand_pseudo(name) != [by_name()["fence"].encode(**fields)]:
            raise Wrong(f"{name} 不是表里说的那种 fence")
    if riscv_prefix():
        with tempfile.TemporaryDirectory() as tmp:
            near = [t for t in texts if len(expand_pseudo(t)) == 1]
            for t, got in zip(near, gnu_as([t.replace("there", ". + 64") for t in near], Path(tmp))):
                if [got] != expand_pseudo(t):
                    raise Wrong(f"{t}：表里是 {expand_pseudo(t)[0]:08x}，GNU as 是 {got:08x}")
    return f"{len(texts)} 种写法，机器码和 GNU as 相同；汇编器认得的 {len(shown)} 个名字都在表里"


def check_csrs(rng) -> str:
    """编号和官方数据相同；各段的位置和官方的 encoding.h 相同；没有说到的位确实写不进去。"""
    official, header = official_csrs(), (ROOT / "cpu/tests/riscv-test-env/encoding.h").read_text()
    for name, num in rvsim.CSR_NUMBERS.items():
        if official.get(name) != num:
            raise Wrong(f"{name}：模拟器的编号是 {num:#x}，官方数据是 {official.get(name)}")
        if name not in CSR_USE:
            raise Wrong(f"表里没有 {name}")
    there = set()
    for num in range(4096):                                             # 每个编号都读一遍：不存在的会引发异常 2
        try:
            rvsim.Sim("platform").csr_read(num)
            there.add(num)
        except rvsim.Trap:
            pass
    extra = {base + k for base in (0xB00, 0xB80, 0x320) for k in range(3, 32)}                       # mhpmcounter3 – 31、它们的高 32 位、mhpmevent3 – 31
    if there != set(rvsim.CSR_NUMBERS.values()) | extra:
        raise Wrong(f"模拟器里有、页面没有说到的 CSR 编号（或者反过来）：{sorted(map(hex, there ^ (set(rvsim.CSR_NUMBERS.values()) | extra)))[:8]}")
    s = rvsim.Sim("platform")
    for v, want in ((0, 0), (1, 0), (2, 0), (3, 3)):
        s.csr_write(rvsim.CSR_NUMBERS["mstatus"], v << 11)
        if s.csr["mstatus"] >> 11 & 3 != want:
            raise Wrong(f"往 MPP 写 {v:02b}，得到的不是 {want:02b}")
    n = 0
    for reg, prefix in (("mstatus", "MSTATUS_"), ("mip", "MIP_"), ("mie", "MIP_")):
        for f, hi, lo, _ in CSR_USE[reg][1]:
            m = re.search(rf"#define {prefix}{f if reg != 'mie' else f[:-1] + 'P'}\s+(.+)", header)
            v = eval(re.sub(r"\b(IRQ_\w+)\b", lambda k: re.search(rf"#define {k[1]}\s+(\d+)", header)[1], m[1]))
            if v != (1 << hi - lo + 1) - 1 << lo:
                raise Wrong(f"{reg}.{f}：表里是 [{hi}:{lo}]，官方的 encoding.h 是 {v:#x}")
            n += 1
    for name, (_, writable) in measure_csrs().items():
        named = sum((1 << hi - lo + 1) - 1 << lo for _, hi, lo, _ in CSR_USE[name][1])
        if name in ("mstatus", "mie", "mcounteren") and writable != named:
            raise Wrong(f"{name}：写得进去的位是 {writable:08x}，表里说到的是 {named:08x}")
    return f"{len(rvsim.CSR_NUMBERS)} 个 CSR 的编号和官方数据相同，{n} 段的位置和官方的 encoding.h 相同；4096 个编号都读过一遍，有哪些、哪些位能写都是试出来的"


def check_causes(rng) -> str:
    """每种异常真的引发一次：编号、mepc、mtval 都要和表里说的一样。"""
    official = official_causes()
    want = {"目标地址": 0x102, "取指的地址": 0x4000_0000, "出错的机器码": MASK, "0": 0}
    address = {4: 0x8000_0101, 5: 0x4000_0004, 6: 0x8000_0102, 7: 0x4000_0008}
    for n, (_, _, tval, *_) in CAUSE_USE.items():
        cause, got, mepc, pc = measure_cause(n)
        exp = address.get(n) if tval == "出错的地址" else want[tval]
        if cause != n or got != exp or mepc != pc or n not in official:
            raise Wrong(f"异常 {n}：mcause = {cause}，mtval = {got:#x}（表里说是{tval}），mepc = {mepc:#x}，出事的指令在 {pc:#x}")
    for n in IRQ_USE:
        cause, got, mepc, after = measure_irq([n], IRQ_USE)
        if (cause, got, mepc) != (1 << 31 | n, 0, after):
            raise Wrong(f"中断 {n}：mcause = {cause:#x}，mtval = {got:#x}，mepc = {mepc:#x}，还没执行的那条在 {after:#x}")
    return f"{len(CAUSE_USE)} 种异常、{len(IRQ_USE)} 种中断各引发一次：编号、mepc、mtval 都和表里相同；三种中断同时来，先后是 {'、'.join(map(str, irq_order()))}"


def check_abi(rng) -> str:
    """哪些寄存器归被调用者保存：让 GCC 编译“把这个寄存器弄脏”的函数，看它存不存。"""
    if not riscv_prefix():
        return "GCC 没有装，跳过"
    names = [n for n in rvsim.ABI if n not in ("zero", "ra", "sp", "gp", "tp")]
    with tempfile.TemporaryDirectory() as tmp:
        src = Path(tmp) / "a.c"
        src.write_text("".join(f'void f_{n}(void) {{ __asm__ volatile("" ::: "{n}"); }}\n' for n in names))
        asm = subprocess.run([riscv_prefix() + "gcc", "-O1", "-march=rv32i", "-mabi=ilp32", "-S", "-o", "-", str(src)], capture_output=True, text=True, env=tool_env(), check=True).stdout
    for n in names:
        body = asm[asm.index(f"f_{n}:"):].split("ret")[0]
        saved = re.search(rf"\bsw\s+{n},", body) is not None
        row = next(r for r in REGISTERS_USE if n in _span(r[1]))
        if saved != (row[3] == "是"):
            raise Wrong(f"{n}：表里说调用之后{'还在' if row[3] == '是' else '不保证还在'}，GCC 生成的函数却{'保存' if saved else '没有保存'}它")
    if [n for r in REGISTERS_USE for n in _span(r[1])] != list(rvsim.ABI):
        raise Wrong("寄存器表的名字或次序不对")
    return f"{len(names)} 个寄存器谁来保存，和 GCC 编译出来的做法相同"


JS = ROOT / "src" / "widgets" / "rv32ref.js"
JS_PLANT = {"old": "", "now": ""}


def check_page(rng) -> str:
    """页面上“贴一个机器码进来”的那段 JavaScript：在 node 里认出每个机器码，写出的汇编和模拟器的反汇编相同。"""
    if which("node") is None:
        return "没有找到 node（nodejs.org），跳过"
    every = cards()
    raws, want = [], []
    for c in every:
        n = 0
        while n < 40:
            raw = c.code.match | rng.getrandbits(8 * c.code.size) & ~c.code.mask
            n += 1
            if c.kind == "C":
                x = rv_rvc.expand(raw)
                if x is None or x.name != c.name or c.name == "c.nop" and x.imm:
                    continue
            if c.ext == "Zbb":
                ops = {"rd": raw >> 7 & 31, "rs1": raw >> 15 & 31, "rs2": raw >> 20 & 31}
                text = c.operands.replace("shamt", str(ops["rs2"]))
                text = f"{c.name} " + re.sub(r"rd|rs1|rs2", lambda m: rvsim.ABI[ops[m[0]]], text)
            else:
                text = rvsim.disasm(raw)
                if text in FENCES:
                    continue
                text = re.sub(r"\.([-+])(\d+)$", r". \1 \2", text)
                if c.name in ("fence.i", "c.nop"):
                    text = c.name
            raws.append(raw)
            want.append(text)
    code = JS.read_text(encoding="utf-8")
    if JS_PLANT["old"]:
        if code.count(JS_PLANT["old"]) != 1:
            raise KeyError(JS_PLANT["old"])
        code = code.replace(JS_PLANT["old"], JS_PLANT["now"])
    data = {"cards": [{"name": c.name, "operands": c.operands, "size": c.code.size, "mask": c.code.mask, "match": c.code.match,
                       "parts": [[hi, lo, LABELS.get(n, n)] for hi, lo, n in (tidy(c.code) if c.kind != "C" else c.code.parts)]} for c in every],
            "raws": raws, "csrs": {**{str(k): v for k, v in rvsim.CSR_NAMES.items()}, **{str(k): v for k, v in rvsim.OTHER_CSRS.items()}}}
    run = "global.window={};" + code + ";const d=JSON.parse(require('fs').readFileSync(0,'utf8')),I=window.LAB.icard;" \
          "process.stdout.write(JSON.stringify(d.raws.map(r=>{const c=I.find(d.cards,r);return c?I.text(c,r,n=>d.csrs[n]):null})))"
    r = subprocess.run(["node", "-e", run], input=json.dumps(data, ensure_ascii=False), capture_output=True, text=True, encoding="utf-8", env=tool_env())
    if r.returncode:
        raise Wrong(f"JavaScript 出错：{r.stderr[:300]}")
    for raw, got, w in zip(raws, json.loads(r.stdout), want):
        if got != w:
            raise Wrong(f"{raw:08x}：页面写成 {got!r}，反汇编是 {w!r}")
    return f"{len(raws)} 个随机的机器码，页面上的查询框认出的指令和操作数，与 rvsim 的反汇编相同"


def _span(text: str) -> list[str]:
    a, _, b = text.split(" / ")[0].partition(" – ")
    return [f"{a[0]}{k}" for k in range(int(a[1:]), int(b[1:]) + 1)] if b else [a]


CHECKS = [("编码", check_codes), ("压缩指令", check_rvc), ("含义", check_meaning), ("位操作", check_zbb), ("伪指令", check_pseudo), ("控制寄存器", check_csrs), ("异常", check_causes), ("调用约定", check_abi),
          ("查询框", check_page)]


def check(only: str = "", quiet: bool = False) -> tuple[int, str]:
    import random
    failed, first = 0, ""
    for name, f in CHECKS:
        if only and name != only:
            continue
        try:
            said = "PASS", f(random.Random(20))
        except (Wrong, SyntaxError, KeyError) as e:
            failed += 1
            said = "FAIL", str(e)
            first = first or str(e)
        if not quiet:
            print(f"{said[0]}  {name}{'　' * (6 - len(name))}{said[1]}", flush=True)
    return failed, first


# ---- 植入错误：改的是内存里的表
def _set_card(name: str, k: int, value: str):
    for g in GROUPS:
        for i, row in enumerate(g[3]):
            if row[0] == name:
                g[3][i] = tuple(value if j == k else x for j, x in enumerate(row))
                return lambda g=g, i=i, row=row: g[3].__setitem__(i, row)
    raise KeyError(name)


def _set(table: dict, key, value):
    old = table[key]
    table[key] = value
    return lambda: table.__setitem__(key, old)


PLANTS = [
    ("含义", "sra 写成逻辑右移", lambda: _set_card("sra", 1, "rd = rs1 >> rs2[4:0]")),
    ("含义", "bge 忘了“等于”", lambda: _set_card("bge", 1, "if (signed(rs1) > signed(rs2)) pc = pc + imm")),
    ("含义", "sll 没有只取低 5 位", lambda: _set_card("sll", 1, "rd = rs2 > 31 ? 0 : rs1 << rs2[4:0]")),
    ("含义", "sc.w 成功得 1", lambda: _set_card("sc.w", 1, "rd = reserved == rs1 ? 1 : 0;  if (reserved == rs1) mem32[rs1] = rs2;  reserved = none")),
    ("含义", "jalr 没有清最低位", lambda: _set_card("jalr", 1, "t = rs1 + imm;  rd = pc + 4;  pc = t")),
    ("含义", "rem 的符号跟着除数", lambda: _set_card("rem", 1, "rd = rs2 == 0 ? rs1 : signed(rs1) - signed(rs2) * ((signed(rs1) / signed(rs2)) - (rs1[31:31] ^ rs2[31:31]))")),
    ("位操作", "clz 在 0 时得 31", lambda: _set_card("clz", 1, "rd = rs1 == 0 ? 31 : 31 - high1(rs1)")),
    ("位操作", "andn 取反的是 rs1", lambda: _set_card("andn", 1, "rd = ~rs1 & rs2")),
    ("压缩指令", "立即数的上限多说一倍", lambda: _set_attr(rv_rvc.Row, "limits", lambda self, real=rv_rvc.Row.limits: (real(self)[0], 2 * real(self)[1], real(self)[2]))),
    ("压缩指令", "c.sub 展开时两个数写反", lambda: _set_attr(sys.modules[__name__], "_rvc_card", lambda name, codes, real=_rvc_card: ("sub rd, rs2, rd", *real(name, codes)[1:]) if name == "c.sub" else real(name, codes))),
    ("编码", "S 型的立即数两段标反", lambda: _set(LABELS_CODE, "swap", True)),
    ("伪指令", "漏掉一条", lambda: _set(PSEUDO_USE, "常数和地址", PSEUDO_USE["常数和地址"][:-1])),
    ("控制寄存器", "MPP 写成 11 – 10 位", lambda: _set(CSR_USE, "mstatus", ("", [("MPP", 11, 10, "")]))),
    ("异常", "把异常 5 的 mtval 说成 0", lambda: _set(CAUSE_USE, 5, (*CAUSE_USE[5][:2], "0", *CAUSE_USE[5][3:]))),
    ("调用约定", "说 t3 – t6 由被调用者保存", lambda: _set_row(REGISTERS_USE, 11, ("x28 – x31", "t3 – t6", "临时值", "是"))),
    ("查询框", "立即数没有符号扩展", lambda: _set_js("if (signed && imm >= 2 ** top) imm -= 2 * 2 ** top;", "")),
    ("查询框", "c.lui 抢在 c.addi16sp 前面", lambda: _set_js("ones(b.mask) - ones(a.mask)", "ones(a.mask) - ones(b.mask)")),
]
LABELS_CODE = {"swap": False}


def _set_attr(where, name: str, value):
    old = getattr(where, name)
    setattr(where, name, value)
    return lambda: setattr(where, name, old)


def _set_js(old: str, now: str):
    JS_PLANT.update(old=old, now=now)
    return lambda: JS_PLANT.update(old="", now="")


def _set_row(rows: list, k: int, value):
    old = rows[k]
    rows[k] = value
    return lambda: rows.__setitem__(k, old)


def selftest() -> int:
    missed = 0
    for part, what, plant in PLANTS:
        undo = plant()
        real = Card.encode
        if LABELS_CODE["swap"]:
            Card.encode = lambda self, **f: real(self, **{**f, "imm": f["imm"] << 5 & 0xFE0 | f["imm"] >> 7 & 31} if self.kind == "S" else f)
        failed, said = check(part, quiet=True)
        Card.encode = real
        undo()
        missed += not failed
        print(f"{'抓住' if failed else '漏掉'}  {part}：{what}\n          {said[:170]}")
    print(f"SELFTEST {'FAIL：有错误没被发现' if missed else 'PASS'}")
    return 1 if missed else 0


# ================================================================== 七、命令行
def show(card: Card, raw: int | None = None) -> str:
    raw = assemble(card.example) if raw is None else raw
    bits, head = [], []
    for hi, lo, name in (tidy(card.code) if card.kind != "C" else card.code.parts):
        b = f"{raw >> lo & (1 << hi - lo + 1) - 1:0{hi - lo + 1}b}"
        label = LABELS.get(name, name) or {(6, 0): "opcode", (14, 12): "funct3", (31, 25): "funct7", (31, 27): "funct5", (31, 20): "funct12"}.get((hi, lo), "")
        w = max(len(b), len(label))
        bits.append(b.ljust(w))
        head.append(label.ljust(w))
    text = rvsim.disasm(raw) if rvsim.decode(raw) else card.example
    out = [f"{card.name} {card.operands}".strip() + f"    {card.shape}，{card.ext}", "", "  " + " | ".join(head).rstrip(), "  " + " | ".join(bits), ""]
    out.append("含义  " + (card.meaning.removeprefix("@") if card.kind != "C" else f"等于 {card.meaning}"))
    out.append(f"例子  {text}    机器码 {raw:0{2 * card.code.size}x}")
    if card.limits:
        out.append(f"限制  {card.limits}")
    if card.note:
        out.append("注意  " + re.sub(r"[`*]", "", card.note))
    return "\n".join(out)


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("what", nargs="?", help="指令名，或者 0x 开头的机器码")
    ap.add_argument("--list", action="store_true")
    ap.add_argument("--check", action="store_true")
    ap.add_argument("--selftest", action="store_true")
    a = ap.parse_args()
    if a.check:
        return 1 if check()[0] else 0
    if a.selftest:
        return selftest()
    if a.list:
        for gid, title, ext, rows in GROUPS:
            print(f"{ext}　{title}：{' '.join(r[0] for r in rows)}")
        return 0
    if not a.what:
        ap.print_help()
        return 0
    if re.fullmatch(r"0x[0-9a-fA-F]{1,8}", a.what):
        raw = int(a.what, 16)
        card = find(raw)
        if card is None:
            print(f"{a.what} 不是这里收的任何一条指令" + ("（最低两位不是 11，按 16 位的压缩指令看）" if raw & 3 != 3 else ""))
            return 1
        print(show(card, raw))
        return 0
    name = a.what.lower()
    if name not in by_name():
        print(f"没有 {a.what} 这条指令{rvasm.did_you_mean(name, by_name())}")
        return 1
    print(show(by_name()[name]))
    return 0


if __name__ == "__main__":
    sys.exit(main())

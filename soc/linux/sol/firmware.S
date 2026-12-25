# 固件：处理器复位以后，内核之前的那几条指令。
    .option norvc
    .option norelax

    .section .entry, "ax"
    .globl _start
_start:
    lui     t0, %hi(firmware)
    jalr    x0, %lo(firmware)(t0)
    .incbin KERNEL, 8

    .section .firmware, "ax"
firmware:
    li      t0, 0x80000000
    lw      t1, borrowed            # 一、放回那 8 个字节
    lw      t2, borrowed + 4
    sw      t1, 0(t0)
    sw      t2, 4(t0)
    fence.i                         # 二、D-cache 写回，I-cache 忘掉旧内容，已经取进流水线的重取
    csrr    a0, mhartid             # 三、a0 = hart 的编号，a1 = 设备树的地址
    la      a1, tree
    jr      t0

    .balign 8
borrowed:
    .incbin KERNEL, 0, 8
    .balign 64
tree:
    .incbin TREE

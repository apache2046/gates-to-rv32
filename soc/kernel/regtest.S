# regtest.S —— 盯着寄存器的任务。把 28 个寄存器全部装上认得出来的数，反复核对；哪一个变了，就返回它的编号，没有变返回 0。
#   int regtest(uint32_t seed, uint32_t rounds);
# x0 不会变；sp、gp、tp 由别的办法检查。中断随时会来，任务随时被换走，这些数一个也不许少。
# FreeRTOS 的官方演示里也有这样的任务，叫 RegTest。
        .macro  ALL op                  # 除了 a0（种子）、a1（圈数）、t6（临时用）以外的 25 个
        .irp    n, 1, 5, 6, 7, 8, 9, 12, 13, 14, 15, 16, 17, 18, 19, 20, 21, 22, 23, 24, 25, 26, 27, 28, 29, 30
        \op     \n
        .endr
        .endm
        .macro  FILL n
        addi    x\n, a0, \n * 64        # 每个寄存器的数都不一样
        .endm
        .macro  LOOK n
        addi    t6, a0, \n * 64
        beq     x\n, t6, 7f
        li      a0, \n
        j       bad
7:
        .endm

        .text
        .globl  regtest
regtest:
        addi    sp, sp, -64
        sw      ra,  0(sp)
        sw      s0,  4(sp)
        sw      s1,  8(sp)
        sw      s2, 12(sp)
        sw      s3, 16(sp)
        sw      s4, 20(sp)
        sw      s5, 24(sp)
        sw      s6, 28(sp)
        sw      s7, 32(sp)
        sw      s8, 36(sp)
        sw      s9, 40(sp)
        sw      s10, 44(sp)
        sw      s11, 48(sp)
        ALL     FILL
again:  ALL     LOOK
        addi    a1, a1, -1
        bnez    a1, again
        li      a0, 0
bad:    lw      ra,  0(sp)
        lw      s0,  4(sp)
        lw      s1,  8(sp)
        lw      s2, 12(sp)
        lw      s3, 16(sp)
        lw      s4, 20(sp)
        lw      s5, 24(sp)
        lw      s6, 28(sp)
        lw      s7, 32(sp)
        lw      s8, 36(sp)
        lw      s9, 40(sp)
        lw      s10, 44(sp)
        lw      s11, 48(sp)
        addi    sp, sp, 64
        ret

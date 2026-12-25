# 原子指令测试：官方 rv32ua 没有覆盖的角落。约定见 irq_clint.s。
#
#   第 2 项   sc 换一个地址：失败，内存不变，rd = 1
#   第 3 项   lr 之后普通的 store（同一个 hart，同一个地址）不影响 sc
#   第 4 项   第二个 lr 顶掉第一个
#   第 5 项   lr 和 sc 之间进了一次 trap：sc 失败
#   第 6 项   不对齐的地址：lr 是 4，sc 和 amo 是 6，mtval = 地址，什么都不改；失败的 sc 也一样检查
#   第 7 项   设备地址、空洞地址：lr 是 5，sc 和 amo 是 7
#   第 8 项   rd = x0、rd = rs1、rd = rs2、rs1 = rs2 的 amo
#   第 9 项   保留的编码（lr 的 rs2 不是 0，funct3 不是 010）：非法指令
        .equ    FINISHER, 0x00100000
        .equ    CLINT, 0x02000000
        .equ    HOLE, 0x40000000                # 什么都没有的地址

_start: la      t0, handler
        csrw    mtvec, t0
        csrw    mie, zero
        la      s0, a
        la      s1, b
        li      s4, -1                          # handler 记下的 mcause；-1 = 没有异常

        # ---- 2
        li      gp, 2
        lr.w    t0, (s0)
        li      t1, 77
        sc.w    t2, t1, (s1)                    # b 的地址，不是预约的那个
        li      t3, 1
        bne     t2, t3, fail
        lw      t4, 0(s1)
        li      t5, 0x2222
        bne     t4, t5, fail
        sc.w    t2, t1, (s0)                    # 预约已经用掉了：再来也不行
        bne     t2, t3, fail

        # ---- 3
        li      gp, 3
        lr.w    t0, (s0)
        li      t1, 0x55
        sw      t1, 0(s0)
        li      t1, 0x66
        sc.w    t2, t1, (s0)
        bnez    t2, fail
        lw      t4, 0(s0)
        bne     t4, t1, fail

        # ---- 4
        li      gp, 4
        lr.w    t0, (s0)
        lr.w    t0, (s1)
        sc.w    t2, t1, (s0)
        beqz    t2, fail
        lr.w    t0, (s0)
        lr.w    t0, (s1)
        sc.w    t2, t0, (s1)
        bnez    t2, fail

        # ---- 5
        li      gp, 5
        lr.w    t0, (s0)
        ecall
        li      s4, -1
        sc.w    t2, t1, (s0)
        beqz    t2, fail

        # ---- 6
        li      gp, 6
        addi    a0, s0, 2
        li      t2, 0x99
        lr.w    t2, (a0)
        li      t3, 4
        call    expect
        li      t4, 0x99
        bne     t2, t4, fail                    # rd 没有被写
        lr.w    t0, (s0)                        # 有预约，但地址不对齐
        li      t3, 6
        sc.w    t2, t1, (a0)
        call    expect
        sc.w    t2, t1, (a0)                    # 没有预约，也要检查地址
        call    expect
        amoadd.w t2, t1, (a0)
        call    expect
        bne     t2, t4, fail
        lw      t5, 0(s0)
        li      t6, 0x66
        bne     t5, t6, fail

        # ---- 7
        li      gp, 7
        li      a0, CLINT
        li      t3, 5
        lr.w    t2, (a0)
        call    expect
        li      t3, 7
        sc.w    t2, t1, (a0)
        call    expect
        amoswap.w t2, t1, (a0)
        call    expect
        li      a0, HOLE
        amoor.w t2, t1, (a0)
        call    expect
        sc.w    t2, t1, (a0)
        call    expect
        li      t3, 5
        lr.w    t2, (a0)
        call    expect

        # ---- 8
        li      gp, 8
        li      t0, 10
        sw      t0, 0(s0)
        li      t1, 5
        amoadd.w zero, t1, (s0)                 # 不要旧值
        lw      t2, 0(s0)
        li      t3, 15
        bne     t2, t3, fail
        mv      a0, s0
        amoadd.w a0, t1, (a0)                   # rd = rs1：地址用的是旧的 a0
        bne     a0, t3, fail
        lw      t2, 0(s0)
        li      t3, 20
        bne     t2, t3, fail
        li      a1, 7
        amoxor.w a1, a1, (s0)                   # rd = rs2
        bne     a1, t3, fail
        lw      t2, 0(s0)
        li      t3, 20 ^ 7
        bne     t2, t3, fail
        amoswap.w a2, s0, (s0)                  # rs1 = rs2：把地址本身存进去
        bne     a2, t3, fail
        lw      t2, 0(s0)
        bne     t2, s0, fail
        li      t0, 0x80000000                  # 有符号和无符号的最值
        sw      t0, 0(s0)
        li      t1, 1
        amomax.w a0, t1, (s0)
        lw      t2, 0(s0)
        bne     t2, t1, fail
        amomaxu.w a0, t0, (s0)
        lw      t2, 0(s0)
        bne     t2, t0, fail
        amominu.w a0, t1, (s0)
        lw      t2, 0(s0)
        bne     t2, t1, fail
        amomin.w a0, t0, (s0)
        lw      t2, 0(s0)
        bne     t2, t0, fail

        # ---- 9
        li      gp, 9
        li      a0, 0
        li      t3, 2
        .word   0x1014252f                      # lr.w，rs2 = x1
        call    expect_illegal
        .word   0x0084352f                      # funct3 = 011（amoadd.d，只有 RV64 有）
        call    expect_illegal
        .word   0x2884252f                      # funct5 = 00101（amocas.w，没有实现）
        call    expect_illegal

pass:   li      gp, 1
        li      a0, 0x5555
        j       1f
fail:   slli    gp, gp, 1
        ori     gp, gp, 1
        slli    a0, gp, 16
        li      t0, 0x3333
        or      a0, a0, t0
1:      li      t0, FINISHER
        sw      a0, 0(t0)
        j       1b

expect:                                         # 刚才应当有一次原因为 t3 的异常，mtval = a0
        bne     s5, a0, fail
expect_illegal:
        bne     s4, t3, fail
        li      s4, -1
        ret

        .align  2
handler:                                        # 记下原因，跳过这条指令
        csrr    s4, mcause
        csrr    s5, mtval
        csrr    t5, mepc
        addi    t5, t5, 4
        csrw    mepc, t5
        mret

        .data
        .align  2
a:      .word   0x1111
b:      .word   0x2222

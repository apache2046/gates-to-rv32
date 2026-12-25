# 练习 mulemu 的一种解法
        la    sp, stack_top
        la    t0, handler
        csrw  mtvec, t0
        li    a0, 1234
        li    a1, 5678
        mul   a2, a0, a1           # a2 = 7006652
        li    a3, -3
        mul   a3, a3, a2           # a3 = -21019956
        ebreak

handler:
        csrw  mscratch, t0         # t0 先寄存在这里，腾出一个寄存器来放 frame 的地址
        la    t0, frame
        sw    zero, 0(t0)          # x0 也占一格，永远是 0：取操作数时不必特殊对待
        sw    x1,   4(t0)
        sw    x2,   8(t0)
        sw    x3,  12(t0)
        sw    x4,  16(t0)
        sw    x6,  24(t0)
        sw    x7,  28(t0)
        sw    x8,  32(t0)
        sw    x9,  36(t0)
        sw    x10, 40(t0)
        sw    x11, 44(t0)
        sw    x12, 48(t0)
        sw    x13, 52(t0)
        sw    x14, 56(t0)
        sw    x15, 60(t0)
        sw    x16, 64(t0)
        sw    x17, 68(t0)
        sw    x18, 72(t0)
        sw    x19, 76(t0)
        sw    x20, 80(t0)
        sw    x21, 84(t0)
        sw    x22, 88(t0)
        sw    x23, 92(t0)
        sw    x24, 96(t0)
        sw    x25, 100(t0)
        sw    x26, 104(t0)
        sw    x27, 108(t0)
        sw    x28, 112(t0)
        sw    x29, 116(t0)
        sw    x30, 120(t0)
        sw    x31, 124(t0)
        csrr  t1, mscratch
        sw    t1,  20(t0)          # x5 就是 t0：它原来的值在 mscratch 里

        csrr  t1, mcause           # 只管非法指令
        li    t2, 2
        bne   t1, t2, give_up
        csrr  t1, mtval            # 那条指令的机器码
        li    t2, 0xFE00707F       # 只留 funct7、funct3、opcode
        and   t2, t1, t2
        li    t3, 0x02000033       # mul 的这三段
        bne   t2, t3, give_up

        srli  t2, t1, 13           # rs1 在第 19:15 位：右移 15 再乘 4，就是右移 13 再清掉低两位
        andi  t2, t2, 0x7C
        add   t2, t2, t0
        lw    a0, 0(t2)            # 第一个操作数
        srli  t2, t1, 18           # rs2 在第 24:20 位
        andi  t2, t2, 0x7C
        add   t2, t2, t0
        lw    a1, 0(t2)            # 第二个操作数

        li    a2, 0                # 移位相加：a1 的哪一位是 1，就把 a0 左移那么多位的结果加进来
1:          andi  t2, a1, 1
            beqz  t2, 2f
            add   a2, a2, a0
2:          slli  a0, a0, 1
            srli  a1, a1, 1
            bnez  a1, 1b

        srli  t2, t1, 5            # rd 在第 11:7 位
        andi  t2, t2, 0x7C
        beqz  t2, 3f               # 目的寄存器是 x0：不写
        add   t2, t2, t0
        sw    a2, 0(t2)
3:      csrr  t1, mepc
        addi  t1, t1, 4
        csrw  mepc, t1

        lw    x1,   4(t0)
        lw    x2,   8(t0)
        lw    x3,  12(t0)
        lw    x4,  16(t0)
        lw    x6,  24(t0)
        lw    x7,  28(t0)
        lw    x8,  32(t0)
        lw    x9,  36(t0)
        lw    x10, 40(t0)
        lw    x11, 44(t0)
        lw    x12, 48(t0)
        lw    x13, 52(t0)
        lw    x14, 56(t0)
        lw    x15, 60(t0)
        lw    x16, 64(t0)
        lw    x17, 68(t0)
        lw    x18, 72(t0)
        lw    x19, 76(t0)
        lw    x20, 80(t0)
        lw    x21, 84(t0)
        lw    x22, 88(t0)
        lw    x23, 92(t0)
        lw    x24, 96(t0)
        lw    x25, 100(t0)
        lw    x26, 104(t0)
        lw    x27, 108(t0)
        lw    x28, 112(t0)
        lw    x29, 116(t0)
        lw    x30, 120(t0)
        lw    x31, 124(t0)
        lw    t0,  20(t0)          # 最后才轮到它自己
        mret

give_up:
        ebreak

        .data
        .align 2
frame:  .zero 128
        .zero 64
stack_top:

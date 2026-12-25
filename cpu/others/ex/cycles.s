# 练习 cycles：两条 slti 之间，在四颗核上各要多少个周期？
    li    gp, 1
    li    a0, 0x400
    li    t0, 20
    li    t2, 0
    nop
    nop
    slti  x0, x0, 1             # 从这一条退休开始数
loop:
    lw    t1, 0(a0)
    addi  a0, a0, 4
    add   t2, t2, t1
    slli  t3, t2, 1
    sw    t3, 60(a0)
    addi  t0, t0, -1
    bne   t0, x0, loop          # 前 19 次跳，最后一次不跳
    slti  x0, x0, 2             # 到这一条退休为止
    ebreak

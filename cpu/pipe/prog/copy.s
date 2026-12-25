# 复制 32 个字，再把副本加起来放进 a0（1 + 2 + … + 32 = 528）
        la    a1, src
        la    a2, dst
        li    t0, 32
        li    t1, 1            # 先造出 1、2、3……
        mv    t2, a1
fill:   sw    t1, 0(t2)
        addi  t2, t2, 4
        addi  t1, t1, 1
        ble   t1, t0, fill

copy:   lw    t3, 0(a1)        # 取一个字
        sw    t3, 0(a2)        # 马上存到另一边：取数后马上使用
        addi  a1, a1, 4
        addi  a2, a2, 4
        addi  t0, t0, -1
        bnez  t0, copy

        li    a0, 0
        li    t0, 32
sum:    lw    t3, -4(a2)       # 从后往前加
        add   a0, a0, t3
        addi  a2, a2, -4
        addi  t0, t0, -1
        bnez  t0, sum
        ebreak

        .data
src:    .zero 128
dst:    .zero 128

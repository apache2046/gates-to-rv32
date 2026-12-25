# 搬 256 个字：循环展开成一次四个字，八成的指令是 load 和 store
        li    s0, 0x3000
        li    s1, 0x2000
        li    t0, 64
        li    t1, 0xA5A5A5A5
        mv    t2, s0
fill:   sw    t1, 0(t2)        # 先填 64 个字
        not   t1, t1
        slli  t3, t1, 3
        xor   t1, t1, t3
        addi  t2, t2, 4
        addi  t0, t0, -1
        bnez  t0, fill
        li    s2, 4            # 搬四遍，来回各两遍
again:  mv    t2, s0
        mv    t3, s1
        li    t0, 16
loop:   lw    a0, 0(t2)
        lw    a1, 4(t2)
        lw    a2, 8(t2)
        lw    a3, 12(t2)
        sw    a0, 0(t3)
        sw    a1, 4(t3)
        sw    a2, 8(t3)
        sw    a3, 12(t3)
        addi  t2, t2, 16
        addi  t3, t3, 16
        addi  t0, t0, -1
        bnez  t0, loop
        mv    t4, s0           # 来源和去处对调
        mv    s0, s1
        mv    s1, t4
        addi  s2, s2, -1
        bnez  s2, again
        ebreak

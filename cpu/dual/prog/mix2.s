# 一圈里算两个数，各自马上就存。每圈有两对“算完就存”，可是让它们一起走也快不了：十条指令本来就只用五个周期
        la    a1, t
        li    s0, 3
        li    s1, 7
        li    a0, 32
        .balign 8
loop:   add   t2, s0, s1       # 这两条现在不能一起走
        sw    t2, 0(a1)
        xor   t3, s0, a0       # 这两条也一样
        sw    t3, 4(a1)
        addi  s0, s0, 5
        addi  s1, s1, 9
        addi  a1, a1, 8
        addi  a0, a0, -1
        nop
        bnez  a0, loop
        lw    a4, -8(a1)
        ebreak

        .data
t:      .zero 256

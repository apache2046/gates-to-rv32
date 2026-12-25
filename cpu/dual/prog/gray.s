# 彩色变灰度：灰 = (红 + 2 × 绿 + 蓝) / 4，12 个像素
        la    a1, rgb
        la    a2, gray
        li    a0, 12
        li    s0, 0
loop:   lbu   t0, 0(a1)
        lbu   t1, 1(a1)
        slli  t1, t1, 1
        add   t0, t0, t1
        lbu   t2, 2(a1)
        add   t0, t0, t2
        srli  t0, t0, 2
        sb    t0, 0(a2)
        add   s0, s0, t0       # 顺便把灰度加起来，最后好核对
        addi  a1, a1, 3
        addi  a2, a2, 1
        addi  a0, a0, -1
        bnez  a0, loop
        ebreak

        .data
rgb:    .byte 10, 20, 30, 40, 50, 60, 70, 80, 90, 100, 110, 120, 130, 140, 150, 160, 170, 180
        .byte 190, 200, 210, 220, 230, 240, 250, 255, 0, 5, 15, 25, 35, 45, 55, 65, 75, 85
gray:   .zero 12

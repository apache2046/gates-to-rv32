# 看波形用的小程序：运算、存数、取数、马上要用、跳转，各一条
    li    gp, 1
    li    a0, 5
    li    a1, 3
    li    a3, 0x400
    add   a2, a0, a1            # 5 + 3
    sw    a2, 0(a3)
    lw    a4, 0(a3)
    add   a5, a4, a2            # 马上要用刚取来的数
    bne   a5, x0, over          # 跳
    li    gp, 3                 # 不该执行
over:
    slli  a6, a5, 3
    ebreak

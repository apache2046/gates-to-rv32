# 四条指令的循环，每一圈的末尾往回跳一次。复位之后，预测器要先花 1024 个周期把表清空，所以圈数多一点
    li   s0, 400
    li   a0, 0
    li   a1, 0
    .balign 4
again:
    addi a0, a0, 1
    xor  a1, a1, a0
    addi s0, s0, -1
    bnez s0, again
    li   t0, 0x5555
    li   t1, 0x100000
    sw   t0, 0(t1)
stop:
    j    stop

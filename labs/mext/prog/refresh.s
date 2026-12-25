# add 的两个操作数来自前面两条：t2 早一步算好，t3 要等存储器
    la   s0, cell
    li   s1, 3
again:
    addi t2, s1, 50            # 每圈的值都不同
    lw   t3, 0(s0)
    add  t4, t2, t3
    nop
    nop
    addi s1, s1, -1
    bnez s1, again
    li   t0, 0x5555
    li   t1, 0x100000
    sw   t0, 0(t1)
stop:
    j    stop
    .align 4
cell:
    .word 100

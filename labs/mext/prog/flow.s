# 没有一条需要等：看指令怎样穿过六级，以及一条成立的分支要赔几个周期
    li   a0, 1
    li   a1, 2
    li   a2, 3
    li   t2, 3
again:
    addi a0, a0, 1
    add  a1, a1, a0            # 用到上一条的结果：从 M 段转过来
    xor  a2, a2, a0            # 隔了一条：从 W 段转过来
    addi t2, t2, -1
    bnez t2, again
    addi a3, a0, 0             # 分支成立时，下面这几条已经跟进来了，要作废
    addi a4, a1, 0
    addi a5, a2, 0
    li   t0, 0x5555
    li   t1, 0x100000
    sw   t0, 0(t1)
stop:
    j    stop

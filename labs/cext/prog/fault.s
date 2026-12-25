# 一条 32 位的指令，前一半在存储器的最后两个字节里，后一半在存储器外面
# 存储器是 1 MB：0x80000000 到 0x800fffff（仿真时给 --ram 1M）
    la   t0, handler
    csrw mtvec, t0
    li   s0, 0x800ffffe        # 最后一个半字
    li   t1, 0x0513            # addi a0, … 的低 16 位；最低两位是 11，所以还缺后一半
    sh   t1, 0(s0)
    fence.i                    # 刚写进去的指令，取之前要同步一次
    jr   s0
    .balign 4
handler:
    csrr t2, mcause            # 1：取指访问错误
    csrr t3, mepc              # 是哪条指令
    csrr t4, mtval             # 是哪个地址取不到
    la   s1, result
    sw   t2, 0(s1)
    sw   t3, 4(s1)
    sw   t4, 8(s1)
    li   t0, 0x5555
    li   t1, 0x100000
    sw   t0, 0(t1)
stop:
    j    stop
    .balign 4
result:
    .word 0, 0, 0

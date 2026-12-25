# 一次跳、一次不跳，分支预测总是慢半拍。猜错了，双发射在 EX 段就改道，乱序的要等它提交
        li    a0, 64
        li    t0, 0
        li    s0, 0
loop:   xori  t0, t0, 1
        beqz  t0, skip         # 单数圈不跳，双数圈跳
        addi  s0, s0, 1
skip:   addi  a0, a0, -1
        bnez  a0, loop
        ebreak

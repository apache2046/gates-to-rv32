# 练习 find 的判题程序跑它：运算、取数、存数、跳与不跳的分支、jal、jalr 都有
    li    gp, 1
    li    a0, 0x400
    li    t0, 3
    li    t2, 0
loop:
    sw    t0, 0(a0)
    lw    t1, 0(a0)
    add   t2, t2, t1            # 马上要用刚取来的数
    addi  a0, a0, 4
    addi  t0, t0, -1
    bnez  t0, loop
    beq   t2, x0, never         # 不跳
    jal   ra, sub
    xor   t3, t2, t1
    slli  t4, t3, 5
    ebreak
sub:
    addi  t5, t2, 7
    ret
never:
    li    gp, 3
    ebreak

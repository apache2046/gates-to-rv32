# 练习“先算账，再开机”：六小段，每段从 qN 到 qN_end。整个程序走两圈，只看第二圈（第一圈让 cache 装好）
    li   a0, 100               # 二进制 1100100，7 位
    li   a1, 7
    li   a6, 0
    la   s0, cell
    li   s1, 0
    li   t2, 2
again:

q1: mul  a2, a0, a1
    addi s1, s1, 1
    add  a3, a2, s1
q1_end:
    nop

q2: mul  a2, a0, a1
    add  a3, a2, a0
q2_end:
    nop

q3: mul  a2, a0, a1
    mul  a3, a2, a1
    mul  a4, a3, a1
    add  a5, a4, a0
q3_end:
    nop

q4: divu a2, a0, a1
    add  a3, a2, a0
q4_end:
    nop

q5: lw   a2, 0(s0)             # 读出来的也是 100
    divu a3, a2, a1
q5_end:
    nop

q6: remu a2, a0, a6            # 除以 0
    add  a3, a2, a0
q6_end:
    nop

    addi t2, t2, -1
    bnez t2, again
    li   t0, 0x5555
    li   t1, 0x100000
    sw   t0, 0(t1)
stop:
    j    stop
    .align 4
cell:
    .word 100

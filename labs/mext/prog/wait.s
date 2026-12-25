# 三种“等”放在一起：等除法器，等乘法的结果，等取数的结果
    li   a0, 1000
    li   a1, 7
    la   s0, cell
    li   s1, 0
    li   s2, 0
    li   t2, 2                 # 走两圈：第一圈让 cache 装好，看第二圈
again:
    div  a2, a0, a1            # 1000 ÷ 7 = 142，在 X 段一位一位地算
    addi s1, s1, 1             # 和除法没有关系，但只能跟在后面
    mul  a3, a2, a1            # 142 × 7 = 994，结果到 M 段末尾才有
    sub  a4, a0, a3            # 马上要用它：等一个周期
    lw   a5, 0(s0)
    add  s2, a5, s1            # 取数之后马上使用：也等一个周期
    addi t2, t2, -1
    bnez t2, again
    li   t0, 0x5555            # 往关机口写 0x5555：通过，仿真结束
    li   t1, 0x100000
    sw   t0, 0(t1)
stop:
    j    stop
    .align 4
cell:
    .word 42

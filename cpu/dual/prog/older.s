# 一对里老的那条出了事，新的那条怎么办？
        la    t0, handler
        csrw  mtvec, t0
        la    s0, v
        li    a2, 0
        li    a3, 0
        li    a4, 0
        li    a0, 5
        li    a1, 5
        csrw  mscratch, zero

        beq   a0, a1, over     # ① 要跳，而取指时猜的是不跳：同一对里的 addi 走错了路
        addi  a2, a2, 1
over:   csrw  mscratch, zero

        lw    t1, 1(s0)        # ② 地址没有对齐，引发异常：同一对里的 addi 要当作没来过，回来再做
        addi  a3, a3, 1
        csrw  mscratch, zero

        addi  a4, a4, 1        # ③ 反过来，新的那条引发异常：老的照常做完
        lw    t1, 2(s0)
        ebreak

        .balign 4
handler:                       # 跳过引发异常的那条指令
        csrr  t2, mepc
        addi  t2, t2, 4
        csrw  mepc, t2
        mret

        .data
v:      .word 11, 22

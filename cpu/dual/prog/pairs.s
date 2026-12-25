# 九对指令，每一对能不能一起走？
# 每一对后面隔着一条 csrw：它必须单独走，免得前一对剩下的那条去和后一对配
        la    s0, v
        li    a0, 5
        li    a1, 7
        li    a2, 9
        csrw  mscratch, zero

        add   t0, a0, a1       # ① 谁也不用谁的结果
        sub   t1, a2, a0
        csrw  mscratch, zero

        add   t0, a0, a1       # ② 第二条要用第一条的结果
        addi  t1, t0, 1
        csrw  mscratch, zero

        lw    t0, 0(s0)        # ③ 第二条要改第一条正在用的 s0
        addi  s0, s0, 4
        csrw  mscratch, zero

        addi  t2, a0, 1        # ④ 两条写同一个寄存器
        addi  t2, a1, 2
        csrw  mscratch, zero

        lw    t0, 0(s0)        # ⑤ 两条都访存
        sw    a0, 8(s0)
        csrw  mscratch, zero

        mul   t0, a0, a1       # ⑥ 一条乘法，一条取数
        lw    t1, 4(s0)
        csrw  mscratch, zero

        addi  t3, a0, 1        # ⑦ 分支在后
        beq   a0, a1, wrong
        csrw  mscratch, zero

        beq   a0, a1, wrong    # ⑧ 分支在前
        addi  t4, a0, 2
        csrw  mscratch, zero

        bne   a0, a0, wrong    # ⑨ 两条分支
        bne   a1, a1, wrong
        ebreak
wrong:  li    a0, -1
        ebreak

        .data
v:      .word 11, 22, 33, 44

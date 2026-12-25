# 没对齐的访存。handler 把每次的原因拼进 a0（左移 4 位再放进 mcause），然后跳过那条指令
        la    t0, handler
        csrw  mtvec, t0
        la    t2, buf
        li    a0, 0
        lw    a1, 1(t2)            # 字的地址不是 4 的倍数：原因 4
        li    a3, -1
        sh    a3, 3(t2)            # 半字的地址不是 2 的倍数：原因 6
        lw    a2, 0(t2)            # 还是 0x11223344：上面那条 sh 什么也没有写进去
        sh    a3, 2(t2)            # 对齐的，照常写
        lw    a4, 0(t2)            # 0xFFFF3344
        ebreak                     # a0 = 0x46

handler:
        csrr  s0, mcause
        csrr  s1, mtval            # 出错的地址
        slli  a0, a0, 4
        or    a0, a0, s0
        csrr  t1, mepc
        addi  t1, t1, 4
        csrw  mepc, t1
        mret

        .data
buf:    .word 0x11223344, 0

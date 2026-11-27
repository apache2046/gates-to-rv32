# 没对齐的访存：第 11 章形式验证找出来的那个漏洞，现在有了交代。
# 处理程序把每次的原因记到 a0 里（每次左移 4 位再拼上 mcause），然后跳过那条指令
        la    t0, handler
        csrw  mtvec, t0
        la    t2, buf
        li    a0, 0
        lw    a1, 1(t2)            # 字的地址不是 4 的倍数 → 原因 4
        sh    a0, 3(t2)            # 半字的地址不是 2 的倍数 → 原因 6
        lw    a2, 0(t2)            # 对齐的：正常执行，a2 = 0x11223344（上面那条 sh 没有写进去）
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

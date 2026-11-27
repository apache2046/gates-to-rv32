# 非法指令：处理器不认识的机器码不再让它停下，而是陷入。处理程序记下原因，跳过这条指令
        la    t0, handler
        csrw  mtvec, t0
        li    a0, 0
        .word 0xFFFFFFFF           # 不是任何指令
        addi  a0, a0, 1            # 被跳过之后，从这里继续
        csrr  a3, 0x7C0            # 一个不存在的 CSR：同样算非法指令
        addi  a0, a0, 2            # a0 = 3
        ebreak

handler:
        csrr  s0, mcause           # 2 = 非法指令
        csrr  s1, mtval            # 那条指令的机器码
        csrr  t1, mepc
        addi  t1, t1, 4
        csrw  mepc, t1
        mret

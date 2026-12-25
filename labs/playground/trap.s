# 一次 trap 的来回：ecall 进 handler，handler 打印一个字符，再回来
        la    t0, handler
        csrw  mtvec, t0        # 告诉处理器：发生异常时去哪里
        li    a0, 'O'
        ecall                  # 引发异常 11，跳到 handler
        li    a0, 'K'
        ecall
        ebreak

        .align 2               # handler 的地址要是 4 的倍数
handler:
        li    t1, 0x10000000
        sb    a0, 0(t1)        # “系统调用”做的事：打印 a0
        csrr  t1, mepc         # mepc 里是那条 ecall 的地址
        addi  t1, t1, 4        # 回去时要跳过它，否则没完没了
        csrw  mepc, t1
        mret                   # pc 回到 mepc

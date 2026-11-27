# ecall：程序主动陷入。处理程序把 a0 加 10，然后返回到 ecall 的下一条指令
        la    t0, handler
        csrw  mtvec, t0            # 告诉处理器：陷入时去 handler
        li    a0, 1
        ecall                      # 第一次陷入
        addi  a0, a0, 100          # 回来后从这里继续：a0 = 1 + 10 + 100
        ecall                      # 第二次陷入
        addi  a0, a0, 1000         # a0 = 111 + 10 + 1000 = 1121
        ebreak

handler:
        csrr  s0, mcause           # 为什么来：11 = 来自机器模式的 ecall
        csrr  s1, mepc             # 从哪里来：那条 ecall 的地址
        addi  a0, a0, 10
        addi  t1, s1, 4
        csrw  mepc, t1             # 改成 ecall 的下一条。不改的话，一返回又是 ecall
        mret                       # 返回

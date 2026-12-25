# 三条都有错的指令挨在一起：handler 必须按程序里的先后一条一条看到它们。
# handler 把每次的 mcause 拼进 a0（左移 4 位再放进去），然后跳过那条指令
        la    t0, handler
        csrw  mtvec, t0
        la    t2, buf
        li    a0, 0
        lw    a1, 1(t2)            # 要到 MEM 段才知道地址没对齐：原因 4
        .word 0xFFFFFFFF           # 在 ID 段就知道是非法指令：原因 2
        ecall                      # 也是在 ID 段就知道：原因 11
        ebreak                     # a0 = 0x42B：先 4，再 2，再 B

handler:
        csrr  s0, mcause
        slli  a0, a0, 4
        or    a0, a0, s0
        csrr  s1, mepc
        addi  s1, s1, 4
        csrw  mepc, s1
        mret

        .data
buf:    .word 0, 0

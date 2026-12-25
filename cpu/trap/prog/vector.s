# 向量模式：mtvec 的最低位写成 1，第 n 号中断直接从 基址 + 4n 进去；异常仍然走基址。
# 每个入口只有 4 个字节，正好放一条跳转指令，所以这张表是一串 j
        .equ  MSIP,     0x02000000 # 往这里写 1，就给自己发一个软件中断
        .equ  MTIME,    0x0200BFF8
        .equ  MTIMECMP, 0x02004000

        la    t0, table
        addi  t0, t0, 1            # 最低位 = 1：向量模式
        csrw  mtvec, t0
        li    a0, 0                # 哪个入口被走过，就把自己的编号拼进 a0
        li    t0, 0x88
        csrw  mie, t0              # 软件中断和定时器中断都打开
        csrsi mstatus, 8

        li    s0, MSIP
        li    t0, 1
        sw    t0, 0(s0)            # 软件中断：从 table + 12 进
1:          beqz a0, 1b
        ecall                      # 异常：从 table + 0 进
        li    t0, MTIME
        lw    t1, 0(t0)
        li    s1, MTIMECMP
        sw    zero, 4(s1)
        sw    t1, 0(s1)            # 定时器中断，马上就到：从 table + 28 进
        li    t2, 0x300
2:          bltu a0, t2, 2b
        ebreak                     # a0 = 0x3B7：先 3，再 B，再 7

        .align 6                   # 基址按 64 字节对齐
table:
        j     on_exception         # 第 0 个：所有的异常
        j     bad
        j     bad
        j     on_soft              # 第 3 个：软件中断
        j     bad
        j     bad
        j     bad
        j     on_timer             # 第 7 个：定时器中断

on_exception:
        csrr  t6, mcause           # 异常有很多种，还得自己问一句是谁
        slli  a0, a0, 4
        or    a0, a0, t6
        csrr  t6, mepc
        addi  t6, t6, 4            # ecall 之后要跳过它
        csrw  mepc, t6
        mret
on_soft:
        sw    zero, 0(s0)          # 撤掉请求
        slli  a0, a0, 4
        ori   a0, a0, 3
        mret                       # 中断不用改 mepc
on_timer:
        li    t6, -1
        sw    t6, 4(s1)            # 把下一次约到天荒地老
        slli  a0, a0, 4
        ori   a0, a0, 7
        mret
bad:    ebreak

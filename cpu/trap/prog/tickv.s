# 和 tick.s 做同样的事，只是改用向量模式：定时器中断直接从自己的入口进来，不必再问是谁
        .equ  MTIME,    0x0200BFF8
        .equ  MTIMECMP, 0x02004000
        .equ  PERIOD,   200

        la    sp, stack_top
        la    t0, vector
        addi  t0, t0, 1            # 最低位 = 1：向量模式
        csrw  mtvec, t0
        li    t0, MTIME
        lw    t1, 0(t0)
        addi  t1, t1, PERIOD
        li    t0, MTIMECMP
        sw    zero, 4(t0)
        sw    t1, 0(t0)
        li    t0, 0x80
        csrw  mie, t0
        csrsi mstatus, 8

        li    a0, 0                # 主程序：1 + 2 + … + 100
        li    t0, 100
sum:
            add   a0, a0, t0
            addi  t0, t0, -1
            bnez  t0, sum
        ebreak

        .align 6
vector:
        j     unexpected           # 0：异常
        j     unexpected
        j     unexpected
        j     unexpected           # 3：软件中断
        j     unexpected
        j     unexpected
        j     unexpected
        j     save                 # 7：定时器中断

save:
        addi  sp, sp, -16
        sw    t0, 0(sp)
        sw    t1, 4(sp)
work:
        li    t0, MTIMECMP
        lw    t1, 0(t0)
        addi  t1, t1, PERIOD
        sw    t1, 0(t0)
        la    t0, ticks
        lw    t1, 0(t0)
        addi  t1, t1, 1
        sw    t1, 0(t0)
restore:
        lw    t1, 4(sp)
        lw    t0, 0(sp)
        addi  sp, sp, 16
        mret
unexpected:
        ebreak

        .data
ticks:  .word 0
        .zero 60
stack_top:

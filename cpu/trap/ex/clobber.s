# 练习 clobber：主程序算一个校验和，结果本该总是同一个数。装上这个定时器 handler 之后，它就不对了。
# 错全在 handler 里，一共两处：一处每次都出事；另一处有时出事、有时不出事，要看中断正好落在哪里。
# 找出来，改掉。主程序不用动。检查时 PERIOD 从 60 一直试到 160，每一次都要算对。
        .equ  MTIME,    0x0200BFF8
        .equ  MTIMECMP, 0x02004000
        .equ  PERIOD,   97

        la    sp, stack_top
        la    t0, handler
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

        li    a0, 0                # 主程序：逐个字地混进校验和
        la    t0, words
        li    t2, 16
next:
            lw    t1, 0(t0)
            add   a0, a0, t1
            slli  t1, a0, 5
            srli  a0, a0, 27
            or    a0, a0, t1       # 循环左移 5 位
            addi  t0, t0, 4
            addi  t2, t2, -1
            bnez  t2, next
        csrci mstatus, 8
        ebreak                     # a0 应当是 0xC51D8ADD

handler:
        addi  sp, sp, -16
        sw    t0, 0(sp)
        sw    t2, 4(sp)
        li    t0, MTIMECMP         # 约下一次
        lw    t1, 0(t0)
        addi  t1, t1, PERIOD
        sw    t1, 0(t0)
        la    t0, ticks            # 计数加一
        lw    t2, 0(t0)
        addi  t2, t2, 1
        sw    t2, 0(t0)
        csrr  t0, mepc             # 回到下一条指令
        addi  t0, t0, 4
        csrw  mepc, t0
        lw    t2, 4(sp)
        lw    t0, 0(sp)
        addi  sp, sp, 16
        mret

        .data
words:  .word 0x3C6EF372, 0xBB67AE85, 0x6A09E667, 0xA54FF53A, 0x510E527F, 0x9B05688C, 0x1F83D9AB, 0x5BE0CD19
        .word 0x428A2F98, 0x71374491, 0xB5C0FBCF, 0xE9B5DBA5, 0x3956C25B, 0x59F111F1, 0x923F82A4, 0xAB1C5ED5
ticks:  .word 0
        .zero 60
stack_top:

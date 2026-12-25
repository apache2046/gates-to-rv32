# switch.S：定时器一响，就换另一个线程上来。每个线程有自己的栈，被换下去时寄存器和 mepc 都留在栈上，
# 所以“一个线程此刻的样子”用一个数就能表示：它的 sp。schedule() 收下旧线程的 sp，交回新线程的 sp。
# gp（x3）和 tp（x4）两个线程用的是同一个值，不用换。
        .section .text.trap_entry, "ax"
        .globl  trap_entry
        .balign 4
trap_entry:
        addi    sp, sp, -128
        .irp    n, 1,5,6,7,8,9,10,11,12,13,14,15,16,17,18,19,20,21,22,23,24,25,26,27,28,29,30,31
        sw      x\n, 4*\n(sp)
        .endr
        csrr    t0, mepc
        sw      t0, 0(sp)
        mv      a0, sp
        csrr    a1, mcause
        csrr    a2, mtval
        call    schedule
        mv      sp, a0                          # 从这一行起，用的是另一个线程的栈
        lw      t0, 0(sp)
        csrw    mepc, t0
        .irp    n, 1,5,6,7,8,9,10,11,12,13,14,15,16,17,18,19,20,21,22,23,24,25,26,27,28,29,30,31
        lw      x\n, 4*\n(sp)
        .endr
        addi    sp, sp, 128
        mret

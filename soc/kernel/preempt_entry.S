# preempt_entry.S —— 第二步用的 trap 入口：sw/lib/trap.S 再多存两个 CSR。
# 处理函数里会换人。等这个任务再回来的时候，mepc 和 mstatus 早就被别的任务的中断改写过了，所以和寄存器一起存在自己的栈上。
        .text
        .balign 4
        .globl  trap_entry
trap_entry:
        addi    sp, sp, -80             # 18 个字，凑成 16 的倍数
        sw      ra,  0(sp)
        sw      t0,  4(sp)
        sw      t1,  8(sp)
        sw      t2, 12(sp)
        sw      a0, 16(sp)
        sw      a1, 20(sp)
        sw      a2, 24(sp)
        sw      a3, 28(sp)
        sw      a4, 32(sp)
        sw      a5, 36(sp)
        sw      a6, 40(sp)
        sw      a7, 44(sp)
        sw      t3, 48(sp)
        sw      t4, 52(sp)
        sw      t5, 56(sp)
        sw      t6, 60(sp)
        csrr    t0, mepc                # 被打断在哪里
        csrr    t1, mstatus             # 被打断之前中断开着没有（MPIE）、在哪个特权级（MPP）
        sw      t0, 64(sp)
        sw      t1, 68(sp)
        call    trap_handler            # 进去的是一个任务，回来的可能是另一个：sp 已经换了
        lw      t0, 64(sp)
        lw      t1, 68(sp)
        csrw    mepc, t0
        csrw    mstatus, t1
        lw      ra,  0(sp)
        lw      t0,  4(sp)
        lw      t1,  8(sp)
        lw      t2, 12(sp)
        lw      a0, 16(sp)
        lw      a1, 20(sp)
        lw      a2, 24(sp)
        lw      a3, 28(sp)
        lw      a4, 32(sp)
        lw      a5, 36(sp)
        lw      a6, 40(sp)
        lw      a7, 44(sp)
        lw      t3, 48(sp)
        lw      t4, 52(sp)
        lw      t5, 56(sp)
        lw      t6, 60(sp)
        addi    sp, sp, 80
        mret

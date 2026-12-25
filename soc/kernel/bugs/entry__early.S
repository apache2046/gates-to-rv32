# entry.S —— 中断、异常、系统调用，都从 trap_entry 进来，从 trap_exit 出去。
#
# 和 sw/lib/trap.S 比，多存了五样：mepc、mstatus、sp、gp、tp。handler 里可能换了任务，等这个任务再回来，
# 这几个寄存器早就被别的任务用过了。存在栈上的这 24 个字叫 trap frame，排列和 kernel.h 里的 frame_t 一样。
#
# mscratch 的约定：在 U 态运行时，它放着这个任务的内核栈的栈顶；在 M 态运行时，它是 0。
        .text
        .balign 4                       # mtvec 的低两位是模式，入口要按 4 字节对齐
        .globl  trap_entry, trap_exit, task_start
trap_entry:
        csrrw   sp, mscratch, sp        # 一条指令对换两个寄存器：别的寄存器一个也不用动
        bnez    sp, 1f                  # 从 U 态来的：sp 已经是内核栈，用户的 sp 在 mscratch 里
        csrr    sp, mscratch            # 从 M 态来的：换来的是 0，拿回原来的 sp 接着用
1:      addi    sp, sp, -96
        sw      ra,  0(sp)              # C 函数可以随便改的 16 个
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
        csrr    t0, mepc
        csrr    t1, mstatus
        csrrw   t2, mscratch, zero      # 进来之前的 sp；写 0：从现在起，人在内核里
        sw      t0, 64(sp)
        sw      t1, 68(sp)
        sw      t2, 72(sp)
        sw      gp, 76(sp)
        sw      tp, 80(sp)
        .option push
        .option norelax
        la      gp, __global_pointer$   # U 态的程序可能改过 gp，内核不能指望它
        .option pop
        mv      a0, sp
        csrr    a1, mcause
        csrr    a2, mtval
        call    kernel_trap             # kernel_trap(frame, mcause, mtval)

trap_exit:                              # 新的 U 态任务第一次运行，也从这里开始
        lw      t0, 64(sp)
        lw      t1, 68(sp)
        csrw    mepc, t0
        csrw    mstatus, t1             # 这时中断还关着：存的时候 MIE 已经是 0，等 mret 才打开
        li      t2, 0x1800              # MPP = 00：要回 U 态，把内核栈的栈顶放回 mscratch
        and     t2, t1, t2
        bnez    t2, 2f
        addi    t2, sp, 96
        csrw    mscratch, t2
2:      csrsi   mstatus, 8              # 早点打开中断，响应快一些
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
        lw      gp, 76(sp)
        lw      tp, 80(sp)
        lw      sp, 72(sp)              # 最后才是 sp：前面每一条都要靠它
        mret

# M 态的新任务第一次被换上来，switch_to 的 ret 会到这里。s0 是任务函数，s1 是参数，task_create 放好的
task_start:
        csrsi   mstatus, 8              # 不是从 trap 返回的，没有 mret 替它开中断，自己来
        mv      a0, s1
        jalr    s0
        call    task_exit

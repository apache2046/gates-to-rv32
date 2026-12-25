# 练习：这是 sw/lib/trap.S 的一份复制品。用 .cfi_ 开头的几行告诉 GDB，进来的时候寄存器都存到哪里去了。检查：make grade-unwind
# trap.S —— 中断和异常的入口。硬件只记下 mepc、mcause、mtval，关掉中断，跳到这里；32 个寄存器一个也没有保存。
# 被打断的程序不知道自己被打断过，所以这里改动的寄存器必须原样还回去。
#   C 函数可以随便改的 16 个（ra、t0 – t6、a0 – a7）由这里存进栈里；其余的，C 函数自己用的时候会存、会还。
#ifdef __riscv_zicsr
        .section .text.trap_entry, "ax"
        .globl  trap_entry
        .balign 4                       # mtvec 的低两位是模式，所以入口必须按 4 字节对齐
trap_entry:
        addi    sp, sp, -64             # ABI 规定 sp 总是 16 的倍数，16 个寄存器正好 64 字节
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
        csrr    a0, mcause              # trap_handler(mcause, mepc, mtval)
        csrr    a1, mepc
        csrr    a2, mtval
        call    trap_handler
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
        addi    sp, sp, 64
        mret                            # 回到 mepc，并且把中断打开
#endif

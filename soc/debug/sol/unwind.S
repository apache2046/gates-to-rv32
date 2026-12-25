# trap.S —— 中断和异常的入口。硬件只记下 mepc、mcause、mtval，关掉中断，跳到这里；32 个寄存器一个也没有保存。
# 被打断的程序不知道自己被打断过，所以这里改动的寄存器必须原样还回去。
#   C 函数可以随便改的 16 个（ra、t0 – t6、a0 – a7）由这里存进栈里；其余的，C 函数自己用的时候会存、会还。
#ifdef __riscv_zicsr
        .cfi_sections .debug_frame      # 只给调试器看的段；默认是 .eh_frame
        .section .text.trap_entry, "ax"
        .globl  trap_entry
        .balign 4                       # mtvec 的低两位是模式，所以入口必须按 4 字节对齐
trap_entry:
        .cfi_startproc
        .cfi_signal_frame               # 这一层不是谁调用的，是硬件跳进来的
        .cfi_return_column mepc         # 它的“返回地址”在 mepc 里，不在 ra 里
        addi    sp, sp, -64             # ABI 规定 sp 总是 16 的倍数，16 个寄存器正好 64 字节
        .cfi_def_cfa_offset 64          # 进来之前的 sp 比现在高 64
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
        .cfi_offset ra, -64
        .cfi_offset t0, -60
        .cfi_offset t1, -56
        .cfi_offset t2, -52
        .cfi_offset a0, -48
        .cfi_offset a1, -44
        .cfi_offset a2, -40
        .cfi_offset a3, -36
        .cfi_offset a4, -32
        .cfi_offset a5, -28
        .cfi_offset a6, -24
        .cfi_offset a7, -20
        .cfi_offset t3, -16
        .cfi_offset t4, -12
        .cfi_offset t5, -8
        .cfi_offset t6, -4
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
        .cfi_endproc
#endif

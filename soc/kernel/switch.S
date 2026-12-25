# switch.S —— 换一个任务来运行。这几十行是整个内核里唯一非用汇编写不可的“魔法”：C 语言没有“换一个栈”的说法。
#
#   void switch_to(uint32_t **save, uint32_t *load);
#     把正在运行的任务的寄存器存进它自己的栈，栈顶的地址记在 *save；
#     再从 load 指着的那个栈上，把另一个任务的寄存器取回来，接着运行它。
#
# 只存 14 个：ra、sp、s0 – s11。其余的不用管，因为 switch_to 是被 C 函数“调用”的，
# 按照调用约定，编译器本来就当 t0 – t6、a0 – a7 会被改掉，要紧的早就自己存好了。
# 用它的时候中断要关着：换到一半，寄存器一半是这个任务的，一半是那个任务的。
        .text
        .globl  switch_to
switch_to:
        addi    sp, sp, -64             # 13 个寄存器占 52 字节；sp 要一直是 16 的倍数，所以取 64
        sw      ra,  0(sp)
        sw      s0,  4(sp)
        sw      s1,  8(sp)
        sw      s2, 12(sp)
        sw      s3, 16(sp)
        sw      s4, 20(sp)
        sw      s5, 24(sp)
        sw      s6, 28(sp)
        sw      s7, 32(sp)
        sw      s8, 36(sp)
        sw      s9, 40(sp)
        sw      s10, 44(sp)
        sw      s11, 48(sp)
        sw      sp, 0(a0)               # 第 14 个是 sp 自己：不能存在栈里，不然就找不到它了

        mv      sp, a1                  # 换人就发生在这一条：从这里起，脚下是另一个任务的栈

        lw      ra,  0(sp)
        lw      s0,  4(sp)
        lw      s1,  8(sp)
        lw      s2, 12(sp)
        lw      s3, 16(sp)
        lw      s4, 20(sp)
        lw      s5, 24(sp)
        lw      s6, 28(sp)
        lw      s7, 32(sp)
        lw      s8, 36(sp)
        lw      s9, 40(sp)
        lw      s10, 44(sp)
        lw      s11, 48(sp)
        addi    sp, sp, 64
        ret                             # ra 是刚取回来的：回到那个任务上一次调用 switch_to 的地方

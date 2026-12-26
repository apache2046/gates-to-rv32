# raw_loop(a0 = 要发的字，a1 = 几个，a2 = 0x2800_0000)：一个接一个地交换，收回来的放回原处。最后一个写到 a2 + 4，做完放开片选。
# 只用寄存器，不碰栈，也不跳到别处去，所以整段可以搬到片上 RAM 里执行（见 flash.c）
        .section .text.raw_loop, "ax"
        .globl  raw_loop, raw_loop_end
        .balign 4
raw_loop:
        lw      t0, 0(a0)
        addi    a1, a1, -1
        bnez    a1, 1f
        addi    a2, a2, 4
1:      sw      t0, 0(a2)
        lw      t0, 0(a2)
        sw      t0, 0(a0)
        addi    a0, a0, 4
        bnez    a1, raw_loop
        ret
raw_loop_end:

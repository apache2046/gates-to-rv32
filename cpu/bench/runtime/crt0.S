# 裸机程序的开头和结尾（大地图：RAM 从 0x8000_0000 开始）。
# C 程序开始之前要有人做三件事：设好栈指针和 gp，把 .bss 清零，然后才能调用 main。
# main 的返回值写进关机口 0x0010_0000：0 是通过，别的数是错误代码。
    .section .text.init, "ax"
    .globl _start
_start:
    .option push
    .option norelax                  # 这时 gp 还没有值，不许链接器把下面这条改成“相对 gp 寻址”
    la    gp, __global_pointer$
    .option pop
    la    sp, __stack_top
    # 其余的寄存器清零。C 函数一开头就把要用的 s0 – s11 存进栈里，不管有没有人写过它们；
    # 而寄存器上电时是随机数，和 ISS 逐条对照时，存出去的内容就会不一样
    .irp  r, x1, x4, x5, x6, x7, x8, x9, x10, x11, x12, x13, x14, x15, x16, x17, x18, x19, x20, x21, x22, x23, x24, x25, x26, x27, x28, x29, x30, x31
    li    \r, 0
    .endr
    la    t0, unexpected
    csrw  mtvec, t0

    la    t0, __bss_start
    la    t1, __bss_end
1:  bgeu  t0, t1, 2f
    sw    zero, 0(t0)
    addi  t0, t0, 4
    j     1b
2:  call  main

    .globl _exit
_exit:
    li    t0, 0x5555
    beqz  a0, 3f
    slli  a0, a0, 16                 # (代码 << 16) | 0x3333
    li    t0, 0x3333
    or    t0, t0, a0
3:  li    t1, 0x00100000
    sw    t0, 0(t1)
4:  j     4b

# 这些程序不该有任何异常。真的来了，就带着 100 + mcause 退出，省得死在这里没有声音
    .balign 4
unexpected:
    csrr  a0, mcause
    addi  a0, a0, 100
    andi  a0, a0, 255
    j     _exit

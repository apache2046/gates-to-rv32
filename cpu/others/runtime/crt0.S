# 程序的开头和结尾。和 cpu/bench/runtime/crt0.S 只差两处，为的是任何一颗 RV32I 处理器都能跑：
#   · 一条 CSR 指令也没有：PicoRV32 没有 mtvec，SERV 可以不带 CSR；
#   · RAM 从 0 开始，用 ebreak 结束，gp = 1 表示通过（官方指令测试的约定）。
    .section .text.init, "ax"
    .globl _start
_start:
    .option push
    .option norelax                  # 这时 gp 还没有值，不许链接器把下面这条改成“相对 gp 寻址”
    la    gp, __global_pointer$
    .option pop
    la    sp, __stack_top
    # 其余的寄存器清零：上电时它们是随机数，C 函数会把它们存进栈里，和 ISS 对照时内容就不一样了
    .irp  r, x1, x4, x5, x6, x7, x8, x9, x10, x11, x12, x13, x14, x15, x16, x17, x18, x19, x20, x21, x22, x23, x24, x25, x26, x27, x28, x29, x30, x31
    li    \r, 0
    .endr
    la    t0, __bss_start
    la    t1, __bss_end
1:  bgeu  t0, t1, 2f
    sw    zero, 0(t0)
    addi  t0, t0, 4
    j     1b
2:  call  main

    .globl _exit
_exit:                               # a0 = 0 是通过；别的数 n 变成 gp = 2n + 1
    slli  gp, a0, 1
    ori   gp, gp, 1
    ebreak
3:  j     3b

# 裸机程序的开头和结尾，给没有 CSR 的几颗小核用。做的事和 cpu/bench/runtime/crt0.S 相同，
# 只少一条 csrw mtvec：单周期、多周期、五级流水还没有 trap，也没有 CSR，遇到 csrw 就停机了。
    .section .text.init, "ax"
    .globl _start
_start:
    .option push
    .option norelax                  # 这时 gp 还没有值，不许链接器把下面这条改成“相对 gp 寻址”
    la    gp, __global_pointer$
    .option pop
    la    sp, __stack_top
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
_exit:                               # main 的返回值写进关机口：0 是通过，别的数是错误代码
    li    t0, 0x5555
    beqz  a0, 3f
    slli  a0, a0, 16
    li    t0, 0x3333
    or    t0, t0, a0
3:  li    t1, 0x00100000
    sw    t0, 0(t1)
4:  j     4b

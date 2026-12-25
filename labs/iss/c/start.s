# 启动代码：处理器从地址 0 开始执行，第一件事就是这里
        .section .init
        .globl _start
_start: la    sp, stack_top         # 有了栈，才能调用函数
        la    t0, bss_start         # 没有初值的全局变量，在这里清零
        la    t1, bss_end
clear:  bgeu  t0, t1, ready
        sw    zero, 0(t0)
        addi  t0, t0, 4
        j     clear
ready:  call  main
        ebreak                      # main 返回以后停机，返回值留在 a0

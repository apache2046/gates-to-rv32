# crt0.S —— 处理器复位以后执行的第一段程序。C 的 main 开始之前，有几件事必须有人先做。
        .section .init, "ax"
        .globl  _start
_start:
        .option push
        .option norelax                 # gp 还没有值，下面这条不许被改写成“相对 gp 寻址”
        la      gp, __global_pointer$   # 1. gp：指向小数据区的中间，近处的全局变量用它寻址，一条指令就够
        .option pop
        la      sp, __stack_top         # 2. sp：栈顶是 RAM 的最高处，栈从那里往下长
#ifdef __riscv_zicsr
        la      t0, trap_entry          # 3. mtvec：从现在起，出了异常有人管
        csrw    mtvec, t0
#endif
        la      t0, __bss_start         # 4. .bss 清零：C 规定，没有初值的全局变量一律是 0
        la      t1, __bss_end
1:      bgeu    t0, t1, 2f
        sw      zero, 0(t0)
        addi    t0, t0, 4
        j       1b
2:      li      a0, 0                   # 5. 调用 main(0, NULL)
        li      a1, 0
        call    main
        call    exit                    # 6. main 的返回值已经在 a0 里，正好是 exit 的参数

# 启动代码：处理器复位后执行的第一段程序。C 的 main 开始之前，有三件事必须有人先做。
        .section .init
        .globl  _start
_start:
        la      sp, __stack_top         # 1. 栈指针：指向 RAM 的最高处，栈从那里往下长
        la      t0, __bss_start         # 2. 把 .bss 段清零：C 规定没有初值的全局变量一律是 0
        la      t1, __bss_end
1:      bgeu    t0, t1, 2f
        sw      zero, 0(t0)
        addi    t0, t0, 4
        j       1b
2:      call    main                    # 3. 调用 main
        ebreak                          # main 返回了：停机

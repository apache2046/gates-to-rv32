# C 的一句话：d = a + b - c;
        li    a0, 7            # a = 7      四个变量各住一个寄存器
        li    a1, 5            # b = 5
        li    a2, 2            # c = 2
        add   t0, a0, a1       # t0 = a + b     一条指令只做一次运算，中间结果放进 t0
        sub   a3, t0, a2       # d = t0 - c
        ebreak                 # 停机

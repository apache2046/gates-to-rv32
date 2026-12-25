# 18 条新指令各用一次。先在模拟器上看每条做了什么（make iss-demo），再在你的处理器上逐条核对（make cosim-demo）
        li     a0, 0x00F0005C
        li     a1, 0xFFFFFF85         # 有符号看是 -123，无符号看是一个很大的数
        andn   s0, a0, a1             # a0 里去掉 a1 有的那些位
        orn    s1, a0, a1
        xnor   s2, a0, a1
        clz    s3, a0                 # 最高的 1 前面有几个 0
        ctz    s4, a0                 # 最低的 1 后面有几个 0
        cpop   s5, a0                 # 一共几个 1
        min    s6, a0, a1             # 有符号：-123 小
        minu   s7, a0, a1             # 无符号：a0 小
        max    s8, a0, a1
        maxu   s9, a0, a1
        sext.b s10, a1
        sext.h s11, a1
        zext.h t0, a1
        li     a2, 12
        rol    t1, a0, a2             # 最高的 3 个十六进制位转到最低
        ror    t2, a0, a2
        rori   t3, a0, 12             # 移位量写在指令里，结果和上一条一样
        orc.b  t4, a0                 # 不是 0 的字节全变成 FF
        rev8   t5, a0                 # 四个字节倒过来
        ebreak

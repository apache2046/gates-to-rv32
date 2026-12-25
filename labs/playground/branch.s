# 循环末尾的分支要花多少：两种写法都算 1 + 2 + … + 12 = 78
        li    a0, 0            # 写法一：一圈加一个数
        li    t0, 12
one:    add   a0, a0, t0
        addi  t0, t0, -1
        bnez  t0, one          # 往回跳 11 次

        li    a1, 0            # 写法二：一圈加三个数，跳得就少了
        li    t0, 12
three:  addi  t1, t0, -1
        addi  t2, t0, -2
        add   a1, a1, t0
        add   a1, a1, t1
        add   a1, a1, t2
        addi  t0, t0, -3
        bnez  t0, three        # 往回跳 3 次
        ebreak

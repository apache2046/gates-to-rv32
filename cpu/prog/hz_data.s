# 数据 hazard：后面的指令要用前面刚算出来的结果，两条指令之间的距离分别是 1、2、3、4
        li    t0, 100          # t0 原来是 100
        nop
        nop
        nop
        li    t0, 5            # 把 t0 改成 5
        addi  t1, t0, 1        # 距离 1：紧挨着就读 t0，应得 6
        addi  t2, t0, 2        # 距离 2：应得 7
        addi  t3, t0, 3        # 距离 3：应得 8
        addi  t4, t0, 4        # 距离 4：应得 9
        ebreak

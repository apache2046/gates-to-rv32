# 冒泡排序 32 个字：一半是 load / store，一半是比较和分支。结果放在 0x3000
        li    s0, 0x3000       # 数组
        li    s1, 32           # 个数
        # 先填上看上去随机的数：x = x × 5 + 0x2F6E2B1，不用乘法，写成移位加加法
        li    t0, 0x1234567
        li    t2, 0x2F6E2B1
        mv    t3, s0
        mv    t4, s1
fill:   slli  t1, t0, 2
        add   t0, t0, t1
        add   t0, t0, t2
        sw    t0, 0(t3)
        addi  t3, t3, 4
        addi  t4, t4, -1
        bnez  t4, fill
        # 每一趟把最大的推到最后
        addi  s2, s1, -1       # 这一趟要比较几次
outer:  mv    t3, s0
        mv    t4, s2
inner:  lw    a0, 0(t3)
        lw    a1, 4(t3)
        bgeu  a1, a0, noswap
        sw    a1, 0(t3)
        sw    a0, 4(t3)
noswap: addi  t3, t3, 4
        addi  t4, t4, -1
        bnez  t4, inner
        addi  s2, s2, -1
        bnez  s2, outer
        ebreak

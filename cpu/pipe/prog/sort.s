# 冒泡排序：把 16 个数从小到大排好，再把它们揉成一个校验值放进 a0（h = h × 31 + 数）
        la    s0, arr
        li    s1, 16           # 还没排好的数有几个
outer:  addi  s1, s1, -1       # 每一趟把最大的那个推到末尾
        beqz  s1, check
        mv    t0, s0           # t0 指向正在比较的一对
        mv    t1, s1           # 这一趟要比较几对
inner:  lw    t2, 0(t0)
        lw    t3, 4(t0)
        ble   t2, t3, skip     # 刚取到 t3 就要比较：取数后马上使用
        sw    t3, 0(t0)        # 次序反了，交换
        sw    t2, 4(t0)
skip:   addi  t0, t0, 4
        addi  t1, t1, -1
        bnez  t1, inner
        j     outer

check:  li    a0, 0
        li    t1, 16
next:   lw    t2, 0(s0)
        slli  t3, a0, 5
        sub   a0, t3, a0       # a0 × 31
        add   a0, a0, t2
        addi  s0, s0, 4
        addi  t1, t1, -1
        bnez  t1, next
        ebreak

        .data
arr:    .word 170, -45, 75, 90, 802, 24, 2, 66, -300, 17, 5, 5, 1024, -1, 0, 333

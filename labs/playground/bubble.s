# 冒泡排序：把 8 个有符号数从小到大排好
        la    s0, nums
        li    s1, 8
pass:   addi  s1, s1, -1       # 每走一趟，最大的沉到最后，下一趟少比一次
        blez  s1, done
        mv    t0, s0           # t0：相邻两个数里前一个的地址
        mv    t1, s1           # t1：这一趟还要比几次
next:   lw    t2, 0(t0)
        lw    t3, 4(t0)
        ble   t2, t3, keep     # 次序对，不动
        sw    t3, 0(t0)        # 次序反了，交换
        sw    t2, 4(t0)
keep:   addi  t0, t0, 4
        addi  t1, t1, -1
        bnez  t1, next
        j     pass
done:   ebreak

        .data
nums:   .word 52, -7, 19, 3, 88, -40, 0, 21

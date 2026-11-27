# 练习 9.2：找出数组里最大的数，放在 a0。数组里有 count 个有符号的 32 位数。
        la    t0, array        # t0：指向当前元素
        la    t1, count
        lw    t1, 0(t1)        # t1：元素个数
        lw    a0, 0(t0)        # 先假定第 0 个最大
        # TODO：用一个循环比较其余的元素
        ebreak

        .data
count:  .word 8
array:  .word 17, -4, 93, 0, 56, -120, 92, 5

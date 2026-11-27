# 练习 9.2 参考答案
        la    t0, array        # t0：指向当前元素
        la    t1, count
        lw    t1, 0(t1)        # t1：还剩几个元素没看
        lw    a0, 0(t0)        # 先假定第 0 个最大
loop:   addi  t1, t1, -1
        beqz  t1, done
        addi  t0, t0, 4        # 一个元素占 4 个字节
        lw    t2, 0(t0)
        bge   a0, t2, loop     # 有符号比较：a0 >= t2 就不用换
        mv    a0, t2
        j     loop
done:   ebreak

        .data
count:  .word 8
array:  .word 17, -4, 93, 0, 56, -120, 92, 5

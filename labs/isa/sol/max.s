# 数组里的最大值
#   int max(int *v, int n)      a0 = 数组的地址，a1 = 元素个数（至少 1 个）；返回值放在 a0

main:   li    sp, 0x1000
        la    a0, array
        li    a1, 8
        jal   max
        ebreak

max:    lw    t0, 0(a0)        # t0：到目前为止最大的
        slli  t1, a1, 2
        add   t1, a0, t1       # t1：数组结束的地址
next:   addi  a0, a0, 4        # 指向下一个元素
        bgeu  a0, t1, done     # 到头了（地址是无符号数）
        lw    t2, 0(a0)
        bge   t0, t2, next     # 手里的不比它小，不用换（元素是有符号数）
        mv    t0, t2
        j     next
done:   mv    a0, t0
        ret

        .data
array:  .word 17, -4, 93, 0, 56, -120, 92, 5

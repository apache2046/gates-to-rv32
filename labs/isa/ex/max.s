# 练习：数组里的最大值
#   int max(int *v, int n)      a0 = 数组的地址，a1 = 元素个数（至少 1 个）；返回值放在 a0
# 元素是有符号的 32 位数。用 t0 – t6 和 a0 – a7 就够了，不必碰栈。

main:   li    sp, 0x1000       # 这一段是给你自己试跑用的：make try-max
        la    a0, array
        li    a1, 8
        jal   max
        ebreak                 # 停在这里时，a0 应当是 93

max:    lw    t0, 0(a0)        # t0：到目前为止最大的。先假定是第 0 个
        # TODO：写一个循环，把其余的元素逐个和 t0 比较，比它大就换掉

        mv    a0, t0
        ret

        .data
array:  .word 17, -4, 93, 0, 56, -120, 92, 5

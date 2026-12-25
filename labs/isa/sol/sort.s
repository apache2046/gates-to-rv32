# 冒泡排序
#   void sort(int *v, int n)    a0 = 数组的地址，a1 = 元素个数（可能是 0 或 1）；从小到大排好，放回原处

main:   li    sp, 0x1000
        la    a0, array
        li    a1, 6
        jal   sort
        ebreak

sort:   addi  a1, a1, -1       # 这一遍要比较 n - 1 对
        blez  a1, done         # 只剩 0 个或 1 个：已经排好
        mv    t0, a0           # t0：指向一对里的前一个
        mv    t1, a1           # t1：这一遍还剩几对
pair:   lw    t2, 0(t0)
        lw    t3, 4(t0)
        ble   t2, t3, keep     # 次序对（有符号数），不用换
        sw    t3, 0(t0)
        sw    t2, 4(t0)
keep:   addi  t0, t0, 4
        addi  t1, t1, -1
        bnez  t1, pair
        j     sort             # 最大的已经沉底，前面 n - 1 个再来一遍
done:   ret

        .data
array:  .word 5, -2, 9, 0, 5, 1

# 练习：冒泡排序
#   void sort(int *v, int n)    a0 = 数组的地址，a1 = 元素个数（可能是 0 或 1）；从小到大排好，放回原处
# 办法：从头到尾走一遍，相邻的两个次序不对就交换。走完一遍，最大的那个就沉到了最后；
# 再对前面 n - 1 个做同样的事……直到只剩 1 个。

main:   li    sp, 0x1000       # 试跑：make try-sort
        la    a0, array
        li    a1, 6
        jal   sort
        ebreak

sort:
        # TODO：两层循环。外层：还剩 a1 个没排好；内层：从头走到第 a1 - 2 个，比较它和它后面那个

        ret

        .data
array:  .word 5, -2, 9, 0, 5, 1

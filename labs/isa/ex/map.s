# 练习：对数组的每个元素调用一次函数
#   void map(int (*f)(int), int *v, int n)      v[i] = f(v[i])，i 从 0 到 n - 1
#   a0 = 函数 f 的地址，a1 = 数组的地址，a2 = 元素个数（可能是 0）
# 调用 f 要用 jalr（跳到寄存器里的地址，同时把返回地址存进 ra）：参数和返回值都在 a0。
# f 是别人写的，它只保证 s0 – s11 和 sp 原样不动。

main:   li    sp, 0x1000       # 试跑：make try-map
        la    a0, double
        la    a1, array
        li    a2, 4
        jal   map
        ebreak                 # 数组应当变成 2 4 6 8

double: add   a0, a0, a0
        ret

map:
        # TODO：进来先在栈上存好要用的寄存器；循环；回去之前全部还原

        ret

        .data
array:  .word 1, 2, 3, 4

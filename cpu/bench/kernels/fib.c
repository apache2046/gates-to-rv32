// 递归的斐波那契：一半以上的指令在做函数的进入和返回。返回地址栈就是为这种程序准备的。
#include "rt.h"

static int __attribute__((noinline, noclone, optimize("no-optimize-sibling-calls"))) fib(int n) {
    return n < 2 ? n : fib(n - 1) + fib(n - 2);
}

int main(void) {
    rt_start();
    const int v = fib(18);
    rt_stop();
    return v != 2584;
}

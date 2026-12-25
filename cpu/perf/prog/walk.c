// 把一张 64 × 64 的表加一遍，先按行，再按列。加法的次数一样多，慢多少？
// 每一遍的前后各读一次 mcycle 和 minstret：程序自己给自己计时。
// 编译时加上 -DHPM，再用四个性能计数器问一句“多出来的周期花在哪里”（处理器要有 rtl/hpm.sv）。
#include "rt.h"

#define N 64
static int a[N][N];

static __attribute__((noinline)) int by_row(void) {
    int s = 0;
    for (int i = 0; i < N; i++)
        for (int j = 0; j < N; j++) s += a[i][j];
    return s;
}

static __attribute__((noinline)) int by_col(void) {
    int s = 0;
    for (int j = 0; j < N; j++)
        for (int i = 0; i < N; i++) s += a[i][j];
    return s;
}

#ifdef HPM
#define select(k, event) __asm__ volatile("csrw mhpmevent" #k ", %0" :: "r"(event))
#define lost(k)          rt_csr(mhpmcounter##k)
#else
#define select(k, event) ((void)0)
#define lost(k)          0u
#endif

static int measure(const char *name, int (*f)(void)) {
    uint32_t l3 = lost(3), l4 = lost(4), l5 = lost(5), l6 = lost(6);
    const uint32_t n0 = rt_instructions(), c0 = rt_cycles();
    const int s = f();
    const uint32_t c = rt_cycles() - c0, n = rt_instructions() - n0;
    l3 = lost(3) - l3, l4 = lost(4) - l4, l5 = lost(5) - l5, l6 = lost(6) - l6;
    rt_printf("%s：%u 条指令，%u 个周期，CPI = %u.%02u\n", name, n, c, c / n, c * 100 / n % 100);
#ifdef HPM
    rt_printf("    丢掉的周期：猜错 %u，前端 %u，等数和部件 %u，存储器 %u\n", l3, l4, l5, l6);
#endif
    return s;
}

int main(void) {
    for (int i = 0; i < N; i++)
        for (int j = 0; j < N; j++) a[i][j] = i - j;
    select(3, 1);                                // 1 号事件：猜错了，正在重新取指
    select(4, 2);                                // 2 号：前端供不上指令
    select(5, 3);                                // 3 号：等操作数、等乘除、等前面的做完
    select(6, 4);                                // 4 号：等存储器
    const int x = measure("按行", by_row), y = measure("按列", by_col);
    return x != y;
}

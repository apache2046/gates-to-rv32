// 检查 rtl/hpm.sv 用的：同一段程序，程序自己用四个计数器数一遍，测试台从 perf 口数一遍，demo.py 核对。
// FIRST = 1 时数 1 – 4 号事件，FIRST = 5 时数 5 – 8 号。这一段里什么毛病都有一点：按列走、除法、猜不准的分支、写回；也有一次次命中的。
#include "rt.h"

#ifndef FIRST
#define FIRST 1
#endif
#define select(k, event) __asm__ volatile("csrw mhpmevent" #k ", %0" :: "r"(event))

static int table[64][64];
static uint32_t noise = 7;
static volatile int recent[4];

static __attribute__((noinline)) int work(void) {
    int s = 0;
    for (int j = 0; j < 24; j++)
        for (int i = 0; i < 64; i++) {
            noise = noise * 1664525u + 1013904223u;
            if (noise >> 31) s += table[i][j];
            else table[i][j] = s ^ i;
            if ((i & 15) == 0) s += (int)(noise % 1000u);
            recent[i & 3] = s;
        }
    return s;
}

int main(void) {
    select(3, FIRST);
    select(4, FIRST + 1);
    select(5, FIRST + 2);
    select(6, FIRST + 3);
    const uint32_t a = rt_csr(mhpmcounter3), b = rt_csr(mhpmcounter4), c = rt_csr(mhpmcounter5), d = rt_csr(mhpmcounter6);
    rt_start();
    const int s = work();
    rt_stop();
    const uint32_t a2 = rt_csr(mhpmcounter3), b2 = rt_csr(mhpmcounter4), c2 = rt_csr(mhpmcounter5), d2 = rt_csr(mhpmcounter6);
    rt_printf("%u %u %u %u\n", a2 - a, b2 - b, c2 - c, d2 - d);
    return s == 0;
}

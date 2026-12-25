// C 语言对 main 开始时的几条假定，一条一条地验：没有初值的变量是 0，有初值的是初值，栈够用。
// 这几条都不是处理器给的，要靠 crt0.S 和链接脚本。练习 badlink 也用这个程序检查。
#include "lib.h"

static volatile uint32_t zero[256];                     // 没有初值，在 .bss 里
static volatile uint32_t four[4] = {1, 2, 3, 4};        // 有初值，在 .data 里

__attribute__((noinline)) static uint32_t deep(uint32_t n)       // 递归，用掉一些栈
{
    volatile uint32_t local[8];
    local[n & 7] = n;
    return n ? deep(n - 1) + local[n & 7] : 0;
}

static uint32_t count_nonzero(void)
{
    uint32_t bad = 0;
    for (int i = 0; i < 256; i++)
        bad += zero[i] != 0;
    return bad;
}

int main(void)
{
    printf("bss:   %u of 256 words are not zero\n", count_nonzero());
    printf("data:  %u %u %u %u\n", four[0], four[1], four[2], four[3]);
    const uint32_t sum = deep(15);
    printf("stack: sum = %u, %u of 256 words damaged\n", sum, count_nonzero());
    return 0;
}

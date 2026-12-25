// 埃拉托色尼筛法：找出 N 以内的全部素数。一个有点分量的程序，用来比较各种跑法的速度。
#include "lib.h"

#ifndef N
#define N 3000
#endif

static uint8_t composite[N + 1];        // 没有初值的全局数组：在 .bss 段里，crt0 已经把它清零

int main(void)
{
    uint32_t count = 0, last = 0;
    for (uint32_t i = 2; i <= N; i++) {
        if (composite[i])
            continue;
        count++;
        last = i;
        for (uint32_t j = i + i; j <= N; j += i)
            composite[j] = 1;
    }
    printf("%u primes up to %u, the largest is %u\n", count, N, last);
    return 0;
}

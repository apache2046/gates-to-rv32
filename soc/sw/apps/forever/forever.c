// 永远不结束的程序：一个接一个地找质数，每找到 500 个报告一次。用来练习“不打断它，只看一眼”。
#include "lib.h"

volatile unsigned found;                // 找到了几个
unsigned latest;                        // 最近找到的那一个

int is_prime(unsigned n)
{
    for (unsigned d = 2; d * d <= n; d++)
        if (n % d == 0)
            return 0;
    return 1;
}

int main(void)
{
    for (unsigned n = 2;; n++) {
        if (!is_prime(n))
            continue;
        latest = n;
        found++;
        if (found % 500 == 0)
            printf("%u primes, the last one is %u\n", found, latest);
    }
}

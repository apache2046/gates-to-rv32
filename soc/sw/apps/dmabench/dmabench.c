// 搬一段内存：处理器自己搬，和交给 DMA，各要多少个周期。
#include "dma.h"

#define MAX 16384
static uint32_t from[MAX / 4] __attribute__((aligned(64)));
static uint32_t to[MAX / 4 + 1] __attribute__((aligned(64)));

__attribute__((noinline)) static void cpu_copy(uint32_t *d, const uint32_t *s, uint32_t bytes)
{
    for (const uint32_t *end = s + bytes / 4; s != end; )
        *d++ = *s++;
}

static void check(const uint32_t *d, uint32_t bytes, const char *who)
{
    for (uint32_t i = 0; i < bytes / 4; i++)
        if (d[i] != from[i]) {
            printf("%s: word %u is wrong\n", who, i);
            exit(1);
        }
}

static void forget(uint32_t bytes)                      // 把目的区写成别的数，免得上一次的结果蒙混过关
{
    for (uint32_t i = 0; i <= bytes / 4; i++)
        to[i] = 0xdeadbeef;
    cache_sync();
}

static uint32_t by_dma(void *d, uint32_t bytes)         // 从写第一个寄存器，到看见 DONE
{
    const uint32_t t0 = cycles();
    dma_start(d, from, bytes);
    dma_wait();
    return cycles() - t0;
}

int main(void)
{
    for (uint32_t i = 0; i < MAX / 4; i++)
        from[i] = i * 2654435761u;
    printf(" bytes      cpu      dma  dma+sync  off by one word\n");
    for (uint32_t n = 16; n <= MAX; n *= 4) {
        uint32_t t0, cpu, dma, sync, skew;

        forget(n);
        t0 = cycles();
        cpu_copy(to, from, n);
        cpu = cycles() - t0;
        check(to, n, "cpu");

        forget(n);
        dma = by_dma(to, n);
        cache_sync();                                   // 看结果之前，先把 cache 里的旧东西扔掉
        check(to, n, "dma");

        forget(n);
        cpu_copy(to, from, n);                          // 弄脏 cache，再量连同 cache_sync 一起要多久
        t0 = cycles();
        dma_copy(to, from, n);
        sync = cycles() - t0;
        check(to, n, "dma_copy");

        forget(n);
        skew = by_dma(to + 1, n);
        cache_sync();
        check(to + 1, n, "skew");
        printf("%6u  %7u  %7u   %7u  %7u\n", n, cpu, dma, sync, skew);
    }
    return 0;
}

// DMA 和 write-back 的 D-cache：各看各的内存。三种出错的样子，和一种修法。
//   make run-stale DEFS="-DFIX=0"    不管 cache，看会错成什么样
//   make run-stale DEFS="-DFIX=1"    该写回的写回，该作废的作废
#include "dma.h"

#ifndef FIX
#define FIX 1
#endif

static uint32_t a[4] __attribute__((aligned(16)));          // 正好各占一个 cache line
static uint32_t b[4] __attribute__((aligned(16)));
static uint32_t far[4096] __attribute__((aligned(16)));     // 16 KiB，是 D-cache 的 4 倍

static void set(uint32_t *p, uint32_t v)       { for (int i = 0; i < 4; i++) p[i] = v; }
static uint32_t walk(void)                                  // 把别的内存读一遍，cache 里原来的行全被挤出去
{
    uint32_t sum = 0;
    for (uint32_t i = 0; i < 4096; i += 4)
        sum += ((volatile uint32_t *)far)[i];
    return sum;
}
static void copy(uint32_t *to, const uint32_t *from)
{
    if (FIX)
        cache_sync();               // 源写回内存；目的那一行作废，脏的也不留
    dma_start(to, from, 16);
    dma_wait();
}
static int show(const char *what, uint32_t got, uint32_t want)
{
    printf("%s: %u, should be %u%s\n", what, got, want, got == want ? "" : "   <-- wrong");
    return got != want;
}

int main(void)
{
    int bad = 0;

    // ① 处理器刚写的，DMA 看不见
    set(a, 1), cache_sync();                                // 内存里是 1
    set(a, 2);                                              // 新的值停在 D-cache 里
    copy(b, a);
    walk();                                                 // 保证下面读 b 是从内存里读
    bad += show("the DMA reads what the CPU just wrote", b[0], 2);

    // ② DMA 写的，处理器看不见
    set(a, 3), set(b, 0), cache_sync();
    (void)((volatile uint32_t *)b)[0];                      // b 进了 cache
    copy(b, a);
    bad += show("the CPU reads what the DMA just wrote", ((volatile uint32_t *)b)[0], 3);

    // ③ DMA 写过的，过一会儿又变回去了
    set(a, 4), cache_sync();
    set(b, 0);                                              // 脏的一行，还没有写回
    copy(b, a);
    walk();                                                 // 它这时才被挤出去，盖在 DMA 写的上面
    bad += show("the same buffer, a little later", ((volatile uint32_t *)b)[0], 4);

    printf(bad ? "%d of 3 went wrong\n" : "all correct\n", bad);
    return bad ? 1 : 0;
}

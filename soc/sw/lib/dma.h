// dma.h —— DMA：替处理器搬内存。硬件要带 HAS_DMA=1
#pragma once
#include "lib.h"

#define DMA_SRC     REG32(DMA_BASE + 0x00)   // 读写 | 从哪里搬，4 的倍数；FILL = 1 时是要填的那个字
#define DMA_DST     REG32(DMA_BASE + 0x04)   // 读写 | 搬到哪里，4 的倍数
#define DMA_LEN     REG32(DMA_BASE + 0x08)   // 读写 | 第 27 – 0 位：多少个字节，4 的倍数；第 31 位 FILL：不读，反复写 SRC
#define DMA_NEXT    REG32(DMA_BASE + 0x0c)   // 读写 | 下一个描述符的地址，16 的倍数；0 = 没有了
#define DMA_CTRL    REG32(DMA_BASE + 0x10)   // 读写 | 第 0 位 GO：写 1 开始；第 1 位 IE：全部做完就中断
#define DMA_STATUS  REG32(DMA_BASE + 0x14)   // 写 1 清零 | 第 0 位 BUSY（只读），第 1 位 DONE，第 2 位 ERR
#define DMA_FILL    0x80000000u
#define DMA_BUSY    1u
#define DMA_DONE    2u
#define DMA_ERR     4u

// 描述符：放在内存里的四个字，次序和前四个寄存器一样
typedef struct {
    uint32_t src, dst, len, next;
} __attribute__((aligned(16))) dma_desc_t;

// 把 D-cache 里改过的行写回内存，然后全部作废；I-cache 也作废。
// core_sys 没有只管一行的 cache 指令，fence.i 是唯一的办法。让 DMA 读之前、以及用 DMA 写过的内存之前，都要做
static inline void cache_sync(void)
{
#ifdef __riscv_zifencei
    __asm__ volatile("fence.i" : : : "memory");
#endif
}

void dma_start(void *to, const void *from, uint32_t bytes);     // 开始搬，马上返回。不管 cache
void dma_fill(void *to, uint32_t word, uint32_t bytes);         // 开始填，马上返回。不管 cache
void dma_chain(const dma_desc_t *first);                        // 开始做一串描述符，马上返回。不管 cache
int  dma_wait(void);                                            // 等到做完；0 = 正常，−1 = 出错
int  dma_copy(void *to, const void *from, uint32_t bytes);      // 搬完才返回，前后都照顾好 cache

// DMA 的驱动。
#include "dma.h"

static void go(uint32_t src, uint32_t dst, uint32_t len, uint32_t next)
{
    DMA_SRC = src;
    DMA_DST = dst;
    DMA_LEN = len;
    DMA_NEXT = next;
    DMA_CTRL = (DMA_CTRL & 2) | 1;              // IE 保持原样
}

void dma_start(void *to, const void *from, uint32_t bytes)
{
    go((uint32_t)from, (uint32_t)to, bytes, 0);
}

void dma_fill(void *to, uint32_t word, uint32_t bytes)
{
    go(word, (uint32_t)to, bytes | DMA_FILL, 0);
}

void dma_chain(const dma_desc_t *first)
{
    go(0, 0, 0, (uint32_t)first);               // 自己这一段是空的，直接去取第一个描述符
}

int dma_wait(void)
{
    while (DMA_STATUS & DMA_BUSY) { }
    const uint32_t s = DMA_STATUS;
    DMA_STATUS = DMA_DONE | DMA_ERR;
    return s & DMA_ERR ? -1 : 0;
}

int dma_copy(void *to, const void *from, uint32_t bytes)
{
    cache_sync();                               // 源：改过的写回去。目的：旧的扔掉，免得日后被换出来，盖住 DMA 写的
    dma_start(to, from, bytes);
    return dma_wait();
}

// 参考答案：用 DMA 把一张小图贴到画面上。
#include "blit.h"

void blit(frame_t f, int x, int y, const uint8_t *image, int w, int h)
{
    static dma_desc_t row[HEIGHT];
    for (int i = 0; i < h; i++) {
        row[i].src  = (uint32_t)&image[i * w];
        row[i].dst  = (uint32_t)&f[y + i][x];
        row[i].len  = (uint32_t)w;
        row[i].next = i + 1 < h ? (uint32_t)&row[i + 1] : 0;
    }
    cache_sync();           // 小图、描述符写回内存；画面的旧内容作废
    dma_chain(row);
    dma_wait();
}

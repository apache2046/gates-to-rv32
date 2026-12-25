// 练习：用 DMA 把一张小图贴到画面上。
#include "blit.h"

// 把 w × h 的小图 image 贴到画面 f 的 (x, y)。x 和 w 都是 4 的倍数，整张图都在画面里面。
// 图在画面里不是连着的：每一行贴完，要跳到下一行的开头。所以一行一个描述符，串成一串，DMA 只启动一次。
// 返回的时候要已经贴完，而且处理器接着去读画面，看到的是新的。
void blit(frame_t f, int x, int y, const uint8_t *image, int w, int h)
{
    static dma_desc_t row[HEIGHT];
    (void)f, (void)x, (void)y, (void)image, (void)w, (void)h, (void)row;        // 在这里写
}

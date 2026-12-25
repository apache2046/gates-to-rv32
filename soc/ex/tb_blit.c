// 练习 blit 的测试程序：同一张小图，处理器贴一遍，DMA 贴一遍，整幅画面逐个像素比较，再比一比时间。
#include "blit.h"

static frame_t good FRAME_BUFFER, mine FRAME_BUFFER;
static uint8_t image[80 * 120] __attribute__((aligned(64)));

static void by_cpu(frame_t f, int x, int y, const uint8_t *from, int w, int h)
{
    for (int r = 0; r < h; r++)
        for (int c = 0; c < w; c += 4)
            *(uint32_t *)&f[y + r][x + c] = *(const uint32_t *)&from[r * w + c];
}

static int same(void)
{
    const volatile uint32_t *a = (const volatile uint32_t *)good, *b = (const volatile uint32_t *)mine;
    for (int i = 0; i < WIDTH * HEIGHT / 4; i++)
        if (a[i] != b[i]) {
            printf("wrong at x = %d, y = %d: %08x, should be %08x\n", i % 80 * 4, i / 80, b[i], a[i]);
            return 0;
        }
    return 1;
}

int main(void)
{
    static const struct { short x, y, w, h; } where[] = {{64, 40, 80, 120}, {0, 0, 16, 16}, {276, 200, 44, 40}, {100, 239, 80, 1}, {4, 7, 4, 100}};
    uint32_t cpu = 0, dma = 0;

    for (int i = 0; i < WIDTH * HEIGHT / 4; i++)
        ((uint32_t *)good)[i] = ((uint32_t *)mine)[i] = (uint32_t)i * 2654435761u;
    for (unsigned k = 0; k < sizeof where / sizeof where[0]; k++) {
        for (int i = 0; i < where[k].w * where[k].h; i++)       // 每次换一张新的图，刚写完，还在 cache 里
            image[i] = (uint8_t)(i * 7 + (int)k * 50 + (i >> 8));
        uint32_t t = cycles();
        by_cpu(good, where[k].x, where[k].y, image, where[k].w, where[k].h);
        if (k == 0) cpu = cycles() - t;
        t = cycles();
        blit(mine, where[k].x, where[k].y, image, where[k].w, where[k].h);
        const uint32_t busy = DMA_STATUS & DMA_BUSY;
        if (k == 0) dma = cycles() - t;
        if (busy) {
            printf("picture %u: blit returned, but the DMA is still copying\n", k + 1);
            return 1;
        }
        if (!same()) {
            printf("picture %u is wrong\n", k + 1);
            return 1;
        }
    }
    printf("all %u pictures are right\n", (unsigned)(sizeof where / sizeof where[0]));
    if (dma * 2 > cpu) {                                        // 每行启动一次 DMA，或者处理器自己搬，到不了这么快
        printf("too slow: CPU %u cycles, yours %u\n", cpu, dma);
        return 1;
    }
    printf("more than twice as fast as the CPU\n");
    return 0;
}

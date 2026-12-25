// 一张测试图：彩条、灰阶、最细的线、四条边和几行字。哪里错了，一眼就看得出来。
#include "gfx.h"

static frame_t frame FRAME_BUFFER;

int main(void)
{
    static const uint32_t bars[8] = {0xffffff, 0xffff00, 0x00ffff, 0x00ff00, 0xff00ff, 0xff0000, 0x0000ff, 0x202020};
    for (int i = 0; i < 8; i++)
        VIDEO_PALETTE(i) = bars[i];                             // 0 – 7：八种颜色
    for (int i = 0; i < 64; i++)
        VIDEO_PALETTE(64 + i) = (uint32_t)(i * 4) * 0x010101;   // 64 – 127：从黑到白

    gfx_rect(frame, 0, 0, WIDTH, HEIGHT, 7);
    for (int i = 0; i < 8; i++)
        gfx_rect(frame, 40 * i, 0, 40, 120, (uint8_t)i);        // 八条，每条 40 个像素宽
    for (int i = 0; i < 64; i++)
        gfx_rect(frame, 5 * i, 120, 5, 24, (uint8_t)(64 + i));  // 64 级灰
    for (int x = 0; x < 64; x++)
        for (int y = 0; y < 32; y++)
            frame[160 + y][16 + x] = (x ^ y) & 1 ? 0 : 64;      // 一个像素一换：列要是错开一个，马上看得出来
    gfx_text(frame, 96, 160, "RV32 SOC", 1, 3);
    gfx_text(frame, 96, 188, "320 X 240, 256 COLORS", 0, 1);
    gfx_rect(frame, 0, 0, WIDTH, 1, 5);                         // 四条边，每条一个像素
    gfx_rect(frame, 0, HEIGHT - 1, WIDTH, 1, 5);
    gfx_rect(frame, 0, 0, 1, HEIGHT, 3);
    gfx_rect(frame, WIDTH - 1, 0, 1, HEIGHT, 3);
    video_flush();

    const uint32_t t0 = cycles();
    video_start(frame);
    video_wait();
    video_wait();
    printf("two frames shown after %u cycles\n", cycles() - t0);
    return 0;
}

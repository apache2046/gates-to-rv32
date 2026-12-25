// Mandelbrot 集合：每个像素反复算 z = z² + c，数它几步之后跑出半径 2 的圆。没有浮点单元，用定点数：低 12 位是小数。
#include "gfx.h"

static frame_t frame FRAME_BUFFER;
#define STEPS 48

static uint8_t escape_time(int32_t cr, int32_t ci)
{
    int32_t zr = 0, zi = 0;
    for (int n = 0; n < STEPS; n++) {
        const int32_t a = zr * zr >> 12, b = zi * zi >> 12;     // 两个 4.12 的数相乘是 8.24，右移 12 位回到 .12
        if (a + b > 4 << 12)
            return (uint8_t)(n + 1);
        zi = (zr * zi >> 11) + ci;                              // 2 × zr × zi：少移一位就是乘 2
        zr = a - b + cr;
    }
    return 0;                                                   // 一直没有跑出去：算在集合里，画成黑的
}

int main(void)
{
    for (uint32_t i = 1; i <= STEPS; i++)                       // 由深蓝走到橙，再走到白
        VIDEO_PALETTE(i) = i < 16 ? i * 0x00080f + 0x000010 : i < 32 ? 0x0080ff + (i - 16) * 0x0f0000 - (i - 16) * 0x0f : 0xf0800f + (i - 32) * 0x000007 * 0x101;
    VIDEO_PALETTE(0) = 0;
    const uint32_t t0 = cycles();
    for (int y = 0; y < HEIGHT; y++)
        for (int x = 0; x < WIDTH; x++)
            frame[y][x] = escape_time((x - 220) * 40, (y - 120) * 40);
    printf("76800 pixels in %u cycles, %u per pixel\n", cycles() - t0, (cycles() - t0) / 76800);
    video_flush();
    video_start(frame);
    video_wait();
    video_wait();
    return 0;
}

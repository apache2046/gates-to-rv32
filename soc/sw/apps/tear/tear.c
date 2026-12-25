// 一根竖条从左往右走，每帧走 24 个像素。每帧先“算”一会儿，等画的时候，显示控制器已经扫到画面中间了。
//   make run-tear DEFS=-DBUFFERS=1 BUFFERS=1    直接画在正在显示的画面上
//   make run-tear DEFS=-DBUFFERS=2 BUFFERS=2    画在另一块上，画完了再请显示控制器换过去
#include "gfx.h"

#ifndef BUFFERS
#define BUFFERS 2
#endif
static frame_t frame[2] FRAME_BUFFER;

static void draw(frame_t f, int x)
{
    gfx_rect(f, 0, 0, WIDTH, HEIGHT, 0);                // 先擦掉，再画竖条
    gfx_rect(f, x, 0, 32, HEIGHT, 1);
    video_flush();
}

int main(void)
{
    VIDEO_PALETTE(0) = 0x102030;
    VIDEO_PALETTE(1) = 0xffd040;
    draw(frame[0], 0);
    video_start(frame[0]);
    int back = BUFFERS - 1;                             // 画在哪一块上：1 是没有在显示的那一块
    for (int x = 24; x < 240; x += 24) {
        video_wait();                       // 新的一帧；换下来的那一块可以动了
        delay(300000);                      // 假装在算下一步
        const uint32_t t0 = cycles();
        draw(frame[back], x);
        if (x == 24)
            printf("drawing takes %u cycles\n", cycles() - t0);
        if (BUFFERS == 2) {
            video_show(frame[back]);        // 只是登记，下一次垂直消隐才换
            back ^= 1;
        }
    }
    video_wait();
    video_wait();
    return 0;
}

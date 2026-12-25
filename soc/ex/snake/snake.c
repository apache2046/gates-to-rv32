// 贪吃蛇。规格见 snake.h 和网页上的需求表。这个空壳只会显示一块背景色，其余都归你。
// 文件可以随便加：ex/snake/ 里的 .c 都会编译进来。
#include "gfx.h"
#include "serial.h"
#include "snake.h"

static frame_t frame[2] FRAME_BUFFER;

int main(void)
{
    for (int i = 0; i <= C_TEXT; i++)
        VIDEO_PALETTE(i) = COLORS[i];
    gfx_rect(frame[0], 0, 0, WIDTH, HEIGHT, C_BACK);
    video_flush();
    video_start(frame[0]);
    for (;;) {
        GPIO_OUT = 0;                   // 从这里开始是闲着
        video_wait();
        GPIO_OUT = 1;                   // 从这里开始是在干活，验收程序数这根引脚是 1 的时间
    }
}

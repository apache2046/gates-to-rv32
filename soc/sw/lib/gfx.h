// gfx.h —— 往画面里画东西：方块和字。画面就是一个 240 行 320 列的字节数组
#pragma once
#include "video.h"

void gfx_rect(frame_t f, int x, int y, int w, int h, uint8_t color);             // 超出屏幕的部分不画
int  gfx_text(frame_t f, int x, int y, const char *s, uint8_t color, int scale); // 返回写完之后的 x；每个字占 6 × scale 宽、7 × scale 高
void gfx_number(char *to, uint32_t v, int digits);                               // 把 v 写成固定几位的十进制字符串，前面补 0

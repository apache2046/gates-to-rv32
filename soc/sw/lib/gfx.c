// 软件画图。像素先写进 D-cache，画完了要 video_flush()，显示控制器才读得到。
#include "gfx.h"
#include "font.h"

void gfx_rect(frame_t f, int x, int y, int w, int h, uint8_t color)
{
    if (x < 0) w += x, x = 0;
    if (y < 0) h += y, y = 0;
    if (x + w > WIDTH)  w = WIDTH - x;
    if (y + h > HEIGHT) h = HEIGHT - y;
    const uint32_t four = color * 0x01010101u;
    for (; h > 0; h--, y++) {
        uint8_t *p = &f[y][x], *const end = p + w;
        while (p < end && (uint32_t)p % 4)              // 两头零碎的一个一个写，中间一次写四个
            *p++ = color;
        for (; p + 4 <= end; p += 4)
            *(uint32_t *)p = four;
        while (p < end)
            *p++ = color;
    }
}

int gfx_text(frame_t f, int x, int y, const char *s, uint8_t color, int scale)
{
    for (; *s; s++, x += 6 * scale)
        for (unsigned g = 0; g < sizeof FONT / sizeof FONT[0]; g++)
            if (FONT[g].c == *s)
                for (int r = 0; r < 7; r++)
                    for (int c = 0; c < 5; c++)
                        if (FONT[g].row[r] >> (4 - c) & 1)
                            gfx_rect(f, x + c * scale, y + r * scale, scale, scale, color);
    return x;
}

void gfx_number(char *to, uint32_t v, int digits)
{
    to[digits] = 0;
    while (digits--) {
        to[digits] = (char)('0' + v % 10);
        v /= 10;
    }
}

// 十六种颜色和全部的字。屏幕分两半画：上面走串口，用转义序列；下面直接写字符内存。两种办法画出来的应该一样。
#include "g1.h"

static const char HEX[] = "0123456789abcdef";

int main(void)
{
    screen_reset();

    // ── 上半：转义序列。每一行一种字色，每一段一种底色（底色的“加亮”要用 100 – 107）──
    uart_puts("   16 x 16 colours, drawn with escape sequences through the serial line\n\n     ");
    for (int b = 0; b < 16; b++)
        printf(" %c  ", HEX[b]);
    uart_putc('\n');
    for (int f = 0; f < 8; f++) {
        printf("  %x  ", f + 8);
        for (int b = 0; b < 16; b++)
            printf("\033[%d;%dm %x%x ", 90 + f, b < 8 ? 40 + b : 92 + b, b, f + 8);
        uart_puts("\033[0m\n");
    }

    // ── 下半：直接写。左边是另外 8 种字色，右边是全部 128 个字 ──
    put_text(12, 3, 0x07, "written straight into the text memory:");
    for (int f = 0; f < 8; f++) {
        put_cell(13 + f, 2, 0x07, (uint8_t)HEX[f]);
        for (int b = 0; b < 16; b++) {
            put_cell(13 + f, 5 + 2 * b, COLOR(b, f), (uint8_t)HEX[b]);
            put_cell(13 + f, 6 + 2 * b, COLOR(b, f), (uint8_t)HEX[f]);
        }
    }
    for (int c = 0; c < 128; c++)
        put_cell(13 + (c >> 4), 44 + ((c & 15) << 1), 0x0f, (uint8_t)c);

    uart_puts("\033[24;4HPress a key.");
    int k = -1;
    for (int i = 0; k < 0; i++) {                       // 等的时候让灯换颜色
        GPIO_OUT = (uint32_t)i & 7;
        for (int n = 0; n < 25 && k < 0; n++) {
            wait_ms(10);
            k = GPIO_IN & 31 ? 0 : key();
        }
    }
    GPIO_OUT = 0;
    uart_puts("\033c");
    FINISHER = 0x7777;                                  // 回到启动 ROM，也就回到监控程序
    for (;;) { }
}

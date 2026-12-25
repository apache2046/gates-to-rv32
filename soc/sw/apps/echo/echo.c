// 从键盘读一行，大写了还给你；敲 bye 结束。
//   make run-echo KEYS=      键盘就是串口
//   make run-echo            照剧本 keys.txt 来，没有人也能检查
#include <string.h>
#include "lib.h"

int main(void)
{
    char line[64];
    uart_init(0);                       // 打开接收 FIFO：打印的时候来的字节，先在那里排队
    for (;;) {
        unsigned n = 0;
        uart_puts("> ");
        for (;;) {
            char c = uart_getc();
            if (c == '\r' || c == '\n')
                break;
            uart_putc(c);               // 终端不会自己显示按下的键，要程序送回去
            if (n < sizeof line - 1)
                line[n++] = c;
        }
        line[n] = 0;
        uart_putc('\n');
        if (strcmp(line, "bye") == 0)
            return 0;
        for (unsigned i = 0; i < n; i++)
            uart_putc(line[i] >= 'a' && line[i] <= 'z' ? (char)(line[i] - 32) : line[i]);
        uart_putc('\n');
    }
}

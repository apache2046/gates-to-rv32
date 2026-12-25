// 有人在打字，程序却在忙别的：每一轮先算一大段，算完才有空看一眼键盘。三种收法，看各丢多少字。
//   make run-typing DEFS="-DMODE=0"     轮询，关掉 FIFO：只有一个字节的位置
//   make run-typing DEFS="-DMODE=1"     轮询，打开 16 个字节的 FIFO
//   make run-typing DEFS="-DMODE=2"     中断 + 环形缓冲
#include "serial.h"

#ifndef MODE
#define MODE 2
#endif

static volatile uint32_t sink;

static void work(void)                          // 一轮正事，大约四千个周期
{
    uint32_t x = 1;
    for (int i = 0; i < 1000; i++)
        x = x * 1103515245u + 12345u;
    sink = x;
}

int main(void)
{
    static char text[256];
    uint32_t n = 0, idle = 0;

    const uint32_t t0 = cycles();
    work();
    const uint32_t round = cycles() - t0;

#if MODE == 2
    serial_init(0, 3);
    irq_on();
    serial_puts("ready\n");
#else
    uart_init(0);
    if (MODE == 0)
        UART_FCR = 0;                           // FIFO 关掉，回到 16450 的样子
    uart_puts("ready\n");
#endif

    while (idle < 4) {                          // 连着四轮没有新的字，就当作打完了
        work();
        const uint32_t before = n;
#if MODE == 2
        for (int c; (c = serial_read()) >= 0; )
#else
        for (int c; (c = uart_poll()) >= 0; )
#endif
            text[n++ & 255] = c == '\n' ? '.' : (char)c;
        idle = n == before ? idle + 1 : 0;
    }
#if MODE == 2
    UART_IER = 0;                               // 下面改用 printf，不能再让中断来抢
#endif
    text[n & 255] = 0;
    printf("each round takes %u cycles, got %u characters: %s\n", round, n, text);
    return 0;
}

// 发 240 个字节：处理器自己守着串口，还是交给中断。发的同时，主程序能干多少别的事？
#include "serial.h"

#define N 240
static char text[N + 1];
static uint32_t x = 1;

static int sent(void)                           // 主程序每干一步正事，顺便看一眼发完没有
{
    x = x * 1103515245u + 12345u;
    return UART_LSR & LSR_TEMT;
}

int main(void)
{
    uint32_t t0, steps;

    for (int i = 0; i < N; i++)
        text[i] = i % 60 == 59 ? '\n' : (char)('0' + i / 60);
    uart_init(0);

    // 基准：没有东西在发，1000 步正事要多久
    t0 = cycles();
    for (int i = 0; i < 1000; i++)
        sent();
    const uint32_t per1000 = cycles() - t0;

    // 轮询：发送 FIFO 有 16 个位置，塞满以后就原地等
    t0 = cycles();
    uart_puts(text);
    for (steps = 0; !sent(); steps++) { }
    const uint32_t polled = cycles() - t0, polled_steps = steps;

    // 中断：放进环形缓冲就回来干活
    serial_init(0, 3);
    irq_on();
    serial_irqs = 0;
    t0 = cycles();
    uint32_t done = 0;
    for (steps = 0; done < N || !sent(); steps++)
        if (done < N && serial_room() >= 60) {  // 一行一行地交，放得下才交
            serial_write(text + done, 60);
            done += 60;
        }
    const uint32_t by_irq = cycles() - t0;
    UART_IER = 0;

    printf("polling:    %u cycles, main program worked %u%% of the time\n", polled, polled_steps * per1000 / 10 / polled);
    printf("interrupts: %u cycles, main program worked %u%% of the time, %u handler calls\n",
           by_irq, steps * per1000 / 10 / by_irq, serial_irqs);
    return 0;
}

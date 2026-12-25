// 一件急事，一件慢事。急的：PWM 每 2000 个周期来一次，要尽快处理。慢的：串口发完一批，处理函数要算 1200 个周期。
// PWM 的计数器走完一圈就从 0 重新数，所以处理函数一进来读到的 COUNT，正好是“这次中断等了多久”。
//   make run-prio DEFS="-DNEST=0"     两个优先级不同，但是慢的处理函数一路关着中断
//   make run-prio DEFS="-DNEST=1"     慢的处理函数让更急的插进来
#include "plic.h"
#include "pwm.h"

#ifndef NEST
#define NEST 1
#endif
#define PERIOD 2000
#define ROUNDS 200

static volatile uint32_t n_fast, n_slow, worst, total, hist[8], sink;

static void on_pwm(void)                                // 急事
{
    const uint32_t late = PWM_COUNT;
    PWM_IP = 1;
    n_fast++;
    total += late;
    if (late > worst)
        worst = late;
    hist[late / 200 < 7 ? late / 200 : 7]++;
}

static void crunch(void)
{
    uint32_t x = 1;
    for (int i = 0; i < 300; i++)
        x = x * 1103515245u + 12345u;
    sink = x;
}

static void on_uart(void)                               // 慢事
{
    (void)UART_IIR;                                     // 读它，这次请求就撤掉了
    if (NEST)
        irq_let_in(2, crunch);                          // 比 2 更急的可以插进来
    else
        crunch();
    n_slow++;
    for (int i = 0; i < 16; i++)
        UART_THR = '\r';                                // 再发一批（屏幕上看不见）：2560 个周期之后又会来
}

int main(void)
{
    uart_init(0);
    irq_handler(IRQ_UART, 2, on_uart);
    irq_handler(IRQ_PWM, 5, on_pwm);
    UART_IER = 2;
    pwm_start(0, PERIOD - 1, 1);
    irq_on();
    while (n_fast < ROUNDS) { }
    irq_off();
    PWM_CTRL = 0;
    UART_IER = 0;
    while (!(UART_LSR & LSR_TEMT)) { }

    printf("urgent interrupts: %u, slow ones: %u\n", n_fast, n_slow);
    printf("waited %u cycles on average, %u at worst\n", total / n_fast, worst);
    for (int i = 0; i < 7; i++)
        printf("%4d - %4d: %u\n", i * 200, i * 200 + 199, hist[i]);
    printf("1400 or more: %u\n", hist[7]);
    return 0;
}

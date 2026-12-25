// 和 blink 做同样的事，但是不用库里的入口：处理函数直接放进 mtvec，保存寄存器和 mret 都交给编译器。
#include "lib.h"

#define PERIOD 3000

static volatile uint32_t ticks;

__attribute__((interrupt("machine"))) static void on_trap(void)
{
    MTIMECMP_LO += PERIOD;              // 三句话和 blink.c 里的一样
    ticks++;
    GPIO_OUT = ticks;
}

int main(void)
{
    csr_write(mtvec, on_trap);
    timer_at(time_now() + PERIOD);
    csr_set(mie, 1 << 7);               // 允许定时器中断
    irq_on();                           // 总开关

    uint32_t shown = 0;
    while (shown < 5) {
        if (ticks != shown) {
            shown = ticks;
            printf("tick %u\n", shown);
        }
    }
    return 0;
}

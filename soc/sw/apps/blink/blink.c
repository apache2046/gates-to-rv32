// 定时器中断：每隔 PERIOD 个节拍进一次处理函数，把计数显示在 GPIO 的灯上；主程序负责打印。
#include "lib.h"

#define PERIOD 3000
#ifndef SHARED
#define SHARED volatile                 // 处理函数写、主程序读：告诉编译器它随时会变，每次都要真的去读
#endif

static SHARED uint32_t ticks;

static void on_tick(void)
{
    MTIMECMP_LO += PERIOD;              // 约下一次；这一写也撤掉了本次的请求
    ticks++;
    GPIO_OUT = ticks;
}

int main(void)
{
    timer_handler(on_tick);             // 登记处理函数，打开 mie 里定时器那一位
    timer_at(time_now() + PERIOD);
    irq_on();                           // 总开关

    uint32_t shown = 0;
    while (shown < 5) {
        if (ticks != shown) {           // 处理函数把 ticks 加了 1
            shown = ticks;
            printf("tick %u\n", shown);
        }
    }
    return 0;
}

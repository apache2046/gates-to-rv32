// 用片上逻辑分析仪看一次定时器中断：什么时候来的，处理器过了几个周期才走进处理函数。
// 触发条件是“刚刚进了 trap”。触发之前的几百个周期也在里面，看得见中断线是什么时候举起来的
#include "la.h"

static volatile uint32_t ticks;
static void on_timer(void)
{
    ticks++;
    timer_at(~0ull);
}

int main(void)
{
    timer_handler(on_timer);
    irq_on();
    la_arm(LA_TRAP, LA_TRAP, LA_TRAP, 600);
    timer_at(time_now() + 1500);
    uint32_t work = 1;
    while (!la_done())
        work = work * 3 + 1;                    // 有活在干，中断来得不是时候
    printf("ticks = %u, work is %s\n", ticks, work & 1 ? "odd" : "even");
    la_dump();
    return 0;
}

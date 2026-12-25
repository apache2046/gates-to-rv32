// 三个任务，两种优先级。急的那个大部分时间在睡觉，醒来就先运行它；另外两个一样急，每个节拍轮换一次。
#include "kernel.h"

STACK(stack_a, 256);
STACK(stack_b, 256);
STACK(stack_h, 256);
static task_t a, b, high;

static void work(uint32_t n)                    // 干 n 轮活
{
    for (volatile uint32_t i = 0; i < n; i++) { }
}

static void low_task(void *arg)
{
    (void)arg;
    work(12000);
}

static void high_task(void *arg)
{
    (void)arg;
    for (int i = 0; i < 6; i++) {
        work(500);
        task_sleep(3);
    }
}

int main(void)
{
    task_create(&a, "A", 1, low_task, 0, stack_a, 256);
    task_create(&b, "B", 1, low_task, 0, stack_b, 256);
    task_create(&high, "H", 2, high_task, 0, stack_h, 256);
    kernel_run();
    printf("%u ticks; A ran %u cycles, B %u, H %u\n", ticks, a.run, b.run, high.run);
    return 0;
}

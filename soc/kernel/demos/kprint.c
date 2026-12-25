// 两个任务都往串口打印。串口只有一个，谁也不管谁的时候，两行字就搅在了一起。LOCK=1 时先拿锁再打印。
#include "kernel.h"

#ifndef LOCK
#define LOCK 0
#endif

STACK(stack_a, 256);
STACK(stack_b, 256);
static task_t a, b;
static mutex_t uart;

static void speaker(void *arg)
{
    for (int i = 1; i <= 3; i++) {
        if (LOCK)
            mutex_lock(&uart);
        printf("this is line %d of task %s\n", i, (const char *)arg);
        if (LOCK)
            mutex_unlock(&uart);
    }
}

int main(void)
{
    tick_cycles = 2000;                         // 发一个字符 160 个周期，一个节拍发不完一行
    task_create(&a, "A", 1, speaker, "A", stack_a, 256);
    task_create(&b, "B", 1, speaker, "B", stack_b, 256);
    kernel_run();
    return 0;
}

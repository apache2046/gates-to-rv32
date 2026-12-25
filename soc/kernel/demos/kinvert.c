// 优先级反转。L 最不急，它先拿到了锁；H 最急，它也要这把锁；M 不用锁，只是占着处理器干活。
//   make line-kinvert                       有优先级继承
//   make line-kinvert DEFS=-DNO_INHERIT     没有
#include "kernel.h"

STACK(stack_l, 256);
STACK(stack_m, 256);
STACK(stack_h, 256);
static task_t low, mid, high;
static mutex_t lock;
static uint32_t waited;
volatile uint32_t mark;                         // 从外面看得见的记号（ktool.py）：1 L 拿到锁  2 L 放锁  3 H 要锁  4 H 拿到锁  5 H 放锁

static void work(uint32_t n)
{
    for (volatile uint32_t i = 0; i < n; i++) { }
}

static void low_task(void *arg)
{
    (void)arg;
    mutex_lock(&lock);
    mark = 1;
    work(3000);
    mark = 2;
    mutex_unlock(&lock);
    work(1000);
}

static void mid_task(void *arg)
{
    (void)arg;
    task_sleep(2);
    work(9000);
}

static void high_task(void *arg)
{
    (void)arg;
    task_sleep(1);
    const uint32_t t0 = cycles();
    mark = 3;
    mutex_lock(&lock);
    waited = cycles() - t0;
    mark = 4;
    work(500);
    mark = 5;
    mutex_unlock(&lock);
}

int main(void)
{
    task_create(&low, "L", 1, low_task, 0, stack_l, 256);
    task_create(&mid, "M", 2, mid_task, 0, stack_m, 256);
    task_create(&high, "H", 3, high_task, 0, stack_h, 256);
    kernel_run();
    printf("H waited %u cycles for the lock\n", waited);
    return 0;
}

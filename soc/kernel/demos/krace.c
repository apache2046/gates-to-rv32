// 两个任务各给同一个数加 N 次 1，结果应当是 2N。四种写法各来一遍：看结果对不对，再看每加一次花多少个周期。
#include "kernel.h"

#define N 20000

STACK(stack_a, 256);
STACK(stack_b, 256);
static task_t a, b;
static volatile uint32_t count;
static mutex_t lock;

static void plain(void *arg)                    // 不保护
{
    (void)arg;
    for (int i = 0; i < N; i++)
        count++;
}

static void irqs_off(void *arg)                 // 关中断
{
    (void)arg;
    for (int i = 0; i < N; i++) {
        const uint32_t s = irq_off();
        count++;
        irq_restore(s);
    }
}

static void atomic(void *arg)                   // 一条 amoadd 指令：读、加、写不可分割
{
    (void)arg;
    for (int i = 0; i < N; i++)
        __atomic_fetch_add(&count, 1, __ATOMIC_RELAXED);
}

static void locked(void *arg)                   // 互斥锁
{
    (void)arg;
    for (int i = 0; i < N; i++) {
        mutex_lock(&lock);
        count++;
        mutex_unlock(&lock);
    }
}

static void try(const char *name, void (*fn)(void *))
{
    count = 0;
    task_create(&a, "A", 1, fn, 0, stack_a, 256);
    task_create(&b, "B", 1, fn, 0, stack_b, 256);
    const uint32_t t0 = cycles();
    kernel_run();
    const uint32_t each = (cycles() - t0) / (2 * N);
    printf("%s got %5u, lost %5u, %3u cycles each\n", name, count, 2 * N - count, each);
}

int main(void)
{
    printf("want %u\n", 2 * N);
    try("nothing ", plain);
    try("irq off ", irqs_off);
    try("amoadd  ", atomic);
    try("mutex   ", locked);
    return 0;
}

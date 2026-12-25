// 第二步：抢占。两个任务只顾数数，从来不让；定时器每隔 PERIOD 个周期来一次中断，在处理函数里替它们换人。
#include "lib.h"

#ifndef PERIOD
#define PERIOD 2000
#endif

void switch_to(uint32_t **save, uint32_t *load);                // switch.S，和第一步的一样

static uint32_t stack_a[256] __attribute__((aligned(16)));      // main 用 crt0 给的栈，A 和 B 各要一个
static uint32_t stack_b[256] __attribute__((aligned(16)));
static uint32_t *sp[3];                                         // 三个任务的编号：0 是 main，1 是 A，2 是 B
static int current;                                             // 谁在运行
static volatile uint32_t count_a, count_b, ticks;

static void task_a(void)
{
    irq_on();                                                   // 第一次运行不是从中断返回的，没有 mret 替它开中断
    for (;;)
        count_a++;
}

static void task_b(void)
{
    irq_on();
    for (;;)
        count_b++;
}

void trap_handler(void)                         // preempt_entry.S 调用它，中断是关着的
{
    timer_at(time_now() + PERIOD);              // 约下一次，同时撤掉这一次的请求
    ticks++;
    const int old = current;
    current = (current + 1) % 3;
    switch_to(&sp[old], sp[current]);           // 停在这里；再轮到自己的时候，从这里往下走
}

static uint32_t *new_stack(uint32_t *stack, void (*entry)(void))
{
    uint32_t *top = stack + 256 - 16;                           // 伪造一份 switch_to 的现场，和第一步一样
    top[0] = (uint32_t)entry;
    return top;
}

int main(void)
{
    sp[1] = new_stack(stack_a, task_a);
    sp[2] = new_stack(stack_b, task_b);
    timer_at(time_now() + PERIOD);
    csr_set(mie, 1 << 7);
    irq_on();
    while (ticks < 9) { }                                       // main 也是一个任务，也会被换走
    irq_off();
    printf("A counted %u, B counted %u\n", count_a, count_b);
    return 0;
}

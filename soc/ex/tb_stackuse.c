// 检查练习 stackuse：先用手工涂好的栈考边界，再让一个真的任务越挖越深，看数字跟不跟得上。
#include "kernel.h"

uint32_t stack_used(const task_t *t);

enum { WORDS = 256 };
STACK(stack, WORDS);
static task_t t;
static uint32_t after[4];

static void expect(const char *what, uint32_t got, uint32_t want)
{
    if (got == want)
        return;
    printf("FAIL  stackuse: %s: got %u bytes, want %u\n", what, got, want);
    exit(1);
}

static void paint(void)
{
    for (int i = 0; i < WORDS; i++)
        stack[i] = PAINT;
}

static __attribute__((noinline)) uint32_t dig(uint32_t n)       // 一层正好占 64 个字节
{
    uint32_t r;
    if (n == 0)
        return 0;
    __asm__ volatile("addi sp, sp, -64\n sw zero, 0(sp)" : : : "memory");
    r = dig(n - 1) + 1;
    __asm__ volatile("addi sp, sp, 64" : : : "memory");
    return r;
}

static void digger(void *arg)
{
    (void)arg;
    irq_off();                                  // 不让中断也来用这个栈，数字才是准的
    dig(1);
    for (int i = 0; i < 4; i++) {
        dig(2 + 2 * i);
        after[i] = stack_used(&t);
    }
    irq_on();
}

int main(void)
{
    t = (task_t){.stack = stack, .words = WORDS};
    paint();
    expect("a stack nobody has touched", stack_used(&t), 0);
    stack[WORDS - 1] = 0;
    expect("only the first word is used", stack_used(&t), 4);
    for (int i = 100; i < WORDS; i++)
        stack[i] = i;
    expect("156 words are used", stack_used(&t), 624);
    stack[120] = stack[121] = PAINT;            // 用过的地方也可能碰巧（或者因为没有写过）还是记号
    expect("some words in the middle still look painted", stack_used(&t), 624);
    for (int i = 0; i < WORDS; i++)
        stack[i] = 0;
    expect("used to the last word", stack_used(&t), 1024);

    task_create(&t, "digger", 1, digger, 0, stack, WORDS);
    kernel_run();
    const uint32_t step = after[1] - after[0];
    if (step < 128 || after[2] - after[1] != step || after[3] - after[2] != step) {
        printf("FAIL  stackuse: a task dug 2 levels deeper each time, but the numbers were %u %u %u %u\n", after[0], after[1], after[2], after[3]);
        return 1;
    }
    printf("a real task, digging deeper: %u %u %u %u bytes\n", after[0], after[1], after[2], after[3]);
    return 0;
}

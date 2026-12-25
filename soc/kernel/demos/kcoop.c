// 第一步：两个任务轮流运行，什么时候让出处理器由它们自己决定。没有中断，也没有调度器。
#include "lib.h"

void switch_to(uint32_t **save, uint32_t *load);                // switch.S

static uint32_t stack_a[256] __attribute__((aligned(16)));      // 每个任务有自己的栈。ABI 要求 sp 是 16 的倍数
static uint32_t stack_b[256] __attribute__((aligned(16)));
static uint32_t *sp_main, *sp_a, *sp_b;                         // 不在运行的任务，只要记住它的栈顶在哪里

static void task_a(void)
{
    for (int i = 1; i <= 3; i++) {
        printf("A %d\n", i);
        switch_to(&sp_a, sp_b);                                 // 把处理器让给 B
    }
    switch_to(&sp_a, sp_main);                                  // 做完了，回到 main
}

static void task_b(void)
{
    for (int i = 1;; i++) {
        printf("        B %d\n", i * 10);
        switch_to(&sp_b, sp_a);
    }
}

// 新任务从来没有运行过，栈上没有“上一次的现场”，就替它造一份：别的寄存器随便，只有 ra 要紧，它是第一次要去的地方
static uint32_t *new_stack(uint32_t *stack, int words, void (*entry)(void))
{
    uint32_t *sp = stack + words - 16;                          // switch_to 会从这里取回 13 个寄存器
    sp[0] = (uint32_t)entry;                                    // 0(sp) 是 ra
    return sp;
}

int main(void)
{
    sp_a = new_stack(stack_a, 256, task_a);
    sp_b = new_stack(stack_b, 256, task_b);
    switch_to(&sp_main, sp_a);                                  // main 停在这一行，直到有人换回来
    printf("back in main\n");
    return 0;
}

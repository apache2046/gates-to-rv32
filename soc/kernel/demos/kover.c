// 栈溢出。deep 每一轮递归得更深一点，总有一轮会长出自己的栈，踩到紧挨着的 victim 的栈上。
//   make run-kover                       内核每次换人之前看一眼栈底的记号
//   make run-kover DEFS=-DNO_CANARY      不看
//   make run-kover DEFS=-DLAZY           每一层都留着一大块不用：记号可能正好落在那里面
#include "kernel.h"

static struct { uint32_t victim[128], deep[128]; } stacks __attribute__((aligned(16)));      // 故意挨着：deep 往低处长，下面就是 victim
static task_t victim, deep;

static __attribute__((noinline)) uint32_t dig(uint32_t n)       // 每一层占一点栈
{
    volatile uint32_t local[12];
#ifdef LAZY
    local[n & 3] = n;
#else
    for (int i = 0; i < 12; i++)
        local[i] = n;
#endif
    return n ? dig(n - 1) + local[n & 3] : 0;
}

static void deep_task(void *arg)
{
    (void)arg;
    for (uint32_t n = 1;; n++) {
        dig(n);
        printf("depth %u is fine\n", n);
        task_sleep(1);
    }
}

static void victim_task(void *arg)                              // 老老实实，什么也没做错
{
    (void)arg;
    for (;;)
        task_sleep(1);
}

int main(void)
{
    task_create(&victim, "victim", 1, victim_task, 0, stacks.victim, 128);
    task_create(&deep, "deep", 2, deep_task, 0, stacks.deep, 128);
    kernel_run();
    return 0;
}

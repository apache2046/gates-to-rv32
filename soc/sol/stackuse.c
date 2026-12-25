// 练习 stackuse 的参考答案
#include "kernel.h"

uint32_t stack_used(const task_t *t)
{
    uint32_t clean = 0;                         // 从最低处往上数，还有几个字没有动过
    while (clean < t->words && t->stack[clean] == PAINT)
        clean++;
    return 4 * (t->words - clean);
}

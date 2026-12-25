// 练习 stackuse：一个任务的栈最深用到过哪里？
//   t->stack 是栈的最低处，一共 t->words 个字；task_create 把它们全部涂成了 PAINT。栈从高处往低处长。
//   返回用过多少个字节。
#include "kernel.h"

uint32_t stack_used(const task_t *t)
{
    (void)t;
    return 0;                                   // TODO
}

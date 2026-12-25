// 练习 timeout：带期限的 sem_take。最多等 n 个节拍，等到了返回 true，到点还没有等到返回 false。
//   n = 0：有就拿，没有立刻返回 false。
//   返回 false 的时候，信号量必须和没来过一样：既不少一个，等待队列里也没有留下自己。
//   返回 true 的时候，正好拿走一个。
// 不用改内核的文件。用得着的东西：
//   tick_hook        指向你的函数，每个节拍（在中断处理函数里，中断关着）叫它一次
//   wait_in(q)       当前任务到队列 q 里去等；wake(t) 把 t 从它所在的队列里拿出来，放回就绪队列
//   current->in      一个任务正排在哪条队列里
#include "kernel.h"

bool sem_take_for(sem_t *s, uint32_t n)
{
    (void)n;                                    // TODO：现在没有期限
    sem_take(s);
    return true;
}

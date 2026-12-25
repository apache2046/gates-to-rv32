// 练习 timeout 的参考答案
#include "kernel.h"

// 带期限等着的人，每人留一张条子，连成一串给节拍看。条子就放在各人自己的栈上：人在等，栈就不会动
struct note {
    task_t      *task;
    task_t     **queue;                         // 在哪条队列里等
    uint32_t     when;                          // 等到第几个节拍为止
    bool         late;                          // 到点了，没有等到
    struct note *next;
};
static struct note *notes;

static void look_at_clock(void)                 // 每个节拍叫一次
{
    for (struct note *n = notes; n; n = n->next)
        // ① 还在等，而且到点了
        if (n->task->in == n->queue && (int32_t)(n->when - ticks) <= 0) {
            n->late = true;
            wake(n->task);
        }
}

bool sem_take_for(sem_t *s, uint32_t n)
{
    struct note me = {.task = current, .queue = &s->waiters, .when = ticks + n};
    const uint32_t st = irq_off();
    if (s->count > 0) {
        s->count--;
    } else if (n == 0) {
        me.late = true;
    } else {
        me.next = notes;
        notes = &me;
        tick_hook = look_at_clock;
        wait_in(&s->waiters);
        struct note **p = &notes;               // 醒了，不管为什么，条子都要收回来
        while (*p != &me)
            p = &(*p)->next;
        *p = me.next;
    }
    leave(st);
    return !me.late;
}

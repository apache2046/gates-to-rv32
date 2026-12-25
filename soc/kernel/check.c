// check.c —— 每次换人之前，把内核的数据从头到尾查一遍。编译时加了 -DCHECK 才有。
// 查的都是“一直该成立”的事。这样抓到错误的时候，离出错的地方很近；等程序算出错误的结果再回头找，就难得多。
#include "kernel.h"

#ifdef CHECK
#include <stddef.h>

uint32_t checks;                                        // 查过多少次

#define MUST(ok, why)  do { if (!(ok)) panic("check: " why); } while (0)

void kernel_check(void)
{
    checks++;
    MUST(!(csr_read(mstatus) & 8), "interrupts are on inside the kernel");

    // ready、sleeping：次序对，里面的每个任务都认为自己在这里
    int n = 0;
    for (const task_t *t = ready; t; t = t->next, n++)
        MUST(t->in == &ready && (!t->next || t->prio >= t->next->prio), "the ready list is broken");
    for (const task_t *t = sleeping; t; t = t->next, n++)
        MUST(t->in == &sleeping && (!t->next || (int32_t)(t->next->wake - t->wake) >= 0), "the sleeping list is broken");

    for (const task_t *t = all_tasks; t; t = t->all) {
        // 每个任务恰好在一条队列里
        if (t->in == &ready || t->in == &sleeping) {
            n--;
        } else {
            MUST(t->in, "a task is in no list");
            const task_t *p = *t->in;
            while (p && p != t)
                p = p->next;
            MUST(p, "a waiting task is not in its list");
            if (!t->wants) {                            // 等的是信号量：有人在等，就不可能还有剩的
                const sem_t *s = (const sem_t *)((const char *)t->in - offsetof(sem_t, waiters));
                MUST(s->count == 0, "a task waits for a semaphore that is not empty");
            }
        }
        // 优先级：自己的，和等着它放锁的人里最急的，取大的那个。少了是反转，多了是忘了还
        int prio = t->base;
        for (const mutex_t *m = t->held; m; m = m->next) {
            MUST(m->owner == t, "a mutex has the wrong owner");
            if (m->waiters && m->waiters->prio > prio)
                prio = m->waiters->prio;
        }
        MUST(t->prio == prio, "a borrowed priority is missing, or was not given back");
        // 栈（空闲任务用的是 crt0 给的那个，不查）
        MUST(!t->words || t->stack[0] == PAINT, "stack overflow");
        MUST(!t->words || t == current || (t->sp >= t->stack && t->sp < t->stack + t->words), "sp is outside the stack");
    }
    MUST(n == 0, "a task is in two lists");
}
#endif

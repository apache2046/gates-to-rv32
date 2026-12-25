// sync.c —— 任务之间怎样互相等：信号量、互斥锁、消息队列。
// 三样东西的骨架一样：关中断，看一眼，条件不成立就排进等待队列。“看”和“排队”之间，绝不能让中断插进来。
#include "kernel.h"

// ───────────────────────── 信号量 ─────────────────────────
void sem_init(sem_t *s, int count)
{
    *s = (sem_t){.count = count};
}

void sem_take(sem_t *s)
{
    if (*(volatile int *)&s->count > 0) {
        const uint32_t st = irq_off();
        s->count--;
        leave(st);
    } else {
        const uint32_t st = irq_off();
        wait_in(&s->waiters);                   // sem_give 会直接交一个到手里，醒来不用再看 count
        leave(st);
    }
}

bool sem_try(sem_t *s)
{
    const uint32_t st = irq_off();
    const bool got = s->count > 0;
    if (got)
        s->count--;
    leave(st);
    return got;
}

void sem_give(sem_t *s)
{
    const uint32_t st = irq_off();
    if (s->waiters)
        wake(s->waiters);
    else
        s->count++;
    leave(st);
}

// ───────────────────────── 互斥锁 ─────────────────────────
static void own(mutex_t *m, task_t *t)          // m 从现在起归 t
{
    m->owner = t;
    m->next = t->held;
    t->held = m;
    t->wants = 0;
}

void mutex_lock(mutex_t *m)
{
    const uint32_t s = irq_off();
    if (!m->owner) {
        own(m, current);
    } else {
        current->wants = m;
#ifndef NO_INHERIT
        // 优先级继承：把自己的急借给拿着锁的人；那个人要是也在等一把锁，就一路借下去
        for (mutex_t *w = m; w && w->owner->prio < current->prio; w = w->owner->wants)
            set_prio(w->owner, current->prio);
#endif
        wait_in(&m->waiters);                   // mutex_unlock 会直接把锁交到手里
    }
    leave(s);
}

void mutex_unlock(mutex_t *m)
{
    const uint32_t s = irq_off();
    if (m->owner != current)
        panic("unlocking somebody else's mutex");
    mutex_t **p = &current->held;               // 从手里的那一串锁中拿掉它
    while (*p != m)
        p = &(*p)->next;
    *p = m->next;
    m->owner = 0;
    if (m->waiters) {                           // 有人在等：交给最急的那个
        task_t *heir = m->waiters;
        wake(heir);
        own(m, heir);
    }
    int prio = current->base;                   // 借来的要还；手里别的锁还有更急的人在等，就还不到底
    for (mutex_t *h = current->held; h; h = h->next)
        if (h->waiters && h->waiters->prio > prio)
            prio = h->waiters->prio;
    if (current->prio != prio)
        set_prio(current, prio);
    leave(s);
}

// ───────────────────────── 消息队列 ─────────────────────────
void queue_init(queue_t *q, uint32_t *slot, uint32_t size)
{
    *q = (queue_t){.slot = slot, .size = size, .room = {.count = (int)size}};
}

static void put(queue_t *q, uint32_t v)         // 已经占到了一格空位
{
    const uint32_t s = irq_off();
    q->slot[q->tail] = v;
    q->tail = q->tail + 1 == q->size ? 0 : q->tail + 1;
    irq_restore(s);
    sem_give(&q->used);
}

void queue_put(queue_t *q, uint32_t v)
{
    sem_take(&q->room);
    put(q, v);
}

bool queue_try_put(queue_t *q, uint32_t v)
{
    if (!sem_try(&q->room))
        return false;
    put(q, v);
    return true;
}

uint32_t queue_get(queue_t *q)
{
    sem_take(&q->used);
    const uint32_t s = irq_off();
    const uint32_t v = q->slot[q->head];
    q->head = q->head + 1 == q->size ? 0 : q->head + 1;
    irq_restore(s);
    sem_give(&q->room);
    return v;
}

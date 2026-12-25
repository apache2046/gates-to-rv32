// kernel.c —— 任务、调度、睡眠。
//
// 只有一条规矩要一直成立：ready 里是所有能运行的任务，按优先级从高到低排，队头就是正在运行的那一个。
// 别的函数只管把任务从一条队列挪到另一条，最后叫一声 dispatch：队头换了人，就切换过去。
// 凡是碰这些队列的代码，中断都关着。
#include "kernel.h"

#ifndef TICK
#define TICK 10000                              // 多少个周期一个节拍
#endif

task_t *ready, *sleeping, *all_tasks;           // 能运行的；在睡觉的，早醒的在前；全部
task_t *current;                                // 正在运行的
volatile uint32_t ticks;
uint32_t tick_cycles = TICK;
void (*tick_hook)(void);

static task_t   idle;                           // 空闲任务：别人都不能运行的时候，轮到它
static volatile uint32_t alive;                 // 还有几个任务没有结束
static uint64_t next_tick;
static uint32_t since;                          // 当前任务是从第几个周期开始运行的
static bool     in_irq;                         // 正在中断处理函数里

// ───────────────────────── 队列 ─────────────────────────
// 在队列 q 里，a 是不是该排在 b 的前面。睡觉的比谁先醒，别的比谁更急；分不出高下，先来的在前
static bool before(task_t **q, const task_t *a, const task_t *b)
{
    return q == &sleeping ? (int32_t)(a->wake - b->wake) <= 0 : a->prio >= b->prio;
}

void enqueue(task_t **q, task_t *t)
{
    task_t **p = q;
    while (*p && before(q, *p, t))
        p = &(*p)->next;
    t->next = *p;
    *p = t;
    t->in = q;
}

void dequeue(task_t *t)
{
    task_t **p = t->in;
    while (*p != t)
        p = &(*p)->next;
    *p = t->next;
    t->in = 0;
}

// ───────────────────────── 换人 ─────────────────────────
static void dispatch(void)                      // 中断必须关着
{
    kernel_check();                             // 只在测试时有内容，见 check.c
#ifndef NO_CANARY
    if (current->words && current->stack[0] != PAINT)       // 栈的最后一个字被写过了
        panic("stack overflow");
#endif
    if (ready == current)
        return;
    task_t *old = current;
    const uint32_t now = cycles();
    old->run += now - since;
    since = now;
    current = ready;
    switch_to(&old->sp, current->sp);           // 停在这里，直到有人把 old 换回来
}

void leave(uint32_t s)                          // 离开临界区。s 是进来时 irq_off() 给的
{
    if (s & 8)                                  // 中断本来开着：现在就可以换人
        dispatch();                             // 本来就关着：换人留给 kernel_trap 的最后一步
    irq_restore(s);
}

void wait_in(task_t **q)                        // 当前任务到 q 里去等。返回的时候，已经有人叫醒过它了
{
    if (in_irq)
        panic("an interrupt handler tried to wait");
    dequeue(current);
    enqueue(q, current);
    dispatch();
}

void wake(task_t *t)
{
    dequeue(t);
    enqueue(&ready, t);
}

void set_prio(task_t *t, int prio)
{
    task_t **q = t->in;
    dequeue(t);
    t->prio = prio;
    enqueue(q, t);                              // 换了优先级，在队列里的位置也要跟着换
}

// ───────────────────────── 任务 ─────────────────────────
void task_prepare(task_t *t, const char *name, int prio, uint32_t *stack, uint32_t words)
{
    for (uint32_t i = 0; i < words; i++)        // 先把整个栈涂上记号，以后看得出用到了哪里
        stack[i] = PAINT;
    *t = (task_t){.name = name, .prio = prio, .base = prio, .stack = stack, .words = words};
}

void task_admit(task_t *t)                      // 现场备好了，可以参加调度
{
    const uint32_t s = irq_off();
    alive++;
    t->all = all_tasks;
    all_tasks = t;
    enqueue(&ready, t);
    if (current)
        leave(s);
    // kernel_run 之前创建的：先不换人。中断也从此关着，等 kernel_run 来打开，那之前没有“当前任务”可以打断
}

void task_create(task_t *t, const char *name, int prio, void (*fn)(void *), void *arg,
                 uint32_t *stack, uint32_t words)
{
    task_prepare(t, name, prio, stack, words);
    t->sp = stack + words - 16;                 // 替它伪造一份 switch_to 的现场
    t->sp[0] = (uint32_t)task_start;            // ra：第一次换到它的时候，去 task_start
    t->sp[1] = (uint32_t)fn;                    // s0
    t->sp[2] = (uint32_t)arg;                   // s1
    task_admit(t);
}

void task_exit(void)
{
    irq_off();
    if (current->held)
        panic("a task ended with a mutex in its hands");
    task_t **p = &all_tasks;
    while (*p != current)
        p = &(*p)->all;
    *p = current->all;
    alive--;
    dequeue(current);
    dispatch();                                 // 不会再回来
    panic("a finished task came back");
}

void task_yield(void)
{
    const uint32_t s = irq_off();
    wake(current);                              // 拿出来再放回去，就排到同级的最后面了
    leave(s);
}

void task_sleep_until(uint32_t when)
{
    const uint32_t s = irq_off();
    current->wake = when;
    wait_in(&sleeping);
    leave(s);
}

void task_sleep(uint32_t n)
{
    task_sleep_until(ticks + n);
}

// ───────────────────────── 节拍 ─────────────────────────
static void tick(void)                          // 定时器中断的处理函数
{
    next_tick += tick_cycles;                   // 从约好的时刻算起，不从“现在”算起
    timer_at(next_tick);
    ticks++;
    while (sleeping && (int32_t)(sleeping->wake - ticks) <= 0)
        wake(sleeping);
    if (tick_hook)
        tick_hook();
    wake(current);                              // 时间片用完了：排到同级的最后面
}

// ───────────────────────── trap ─────────────────────────
void kernel_trap(frame_t *f, uint32_t cause, uint32_t tval)         // 由 entry.S 调用
{
    if (cause >> 31) {                          // 中断：sw/lib/irq.c 认出是谁，去叫登记过的处理函数
        in_irq = true;
        trap_handler(cause, f->mepc, tval);
        in_irq = false;
    } else if ((f->mstatus & 0x1800) == 0) {    // MPP = 00，从 U 态来的：系统调用，或者用户程序出了错
        user_trap(f, cause, tval);
    } else {                                    // 内核自己，或者 M 态的任务出了错。没有人能收拾，停机
        printf("\n[kernel] exception %u in task %s at 0x%08x, mtval = 0x%08x\n",
               cause, current ? current->name : "?", f->mepc, tval);
        _exit(100 + (int)cause);
    }
    dispatch();                                 // 刚才可能叫醒了更急的任务
}

void panic(const char *why)
{
    irq_off();
    printf("\n[kernel] panic in task %s, tick %u: %s\n",
           current ? current->name : "?", ticks, why);
    _exit(99);
}

// main 调用它，main 就变成了空闲任务：栈还是 crt0 给的那个，别人都不能运行的时候才轮到它
void kernel_run(void)
{
    irq_off();
    idle = (task_t){.name = "idle", .all = all_tasks};
    all_tasks = current = &idle;
    enqueue(&ready, &idle);
    since = cycles();
    next_tick = time_now() + tick_cycles;
    timer_at(next_tick);
    timer_handler(tick);
    dispatch();                                 // 换到最急的那个任务
    irq_on();
    while (alive)
        wait_for_interrupt();
    irq_off();
    timer_at(~0ull);
    ready = all_tasks = current = 0;
}

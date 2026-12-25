// kernel.h —— 小内核给任务用的全部东西。实现在 kernel.c（任务和调度）、sync.c（锁、信号量、队列）、user.c（U 态）。
#pragma once
#include <stdbool.h>
#include "lib.h"

// ───────────────────────── 任务 ─────────────────────────
// 任务控制块（TCB）：内核为一个任务记着的一切。寄存器不在这里，它们在任务自己的栈上，这里只记栈顶
typedef struct task task_t;
struct task {
    uint32_t     *sp;               // 不在运行的时候，栈顶在哪里
    const char   *name;
    int           prio;             // 现在的优先级，1 – 7，越大越急；0 只给空闲任务
    int           base;             // 本来的优先级。拿着别人急等的锁时，prio 会临时高过它
    task_t      **in;               // 正排在哪条队列里：ready、sleeping，或者某个等待队列
    task_t       *next;             // 同一条队列里的下一个
    uint32_t      wake;             // 在睡觉的话，第几个节拍醒
    struct mutex *held;             // 手里的锁，连成一串
    struct mutex *wants;            // 正在等的锁
    uint32_t     *stack;            // 栈的最低处。栈从高处往低处长，长到这里就是溢出了
    uint32_t      words;            // 栈有多少个字
    uint32_t      run;              // 一共运行了多少个周期
    task_t       *all;              // 全部任务连成一串，检查和统计时用
};

#define STACK(name, words)  static uint32_t name[words] __attribute__((aligned(16)))    // ABI 要求 sp 是 16 的倍数

void task_create(task_t *t, const char *name, int prio, void (*fn)(void *), void *arg,
                 uint32_t *stack, uint32_t words);
void kernel_run(void);                              // 开始调度；全部任务都结束以后才返回
void task_yield(void);                              // 这一轮不要了，让同级的先来
void task_sleep(uint32_t n);                        // 睡 n 个节拍
void task_sleep_until(uint32_t when);               // 睡到第 when 个节拍
void task_exit(void) __attribute__((noreturn));     // 任务函数返回时也会走到这里

extern task_t *current;                             // 正在运行的任务
extern volatile uint32_t ticks;                     // 从开始到现在的节拍数
extern uint32_t tick_cycles;                        // 多少个周期一个节拍，随时可以改
extern void (*tick_hook)(void);                     // 不是 0 的话，每个节拍叫它一次。它在中断处理函数里，要快，不能等

// ───────────────────────── 信号量、互斥锁、消息队列 ─────────────────────────
typedef struct {
    int           count;                            // 还剩几个
    task_t       *waiters;                          // 谁在等，最急的在前
} sem_t;

typedef struct mutex {
    task_t       *owner;                            // 谁拿着，0 = 没有人
    task_t       *waiters;
    struct mutex *next;                             // 同一个任务手里的下一把锁
} mutex_t;

typedef struct {
    uint32_t     *slot;                             // 环形缓冲区，一格一个字
    uint32_t      size, head, tail;                 // 从 head 取，往 tail 放
    sem_t         used, room;                       // 有几格装着东西，有几格空着
} queue_t;

void sem_init(sem_t *s, int count);
void sem_take(sem_t *s);                            // 没有就等
bool sem_try(sem_t *s);                             // 没有就算了，返回 false。中断处理函数里也能用
void sem_give(sem_t *s);                            // 中断处理函数里也能用
void mutex_lock(mutex_t *m);
void mutex_unlock(mutex_t *m);
void queue_init(queue_t *q, uint32_t *slot, uint32_t size);
void queue_put(queue_t *q, uint32_t v);             // 满了就等
bool queue_try_put(queue_t *q, uint32_t v);         // 满了就算了，返回 false。中断处理函数里也能用
uint32_t queue_get(queue_t *q);                     // 空了就等

// ───────────────────────── U 态的任务 ─────────────────────────
void user_create(task_t *t, const char *name, int prio, void (*fn)(void *), void *arg,
                 uint32_t *user_stack, uint32_t user_words, uint32_t *stack, uint32_t words);

// ───────────────────────── 以下只给内核自己的几个文件用 ─────────────────────────
#define PAINT 0xc0dec0deu                           // 没有用过的栈是这个样子

typedef struct {                                    // trap frame：和 entry.S 里的偏移一一对应
    uint32_t ra, t0, t1, t2, a0, a1, a2, a3, a4, a5, a6, a7, t3, t4, t5, t6;
    uint32_t mepc, mstatus, sp, gp, tp, unused[3];
} frame_t;

void switch_to(uint32_t **save, uint32_t *load);    // switch.S
void trap_exit(void);                               // entry.S
void task_start(void);
void user_trap(frame_t *f, uint32_t cause, uint32_t tval);          // user.c
void trap_handler(uint32_t cause, uint32_t epc, uint32_t tval);     // sw/lib/irq.c：看原因，叫登记过的处理函数
void task_prepare(task_t *t, const char *name, int prio, uint32_t *stack, uint32_t words);      // kernel.c
void task_admit(task_t *t);
void enqueue(task_t **q, task_t *t);
void dequeue(task_t *t);
void wait_in(task_t **q);
void wake(task_t *t);
void set_prio(task_t *t, int prio);
void leave(uint32_t s);
void panic(const char *why) __attribute__((noreturn));
extern task_t *ready, *sleeping, *all_tasks;

#ifdef CHECK
void kernel_check(void);                            // check.c：把内核的全部数据查一遍，不对就停机。只在测试时编译进来
#else
static inline void kernel_check(void) { }
#endif

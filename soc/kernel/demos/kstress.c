// 折腾内核：十个任务同时用上每一样东西，定时器、软件中断随时打断它们，节拍的长短每次都随机。
// 每次换人之前，check.c 把内核的数据查一遍；每一轮结束，核对每个任务的账。
//   ROUNDS 轮，每轮换一套随机数；一个节拍在 LO 到 LO + SPAN 个周期之间随机。LO 要比一次中断处理长，不然就是中断风暴
#include "kernel.h"
#include "user.h"

#ifndef ROUNDS
#define ROUNDS 10
#endif
#ifndef LO
#define LO     1500
#endif
#ifndef SPAN
#define SPAN   3000
#endif
#ifndef SEED
#define SEED   1
#endif

int regtest(uint32_t seed, uint32_t rounds);            // regtest.S
#ifndef SHARED
#define SHARED volatile                                 // make iss-kstress DEFS=-DSHARED=  试试忘了写它
#endif

#ifdef CHECK
extern uint32_t checks;                                 // check.c
#else
static uint32_t checks;
#endif

enum { WORDS = 256, ITEMS = 40, ADDS = 25, ASKS = 20, RINGS = 50 };       // 铃至少响 ASKS 次加上每个节拍一次，够 RINGS 次
STACK(stacks, 11 * WORDS);
STACK(user_stack, 64);
static task_t   t[11];
static uint32_t rnd = SEED;

static uint32_t random32(void)                          // 几个任务都来取，没有保护：碰巧撞上，随机数只会更随机
{
    rnd ^= rnd << 13, rnd ^= rnd >> 17, rnd ^= rnd << 5;
    return rnd;
}

static void fail(const char *what, uint32_t got, uint32_t want)
{
    irq_off();
    printf("FAIL  kstress: %s: got %u, want %u (tick %u)\n", what, got, want, ticks);
    exit(1);
}

// ── 1. 只看寄存器的任务：两个在 M 态，一个在 U 态 ──
static void watch_registers(void *arg)
{
    for (uint32_t i = 0; i < 12; i++) {
        const int bad = regtest((uint32_t)arg + i, 20);
        if (bad)
            fail("a register changed under a task, x", (uint32_t)bad, 0);
        task_yield();
    }
}

static volatile uint32_t user_bad;
static void user_registers(void *arg)
{
    for (uint32_t i = 0; i < 6; i++) {
        user_bad |= (uint32_t)regtest((uint32_t)arg + i, 20);
        u_sleep(1);
    }
}

// ── 2. 生产者和消费者：队列只有三格，两边都常常要等 ──
static uint32_t slots[3];
static queue_t  queue;
static void producer(void *arg)
{
    for (uint32_t i = 0; i < ITEMS; i++)
        queue_put(&queue, (uint32_t)arg + i);
}

static void consumer(void *arg)
{
    for (uint32_t i = 0; i < ITEMS; i++) {
        const uint32_t v = queue_get(&queue);
        if (v != (uint32_t)arg + i)
            fail("wrong item in the queue", v, (uint32_t)arg + i);
        if (i % 8 == 7)
            task_sleep(1);
    }
}

// ── 3. 三个任务给同一个数加 1，读和写之间故意留出空当，全靠锁保护；其中一个还要再拿一把锁 ──
static mutex_t  outer, inner;
static volatile uint32_t total;
static void adder(void *arg)
{
    for (uint32_t i = 0; i < ADDS; i++) {
        if (arg)
            mutex_lock(&outer);
        mutex_lock(&inner);
        const uint32_t seen = total;
        for (volatile uint32_t k = random32() % 16; k; k--) { }
        total = seen + 1;
        mutex_unlock(&inner);
        if (arg)
            mutex_unlock(&outer);
        else if (random32() % 4 == 0)
            task_sleep(1);
    }
}

// ── 4. 两种中断都给同一个信号量，一个任务来取：正在取的时候，中断随时会来 ──
static sem_t    bell;
static SHARED uint32_t rung;

static void ring(void)                                  // 在中断处理函数里
{
    rung++;
    sem_give(&bell);
}

static void on_software(void)
{
    MSIP = 0;
    ring();
}

static void listener(void *arg)
{
    (void)arg;
    for (uint32_t i = 0; i < RINGS; i++) {
        sem_take(&bell);
        if (random32() % 2)                             // 一半的时候忙一会儿再来取：不然每次都是它在等铃，铃从不等它
            for (volatile uint32_t k = random32() % 600; k; k--) { }
    }
}

static void ringer(void *arg)
{
    (void)arg;
    for (int i = 0; i < ASKS; i++) {
        MSIP = 1;                                       // 自己摇一次，中断马上就来
        const uint32_t seen = rung;
        while (rung == seen) { }                        // 再等节拍来摇一次
    }
}

// ── 5. 每个节拍醒一次，换一个节拍长度 ──
static void jitter(void *arg)
{
    (void)arg;
    for (uint32_t i = 0; i < 40; i++) {
        tick_cycles = LO + random32() % SPAN;
        task_sleep(1);
    }
}

static void add(int i, const char *name, int prio, void (*fn)(void *), uint32_t arg)
{
    task_create(&t[i], name, prio, fn, (void *)arg, stacks + i * WORDS, WORDS);
}

int main(void)
{
    software_handler(on_software);
    tick_hook = ring;
    for (uint32_t round = 0; round < ROUNDS; round++) {
        total = rung = 0;
        sem_init(&bell, 0);
        queue_init(&queue, slots, 3);
        tick_cycles = LO + random32() % SPAN;
        add(0, "reg1", 1, watch_registers, random32());
        add(1, "reg2", 1, watch_registers, random32());
        add(2, "producer", 2, producer, round * 1000);
        add(3, "consumer", 3, consumer, round * 1000);
        add(4, "add1", 1, adder, 1);
        add(5, "add2", 4, adder, 0);
        add(6, "add3", 2, adder, 0);
        add(7, "ringer", 2, ringer, 0);
        add(8, "listener", 5, listener, 0);
        add(9, "jitter", 6, jitter, 0);
        user_create(&t[10], "user", 1, user_registers, (void *)random32(), user_stack, 64, stacks + 10 * WORDS, WORDS);
        kernel_run();
        if (total != 3 * ADDS)
            fail("additions under the mutex", total, 3 * ADDS);
        if (user_bad)
            fail("a register changed in user mode, x", user_bad, 0);
        if (bell.count != (int)(rung - RINGS))
            fail("semaphore", (uint32_t)bell.count, rung - RINGS);

        if (queue.used.count || queue.room.count != 3)
            fail("the queue is not empty", (uint32_t)queue.used.count, 0);
    }
    printf("PASS  kstress: %u rounds, %u ticks, %u checks\n", ROUNDS, ticks, checks);
    return 0;
}

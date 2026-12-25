// two.c —— 两个线程往同一个计数器里加，各加 N 次，每次加 1。三种加法各来一遍，看最后是不是 2 × N。
#include "threads.h"

#ifndef N
#define N 20000
#endif

static volatile uint32_t count;                 // 两个线程都往这里加
static volatile uint32_t torn, again;           // 换人时正好断在 lw 和 sw 之间的次数；sc 失败的次数

// 一、三条普通的指令。标号给 switched_from 用：被换下来时 pc 在 torn_from 和 torn_to 之间，就是断在了中间
extern const char torn_from[], torn_to[];
static __attribute__((noinline)) void add_plain(void)
{
    __asm__ volatile("lw    t0, 0(%0)\n"
                     ".globl torn_from\ntorn_from:\n"
                     "addi  t0, t0, 1\n"
                     "sw    t0, 0(%0)\n"
                     ".globl torn_to\ntorn_to:\n" : : "r"(&count) : "t0", "memory");
}

// 二、一条指令做完读、加、写
static __attribute__((noinline)) void add_amo(void)
{
    __asm__ volatile("amoadd.w zero, %1, (%0)" : : "r"(&count), "r"(1) : "memory");
}

// 三、先预约，再有条件地写：中途被打断过，sc 就不写，返回 1，从头再来
static __attribute__((noinline)) void add_lrsc(void)
{
    uint32_t failed;
    for (;;) {
        __asm__ volatile("lr.w  t0, (%1)\n"
                         "addi  t0, t0, 1\n"
                         "sc.w  %0, t0, (%1)" : "=&r"(failed) : "r"(&count) : "t0", "memory");
        if (!failed) return;
        again++;
    }
}

static void (*volatile add)(void);

static void work(int me)
{
    (void)me;
    for (int i = 0; i < N; i++) add();
}

void switched_from(uint32_t pc)
{
    torn += pc >= (uint32_t)torn_from && pc < (uint32_t)torn_to;
}

static void run(const char *name, void (*how)(void))
{
    count = torn = again = 0;
    add = how;
    both(work);
    printf("%s  %5d  %5d  %5d  %5d  %5d\n", name, (int)count, (int)(2 * N - count), (int)switches, (int)torn, (int)again);
}

int main(void)
{
    printf("两个线程各加 %d 次，应当得到 %d\n", N, 2 * N);
    printf("            得到   少了   换人  断在中间  sc 失败\n");
    run("lw addi sw", add_plain);
    run("amoadd.w  ", add_amo);
    run("lr.w sc.w ", add_lrsc);
    return 0;
}

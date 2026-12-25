// 四个 U 态的任务。good 守规矩；csr、hole 各犯一种硬件拦得住的错；evil 犯的错，硬件拦不住。
#include "kernel.h"
#include "user.h"

STACK(stacks, 4 * 256);                         // 内核栈：进了内核以后用
STACK(user_stacks, 4 * 128);                    // 用户栈：自己用
static task_t good, csr, hole, evil;

static void good_task(void *arg)
{
    (void)arg;
    for (int i = 0; i < 4; i++) {
        u_puts("good: still here\n");
        u_sleep(2);
    }
}

static void csr_task(void *arg)                 // 想自己关掉中断，独占处理器
{
    (void)arg;
    u_puts("csr: turning interrupts off\n");
    csr_clear(mstatus, 8);
    u_puts("csr: did it!\n");
}

static void hole_task(void *arg)                // 读一个空地址：先骗内核替它读，再自己读
{
    (void)arg;
    if (u_write((const char *)0x40000000, 4) == ~0u)
        u_puts("hole: the kernel did not fall for it\n");
    u_puts("hole: reading 0x40000000\n");
    (void)REG32(0x40000000);
    u_puts("hole: did it!\n");
}

static void evil_task(void *arg)                // 不经过内核，直接写串口；再去改内核的变量
{
    (void)arg;
    uart_puts("evil: talking to the UART myself\n");
    ticks += 1000000;
    u_puts("evil: changed a kernel variable\n");
}

static void user(int i, task_t *t, const char *name, void (*fn)(void *))
{
    user_create(t, name, 1, fn, 0, user_stacks + i * 128, 128, stacks + i * 256, 256);
}

int main(void)
{
    tick_cycles = 200000;                       // 第一个节拍之前，开头那些行都能打完，不会搅在一起
    user(0, &good, "good", good_task);
    user(1, &csr, "csr", csr_task);
    user(2, &hole, "hole", hole_task);
    user(3, &evil, "evil", evil_task);
    kernel_run();
    printf("the kernel survived; ticks = %u\n", ticks);
    return 0;
}

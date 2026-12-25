// user.c —— 在 U 态运行的任务：怎样造出来，它的系统调用怎样处理，它出了错怎么办。
#include "kernel.h"
#include "user.h"

static void user_return(void)                           // 在 U 态执行：任务函数返回时到这里
{
    u_exit();
}

// 一个 U 态任务有两个栈：自己用的，和进了内核以后用的。用户的 sp 随它怎么改，内核不能把东西存到那上面去
void user_create(task_t *t, const char *name, int prio, void (*fn)(void *), void *arg,
                 uint32_t *user_stack, uint32_t user_words, uint32_t *stack, uint32_t words)
{
    extern char __global_pointer$[];
    task_prepare(t, name, prio, stack, words);
    frame_t *f = (frame_t *)(stack + words) - 1;        // 伪造一份 trap 的现场，好像它刚从 U 态进来过一次
    *f = (frame_t){
        .mepc    = (uint32_t)fn,
        .mstatus = 0x80,                                // MPP = 00：mret 去 U 态；MPIE = 1：到了那里中断是开着的
        .sp      = (uint32_t)(user_stack + user_words),
        .gp      = (uint32_t)__global_pointer$,
        .ra      = (uint32_t)user_return,
        .a0      = (uint32_t)arg,
    };
    t->sp = (uint32_t *)f - 16;                         // 再往下是 switch_to 的现场
    t->sp[0] = (uint32_t)trap_exit;                     // 第一次换到它，直接走“从 trap 返回”的那条路
    task_admit(t);
}

// ───────────────────────── 系统调用 ─────────────────────────
static uint32_t sys_write(uint32_t p, uint32_t n)
{
#ifndef TRUST_USER
    extern char __stack_top[];                          // RAM 的末尾
    const uint32_t end = (uint32_t)__stack_top;
    // 指针是用户给的，不能信：不查一下，一个坏指针就能让内核自己出异常
    if (p < RAM_BASE || p > end || n > end - p)
        return ~0u;
#endif
    for (uint32_t i = 0; i < n; i++)
        uart_putc(((const char *)p)[i]);
    return n;
}

static void syscall(frame_t *f)
{
    f->mepc += 4;                                       // 回去的时候跳过 ecall，不然又会执行它
    switch (f->a7) {
    case SYS_EXIT:  task_exit();
    case SYS_WRITE: f->a0 = sys_write(f->a0, f->a1); break;
    case SYS_SLEEP: task_sleep(f->a0); break;
    case SYS_TICKS: f->a0 = ticks; break;
    default:        f->a0 = ~0u;                        // 没有这个编号
    }
}

void user_trap(frame_t *f, uint32_t cause, uint32_t tval)
{
    irq_on();                                           // 现场都存好了：替用户做事的时候，可以被打断、被换走
    if (cause == 8) {                                   // ecall
        syscall(f);
    } else {                                            // 别的异常：只结束它一个，别人照常运行
        printf("\n[kernel] task %s stopped: exception %u at 0x%08x, mtval = 0x%08x\n",
               current->name, cause, f->mepc, tval);
        task_exit();
    }
    irq_off();
}

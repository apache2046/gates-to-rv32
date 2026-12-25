// 中断的分发：trap.S 存好寄存器以后调用 trap_handler，它看 mcause，再去叫登记过的那个函数。
#include "lib.h"

#ifdef __riscv_zicsr
static handler_t on_timer, on_software, on_source[32];

void timer_handler(handler_t fn)
{
    on_timer = fn;
    csr_set(mie, 1 << 7);                       // MTIE：允许定时器中断（总开关是 irq_on）
}

void software_handler(handler_t fn)
{
    on_software = fn;
    csr_set(mie, 1 << 3);
}

void irq_handler(int source, int priority, handler_t fn)
{
    on_source[source] = fn;
    PLIC_PRIORITY(source) = (uint32_t)priority;
    PLIC_ENABLE |= 1u << source;
    csr_set(mie, 1 << 11);                      // MEIE：允许外部中断
}

// 没有人处理的异常：说清楚出了什么事，然后结束。程序可以自己写一个同名的函数换掉它（weak）
__attribute__((weak)) void unexpected_trap(uint32_t cause, uint32_t epc, uint32_t tval)
{
    static const char *const name[] = {"取指地址不对齐", "取指访问错误", "非法指令", "断点", "load 地址不对齐", "load 访问错误", "store 地址不对齐", "store 访问错误"};
    printf("\n[异常] mcause = %d（%s），mepc = 0x%08x，mtval = 0x%08x\n", (int)cause, cause < 8 ? name[cause] : "其他", epc, tval);
    _exit(100 + (int)(cause & 31));
}

void trap_handler(uint32_t cause, uint32_t epc, uint32_t tval)
{
    if (cause == 0x80000007 && on_timer) {
        on_timer();
    } else if (cause == 0x80000003 && on_software) {
        on_software();
    } else if (cause == 0x8000000b) {
        for (uint32_t id; (id = PLIC_CLAIM) != 0; PLIC_CLAIM = id)     // 读 = 认领，写回 = 处理完了；直到没有人在等
            on_source[id]();
    } else {
        unexpected_trap(cause, epc, tval);
    }
}
#endif

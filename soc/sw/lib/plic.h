// plic.h —— 处理函数里的慢活：让更急的外部中断插进来
#pragma once
#include "lib.h"

#ifdef __riscv_zicsr
// 在中断处理函数里调用：运行 slow()，这期间优先级高于 level 的外部中断可以打断它。
// mepc、mstatus 硬件只有一份，被插队就会盖掉，所以先存到自己的栈上
static inline void irq_let_in(uint32_t level, void (*slow)(void))
{
    const uint32_t epc = csr_read(mepc), status = csr_read(mstatus), old = PLIC_THRESHOLD;
    PLIC_THRESHOLD = level;                 // 不比我急的，等我做完
    csr_set(mstatus, 8);                    // 重新打开总开关
    slow();
    csr_clear(mstatus, 8);
    PLIC_THRESHOLD = old;
    csr_write(mstatus, status);
    csr_write(mepc, epc);
}
#endif

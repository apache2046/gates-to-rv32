// la.h —— 片上逻辑分析仪。寄存器的说明在 rtl/logic_analyser.sv 开头，32 根探头接的是什么在 rtl/soc_top.sv（找 g_la）。
#pragma once
#include "lib.h"

#define LA_CTRL   REG32(LA_BASE + 0x00)
#define LA_MASK   REG32(LA_BASE + 0x04)
#define LA_VALUE  REG32(LA_BASE + 0x08)
#define LA_EDGE   REG32(LA_BASE + 0x0c)
#define LA_POST   REG32(LA_BASE + 0x10)
#define LA_DIV    REG32(LA_BASE + 0x14)
#define LA_INDEX  REG32(LA_BASE + 0x18)
#define LA_DATA   REG32(LA_BASE + 0x1c)
#define LA_COUNT  REG32(LA_BASE + 0x20)
#define LA_TRIG   REG32(LA_BASE + 0x24)

// 探头，和 soc_top 里的次序一致
#define LA_IRQ_EXTERNAL (1u << 31)
#define LA_IRQ_TIMER    (1u << 30)
#define LA_UART_RX      (1u << 29)
#define LA_UART_TX      (1u << 28)
#define LA_TRAP         (1u << 20)      // 这个周期进了 trap
#define LA_VALID        (1u << 19)      // 这个周期退休了一条指令，低 19 位是它的地址

// 等到 mask 里的位等于 value，而且 edge 里的位是刚变的，再记 post 个样本就停
static inline void la_arm(uint32_t mask, uint32_t value, uint32_t edge, uint32_t post)
{
    LA_MASK = mask, LA_VALUE = value, LA_EDGE = edge, LA_POST = post, LA_DIV = 0;
    LA_CTRL = 1;
}
static inline int la_done(void) { return (LA_CTRL >> 2) & 1; }

// 从串口送出去：一行头，每行 8 个样本，最后一行是校验和。电脑这边用 fpga/la/la2vcd.py 收
static inline void la_dump(void)
{
    uint32_t n = LA_COUNT, sum = 0;
    printf("LA %u %u %u\n", n, LA_TRIG, LA_DIV + 1);
    LA_INDEX = 0;
    for (uint32_t i = 0; i < n; i++) {
        uint32_t w = LA_DATA;
        sum = (sum << 5 | sum >> 27) ^ w;
        printf("%08x%c", w, i % 8 == 7 || i == n - 1 ? '\n' : ' ');
    }
    printf("END %08x\n", sum);
}

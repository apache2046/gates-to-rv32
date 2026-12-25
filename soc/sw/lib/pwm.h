// pwm.h —— 四路 PWM，也是第二个定时器。硬件要带 HAS_PWM=1
#pragma once
#include "lib.h"

#define PWM_CTRL      REG32(PWM_BASE + 0x00)             // 读写 | 第 0 位 EN：在走；第 1 位 IE：走完一圈就中断
#define PWM_PRESCALE  REG32(PWM_BASE + 0x04)             // 读写 | 每 PRESCALE + 1 个时钟周期走一格，16 位
#define PWM_PERIOD    REG32(PWM_BASE + 0x08)             // 读写 | 一圈是 PERIOD + 1 格
#define PWM_COUNT     REG32(PWM_BASE + 0x0c)             // 只读 | 现在走到第几格
#define PWM_IP        REG32(PWM_BASE + 0x10)             // 写 1 清零 | 第 0 位：走完过一圈
#define PWM_DUTY(i)   REG32(PWM_BASE + 0x20 + 4 * (i))   // 读写 | 第 i 路：一圈里有多少格是 1，i = 0 – 3

// 没有单独的 .c：每件事都只是写一两个寄存器
static inline void pwm_start(uint32_t prescale, uint32_t period, int with_interrupt)
{
    PWM_CTRL = 0;                                        // 停着的时候写，立刻生效
    PWM_PRESCALE = prescale;
    PWM_PERIOD = period;
    PWM_IP = 1;
    PWM_CTRL = with_interrupt ? 3 : 1;
}

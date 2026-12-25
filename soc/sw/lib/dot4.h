// dot4.h —— 从 C 里用自定义的点积指令。硬件是 cpu/sys/rtl/custom_unit.sv，要在 CUSTOM = 1 的处理器上才能用。
// 编译器不认识它们，所以用汇编器的 .insn：r 型，opcode 0x0b（custom-0），funct3，funct7，目的寄存器，两个源寄存器。
#pragma once
#include "soc.h"

// 四个 int8 连在一起，当一个 32 位的字来读；地址必须是 4 的倍数。
// may_alias 告诉编译器：它和 int8_t 数组说的是同一片内存，不要自作聪明地调换读写的次序
typedef uint32_t __attribute__((may_alias)) four_t;

// 返回 a0·b0 + a1·b1 + a2·b2 + a3·b3
static inline int32_t dot4(uint32_t a, uint32_t b)
{
    int32_t sum;
    __asm__(".insn r 0x0b, 0, 0, %0, %1, %2" : "=r"(sum) : "r"(a), "r"(b));
    return sum;
}

// 累加器在处理器里，编译器看不见它，所以下面两条都要写 volatile：不许省掉，不许调换先后
static inline void dot4a(uint32_t a, uint32_t b)            // 累加器 += 点积
{
    __asm__ volatile(".insn r 0x0b, 1, 0, x0, %0, %1" : : "r"(a), "r"(b));
}
static inline int32_t accx(int32_t next)                    // 取出累加器，同时换成新的值
{
    int32_t old;
    __asm__ volatile(".insn r 0x0b, 2, 0, %0, %1, x0" : "=r"(old) : "r"(next));
    return old;
}

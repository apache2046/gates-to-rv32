// 这块 SoC 的全部“驱动”：外设寄存器的地址，和几个打印用的函数。
#ifndef SOC_H
#define SOC_H

#include <stdint.h>

#define REG32(addr)   (*(volatile uint32_t *)(addr))    // volatile：每次读写都要真的访问，不许编译器省掉

#define UART_TX       REG32(0x10000000)     // 写：发送一个字节
#define UART_STATUS   REG32(0x10000004)     // 第 0 位：可以发送
#define MTIME         REG32(0x20000000)     // 定时器现在的值（低 32 位）
#define MTIMECMP      REG32(0x20000008)     // 到这个值就请求中断（低 32 位）
#define MTIMECMP_HI   REG32(0x2000000C)
#define GPIO          REG32(0x30000000)     // 低 8 位接到引脚

// 读写 CSR 没有对应的 C 语法，只能嵌一条汇编
#define csr_write(csr, value)  __asm__ volatile ("csrw " #csr ", %0" : : "r"((uint32_t)(value)))
#define csr_set(csr, bits)     __asm__ volatile ("csrs " #csr ", %0" : : "r"((uint32_t)(bits)))

void uart_putc(char c);
void uart_puts(const char *s);
void uart_dec(uint32_t value);              // 十进制
void uart_hex(uint32_t value);              // 8 位十六进制

#endif

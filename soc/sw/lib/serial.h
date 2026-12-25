// serial.h —— 中断驱动的串口：收、发各有一个环形缓冲，程序忙别的事时，字节照样进出。
// 和 uart.c 二选一：调用过 serial_init 以后，不要再用 uart_putc、printf（它们会和中断处理函数抢同一个寄存器）
#pragma once
#include "lib.h"

void serial_init(uint32_t divisor, int priority);      // 打开 FIFO 和接收中断；divisor 同 uart_init；总开关 irq_on 由调用者来开
int  serial_read(void);                                // 有收到的字节就返回它，没有就返回 −1
void serial_write(const void *data, uint32_t n);       // 放进发送缓冲就返回；缓冲满了才等
void serial_puts(const char *s);
uint32_t serial_room(void);                            // 发送缓冲还放得下几个；写的不比它多，serial_write 就不会等
void serial_flush(void);                               // 等到全部真的发完
extern volatile uint32_t serial_lost;                  // 接收缓冲满了，或者来不及从 FIFO 里取，丢了几次
extern volatile uint32_t serial_irqs;                  // 中断处理函数进来过几次

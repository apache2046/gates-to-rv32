// threads.h —— 一颗处理器，两个线程。定时器一响就换人，间隔取随机数，好让中断落在各种地方。
#pragma once
#include "lib.h"

void both(void (*work)(int me));            // 两个线程同时做：一个执行 work(0)，一个执行 work(1)，都做完才返回
extern volatile uint32_t switches;          // 这一次 both 里换了几次人
void switched_from(uint32_t pc);            // 每次换人时调用，pc 是被换下来的线程停在哪里；程序自己写一个就能旁观

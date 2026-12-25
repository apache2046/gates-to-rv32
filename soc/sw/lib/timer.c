// 定时器：CLINT 里的 mtime 和 mtimecmp 都是 64 位，处理器一次只能读写 32 位。
#include "lib.h"

uint64_t time_now(void)
{
    uint32_t hi, lo;
    do {                                        // 两次读之间，低位可能刚好进位：高位变了就重来
        hi = MTIME_HI;
        lo = MTIME_LO;
    } while (hi != MTIME_HI);
    return (uint64_t)hi << 32 | lo;
}

void timer_at(uint64_t when)
{
    MTIMECMP_HI = 0xffffffff;                   // 先写成“永远不到”，免得只改了一半的时候冒出一次假中断
    MTIMECMP_LO = (uint32_t)when;
    MTIMECMP_HI = (uint32_t)(when >> 32);
}

void delay(uint32_t ticks)
{
    const uint32_t start = MTIME_LO;
    while (MTIME_LO - start < ticks) { }        // 用减法比较：计数器转过一圈也不会算错
}

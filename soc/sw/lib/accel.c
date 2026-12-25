// 矩阵加速器的驱动。
#include "accel.h"

// 缓冲最多能当几组用：每组一行占 words 个字，寄存器里只有 8 位
static uint32_t fit(uint32_t depth, uint32_t words)
{
    const uint32_t n = depth / words;
    return n > 255 ? 255 : n;
}

void accel_start(const accel_job_t *job)
{
    const uint32_t depth = ACCEL_SHAPE >> 16;
    ACCEL_X      = (uint32_t)job->x;
    ACCEL_W      = (uint32_t)job->w;
    ACCEL_OUT    = (uint32_t)job->out;
    ACCEL_STRIDE = job->stride;
    ACCEL_K      = job->k;
    ACCEL_M      = job->m;
    ACCEL_P      = job->p;
    ACCEL_SCALE  = job->scale;
    ACCEL_SLOTS  = job->slots ? job->slots : fit(depth, job->k / 4 + 1) | fit(depth, job->k / 4) << 8;
    // 加速器直接读写内存，看不见 D-cache。改过的输入要先写回去；out 的旧内容要作废，不然
    // 以后读到的是旧的，更糟的是改过的旧行被换出来，盖住新结果。fence.i 把两件事一起做了
#ifdef __riscv_zifencei
    __asm__ volatile("fence.i" : : : "memory");
#endif
    ACCEL_CTRL   = (ACCEL_CTRL & 2) | 1 | (job->scale ? 0 : 4);     // IE 保持原样
}

int accel_wait(void)
{
    while (ACCEL_STATUS & ACCEL_BUSY) { }
    const uint32_t s = ACCEL_STATUS;
    ACCEL_STATUS = ACCEL_DONE | ACCEL_ERR;
    __asm__ volatile("" : : : "memory");        // 内存已经变了：编译器手里记着的旧值都不算数
    return s & ACCEL_ERR ? -1 : 0;
}

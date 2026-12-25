// accel.h —— 矩阵加速器的驱动。硬件要带 HAS_ACCEL=1；寄存器的详细说明在 rtl/accel.sv 开头
#pragma once
#include "lib.h"

#define ACCEL_CTRL     REG32(ACCEL_BASE + 0x00)   // 读写 | 第 0 位 GO：写 1 开工；第 1 位 IE：做完就中断；第 2 位 RAW：写 32 位的和
#define ACCEL_STATUS   REG32(ACCEL_BASE + 0x04)   // 写 1 清零 | 第 0 位 BUSY（只读），第 1 位 DONE，第 2 位 ERR
#define ACCEL_X        REG32(ACCEL_BASE + 0x08)   // 读写 | 输入从哪里开始
#define ACCEL_W        REG32(ACCEL_BASE + 0x0c)   // 读写 | 权重从哪里开始
#define ACCEL_OUT      REG32(ACCEL_BASE + 0x10)   // 读写 | 结果写到哪里
#define ACCEL_STRIDE   REG32(ACCEL_BASE + 0x14)   // 读写 | 相邻两个输入的结果隔几个字节
#define ACCEL_K        REG32(ACCEL_BASE + 0x18)   // 读写 | 一行几个数，4 的倍数
#define ACCEL_M        REG32(ACCEL_BASE + 0x1c)   // 读写 | 几行权重
#define ACCEL_P        REG32(ACCEL_BASE + 0x20)   // 读写 | 几个输入
#define ACCEL_SLOTS    REG32(ACCEL_BASE + 0x24)   // 读写 | 缓冲当几组用：第 7:0 位权重，第 15:8 位输入
#define ACCEL_SCALE    REG32(ACCEL_BASE + 0x28)   // 读写 | 第 15:0 位乘数，第 21:16 位右移几位，第 31:24 位零点
#define ACCEL_SHAPE    REG32(ACCEL_BASE + 0x2c)   // 只读 | 第 7:0 位 N，第 31:16 位每条缓冲 RAM 有几个字
#define ACCEL_CYCLES   REG32(ACCEL_BASE + 0x40)   // 只读 | 这件活用了几个周期
#define ACCEL_STEPS    REG32(ACCEL_BASE + 0x44)   // 只读 | 其中几个周期在往阵列里送数
#define ACCEL_STARVED  REG32(ACCEL_BASE + 0x48)   // 只读 | 几个周期在等数据从内存来
#define ACCEL_BLOCKED  REG32(ACCEL_BASE + 0x4c)   // 只读 | 几个周期在等结果离开阵列
#define ACCEL_BUSY     1u
#define ACCEL_DONE     2u
#define ACCEL_ERR      4u

// 一件活：out[j][i] = 偏置[i] + Σ w[i][k] × x[j][k]
typedef struct {
    const int8_t *x;            // 输入：p 行，每行 k 个 int8，紧挨着放
    const void   *w;            // 权重：m 行，每行先是 int32 的偏置，再是 k 个 int8，也紧挨着放
    void         *out;          // 结果：第 j 个输入的从 out + j × stride 开始。对齐到 16 个字节（N = 8、RAW 时 32 个）
    uint32_t      k, m, p, stride;
    uint32_t      scale;        // 怎样变回 int8，见 accel_scale；0 = 不变，写 int32
    uint32_t      slots;        // 缓冲分几组；0 = 放得下几组就几组
} accel_job_t;

static inline uint32_t accel_scale(uint32_t mult, uint32_t shift, int32_t zero)     // out = mult × 和 ÷ 2^shift + zero
{
    return mult | shift << 16 | (uint32_t)zero << 24;
}

void accel_start(const accel_job_t *job);       // 开工，马上返回。做完之前不要碰 x、w、out
int  accel_wait(void);                          // 等到做完；0 = 正常，−1 = 出错

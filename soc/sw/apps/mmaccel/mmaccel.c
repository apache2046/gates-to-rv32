// 还是那个矩阵乘法（matmul、dot4 两个程序算过的），这次交给矩阵加速器。
//   make run-mmaccel                        缓冲放得下几组就放几组
//   make run-mmaccel DEFS=-DSLOTS=0x0101    权重、输入各只放一组：没有双缓冲
//   make run-mmaccel HW="-GACCEL_N=4"       换成 4 × 4 的阵列；HW="-GRAM_LATENCY=20" 换一片远处的内存
#include "accel.h"
#include "dot4.h"

#ifndef M
#define M 8
#endif
#define K 128
#define P 128
#define MACS (M * K * P)
#ifndef SLOTS
#define SLOTS 0
#endif

typedef struct { int32_t bias; int8_t w[K]; } row_t;
static row_t   a[M]     __attribute__((aligned(4)));        // A 的每一行当一行权重，偏置是 0
static int8_t  bt[P][K] __attribute__((aligned(4)));        // B 转置以后，每一行当一个输入
static int32_t c[P][(M + 7) / 8 * 8] __attribute__((aligned(32)));      // 结果 c[j][i]，每行凑成 8 的倍数

__attribute__((noipa)) static int32_t dot(const int8_t *x, const int8_t *y)
{
    const four_t *p = (const four_t *)x, *q = (const four_t *)y;
    accx(0);
    for (int k = 0; k < K / 4; k++)
        dot4a(p[k], q[k]);
    return accx(0);
}

int main(void)
{
    uint32_t x = 1;                                         // 和 matmul 一样的伪随机数
    for (int i = 0; i < M; i++)
        for (int k = 0; k < K; k++)
            x = x * 1103515245 + 12345, a[i].w[k] = (int8_t)(x >> 16);
    for (int j = 0; j < P; j++)
        for (int k = 0; k < K; k++)
            x = x * 1103515245 + 12345, bt[j][k] = (int8_t)(x >> 16);

    const accel_job_t job = {.x = bt[0], .w = a, .out = c, .k = K, .m = M, .p = P, .stride = sizeof c[0], .slots = SLOTS};
    const uint32_t t0 = cycles();
    accel_start(&job);
    const uint32_t t1 = cycles();
    if (accel_wait())
        return 2;
    const uint32_t t2 = cycles();

    const uint32_t n = ACCEL_SHAPE & 255, all = ACCEL_CYCLES, steps = ACCEL_STEPS, starved = ACCEL_STARVED, blocked = ACCEL_BLOCKED;
    const uint32_t rate = MACS * 100ull / all;              // 没有浮点数：放大 100 倍再除
    printf("%u x %u 的阵列，%u 个乘加：开工前的准备 %u 个周期，等它做完 %u 个周期\n", n, n, MACS, t1 - t0, t2 - t1);
    printf("加速器自己的账：%u 个周期 = 送数 %u + 等数据 %u + 等结果送走 %u + 收尾 %u\n",
           all, steps, starved, blocked, all - steps - starved - blocked);
    printf("平均每个周期 %u.%02u 个乘加，满分 %u\n", rate / 100, rate % 100, n * n);
    for (int j = 0; j < P; j++)
        for (int i = 0; i < M; i++)
            if (c[j][i] != dot(a[i].w, bt[j]))
                return 1;                                   // 和处理器自己算的不一样
    return 0;
}

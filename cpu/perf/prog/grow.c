// 一件完整的活：填好两个 N × N 的矩阵，乘起来，再把结果加成一个校验值。
// 乘的那一步有 N³ 次乘法，前后两步只有 N² 次访存。N 越大，乘法占的比例越高。
#include "rt.h"

#ifndef N
#define N 16
#endif

static int a[N][N], b[N][N], c[N][N];

int main(void) {
    rt_start();
    for (int i = 0; i < N; i++)
        for (int j = 0; j < N; j++) a[i][j] = i + 2 * j, b[i][j] = 3 * i - j;
    for (int i = 0; i < N; i++)
        for (int k = 0; k < N; k++) {
            const int t = a[i][k];
            for (int j = 0; j < N; j++) c[i][j] += t * b[k][j];
        }
    uint32_t sum = 0;
    for (int i = 0; i < N; i++)
        for (int j = 0; j < N; j++) sum = (sum << 1 | sum >> 31) ^ (uint32_t)c[i][j];
    rt_stop();
    rt_printf("N = %d，校验值 %08x\n", N, sum);
    return 0;
}

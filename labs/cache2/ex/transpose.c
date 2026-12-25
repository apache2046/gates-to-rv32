// 练习：矩阵转置 b = aᵀ，64 × 64 个 int。
// 数据 cache 是 1 KB、直接映射、每行 16 字节、写 miss 也取进来。
// 现在一行一行地读 a，就得一列一列地写 b，每写一个数都 miss。只改 transpose，让 miss 降到 2400 次以下。
#include "rt.h"

#define N 64
static int a[N][N], b[N][N];

static void transpose(void) {
    for (int i = 0; i < N; i++)
        for (int j = 0; j < N; j++) b[j][i] = a[i][j];
}

int main(void) {
    for (int i = 0; i < N; i++)
        for (int j = 0; j < N; j++) a[i][j] = i * N + j;
    rt_start();
    transpose();
    rt_stop();
    for (int i = 0; i < N; i++)
        for (int j = 0; j < N; j++)
            if (b[j][i] != i * N + j) return 1;
    return 0;
}

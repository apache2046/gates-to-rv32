// 参考答案：矩阵转置 b = aᵀ，64 × 64 个 int。
// 数据 cache 是 1 KB、直接映射、每行 16 字节、写 miss 也取进来。
#include "rt.h"

#define N 64
static int a[N][N], b[N][N];

static void transpose(void) {
    enum { T = 4 };                                     // 4 个 int 正好一行：一小块读 4 行、写 4 行
    for (int ii = 0; ii < N; ii += T)
        for (int jj = 0; jj < N; jj += T)
            for (int i = ii; i < ii + T; i++)
                for (int j = jj; j < jj + T; j++) b[j][i] = a[i][j];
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

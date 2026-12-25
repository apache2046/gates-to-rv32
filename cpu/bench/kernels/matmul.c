// 矩阵乘法 C = A × B。同样的乘法、同样的次数，只有循环的次序不同，D-cache 的 miss 却差很多。
//   ORDER = 0   i j k     最里层顺着 B 的一列往下走，每次跨一整行
//   ORDER = 1   i k j     最里层只顺着行走
//   ORDER = 2   分块      一次只算 T × T 的一小块，三个小块能同时留在 cache 里
#include "rt.h"

#ifndef ORDER
#define ORDER 0
#endif
#ifndef N
#define N 32
#endif
#define T 8

static int a[N][N], b[N][N], c[N][N];

static void multiply(void) {
#if ORDER == 0
    for (int i = 0; i < N; i++)
        for (int j = 0; j < N; j++) {
            int s = 0;
            for (int k = 0; k < N; k++) s += a[i][k] * b[k][j];
            c[i][j] = s;
        }
#elif ORDER == 1
    for (int i = 0; i < N; i++)
        for (int k = 0; k < N; k++) {
            const int t = a[i][k];
            for (int j = 0; j < N; j++) c[i][j] += t * b[k][j];
        }
#else
    for (int ii = 0; ii < N; ii += T)
        for (int kk = 0; kk < N; kk += T)
            for (int jj = 0; jj < N; jj += T)
                for (int i = ii; i < ii + T; i++)
                    for (int k = kk; k < kk + T; k++) {
                        const int t = a[i][k];
                        for (int j = jj; j < jj + T; j++) c[i][j] += t * b[k][j];
                    }
#endif
}

int main(void) {
    for (int i = 0; i < N; i++)
        for (int j = 0; j < N; j++) a[i][j] = i + 2 * j, b[i][j] = 3 * i - j;
    rt_start();
    multiply();
    rt_stop();
    // 每个元素都核对，用公式，不必再乘一遍：
    //   c[i][j] = Σ (i + 2k)(3k - j) = (3 i S1 + 6 S2) - j (N i + 2 S1)，  S1 = Σ k，S2 = Σ k²
    // 同一行里 j 每加 1，答案就减去同一个数
    int s1 = 0, s2 = 0;
    for (int k = 0; k < N; k++) s1 += k, s2 += k * k;
    for (int i = 0; i < N; i++) {
        int want = 3 * i * s1 + 6 * s2;
        const int step = N * i + 2 * s1;
        for (int j = 0; j < N; j++, want -= step)
            if (c[i][j] != want) return 1;
    }
    return 0;
}

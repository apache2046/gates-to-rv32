// 矩阵乘法 C = A × B 的四种写法。A、B 是 8 位有符号数，C 是 32 位。答案一模一样，快慢差好几倍。
//   make run-matmul                               四种都跑，打印每个乘加要几个周期
//   make run-matmul DEFS=-DONLY=3 PLUS=--stats    只跑第 3 种，看周期都花在哪里
#include "lib.h"

#define M 8                             // C[M][P] = A[M][K] × B[K][P]
#define K 128
#define P 128
#define MACS (M * K * P)                // 一共做这么多次“乘一下，加进去”

#ifndef ONLY
#define ONLY 0                          // 0 = 四种都跑
#endif

static int8_t  a[M][K], b[K][P];
static int8_t  bt[P][K];                // B 转置之后的样子：原来的一列，现在是连着的一行
static int32_t c[M][P];

// ── 1. 照着公式写：最里层顺着 B 的一列往下走 ──
__attribute__((noipa)) static void by_column(void)
{
    for (int i = 0; i < M; i++)
        for (int j = 0; j < P; j++) {
            int32_t sum = 0;
            for (int k = 0; k < K; k++)
                sum += a[i][k] * b[k][j];
            c[i][j] = sum;
        }
}

// ── 2. 换一下循环的次序：最里层只顺着行走，代价是每次都要读、写 C ──
__attribute__((noipa)) static void swapped(void)
{
    for (int i = 0; i < M; i++) {
        for (int j = 0; j < P; j++)
            c[i][j] = 0;
        for (int k = 0; k < K; k++)
            for (int j = 0; j < P; j++)
                c[i][j] += a[i][k] * b[k][j];
    }
}

// ── 两个向量的点积。先把 B 转置，矩阵乘法就全是它 ──
__attribute__((noipa)) static int32_t dot(const int8_t *x, const int8_t *y, int n)
{
    int32_t sum = 0;
    for (int k = 0; k < n; k++)
        sum += x[k] * y[k];
    return sum;
}

// 循环展开：一圈做四个，每四个乘加才挪一次指针、跳一次
__attribute__((noipa)) static int32_t dot_x4(const int8_t *x, const int8_t *y, int n)
{
    int32_t sum = 0;
    for (const int8_t *end = x + n; x != end; x += 4, y += 4) {
        sum += x[0] * y[0];
        sum += x[1] * y[1];
        sum += x[2] * y[2];
        sum += x[3] * y[3];
    }
    return sum;
}

// ── 3. 一行对一行 ──
static void by_rows(void)
{
    for (int i = 0; i < M; i++)
        for (int j = 0; j < P; j++)
            c[i][j] = dot(a[i], bt[j], K);
}

// ── 4. 一行对一行，再加上循环展开 ──
static void unrolled(void)
{
    for (int i = 0; i < M; i++)
        for (int j = 0; j < P; j++)
            c[i][j] = dot_x4(a[i], bt[j], K);
}

static uint32_t checksum(void)
{
    uint32_t s = 0;
    for (int i = 0; i < M; i++)
        for (int j = 0; j < P; j++)
            s = s * 31 + (uint32_t)c[i][j];
    return s;
}

int main(void)
{
    static const struct { const char *name; void (*run)(void); } way[] = {
        {"1 顺着 B 的列走  ", by_column},
        {"2 换循环的次序   ", swapped},
        {"3 一行对一行     ", by_rows},
        {"4 一行对一行，展开", unrolled}};

    uint32_t x = 1;                     // 一串固定的伪随机数
    for (int i = 0; i < M; i++)
        for (int k = 0; k < K; k++)
            x = x * 1103515245 + 12345, a[i][k] = (int8_t)(x >> 16);
    for (int j = 0; j < P; j++)
        for (int k = 0; k < K; k++)
            x = x * 1103515245 + 12345, bt[j][k] = b[k][j] = (int8_t)(x >> 16);

    printf("写法                 每个乘加：周期   指令\n");
    uint32_t want = 0;
    for (int w = 0; w < 4; w++) {
        if (ONLY && w + 1 != ONLY)
            continue;
        const uint32_t i0 = instructions(), t0 = cycles();
        way[w].run();
        const uint32_t t = cycles() - t0, n = instructions() - i0, sum = checksum();
        const uint32_t cpm = t * 100ull / MACS, ipm = n * 100ull / MACS;     // 没有浮点数：放大 100 倍再除
        printf("%s %12u.%02u %3u.%02u\n", way[w].name, cpm / 100, cpm % 100, ipm / 100, ipm % 100);
        if (want && sum != want)
            return 1;                   // 四种写法的答案必须相同
        want = sum;
    }
    return 0;
}

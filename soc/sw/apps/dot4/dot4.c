// 同一个矩阵乘法，把最里层换成自定义的点积指令。要在 CUSTOM = 1 的处理器上跑（app.mk 里已经写好）。
//   make run-dot4                               四种写法都跑，打印每个乘加要几个周期
//   make run-dot4 DEFS=-DONLY=4 PLUS=--stats    只跑第 4 种，看周期都花在哪里
#include "lib.h"
#include "dot4.h"

#define M 8                             // C[M][P]：第 i 行、第 j 列是 A 的第 i 行和 B 的第 j 行（已经转置过）的点积
#define K 128
#define P 128
#define MACS (M * K * P)

#ifndef ONLY
#define ONLY 0
#endif

static int8_t  a[M][K]  __attribute__((aligned(4)));     // 要一次读四个，起点就必须是 4 的倍数
static int8_t  bt[P][K] __attribute__((aligned(4)));
static int32_t c[M][P];

// ── 1. 上一节最快的 C 版本，拿来对照 ──
__attribute__((noipa)) static int32_t dot_c(const int8_t *x, const int8_t *y, int n)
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

// ── 2. 四个乘法、三个加法换成一条指令 ──
__attribute__((noipa)) static int32_t dot_insn(const int8_t *x, const int8_t *y, int n)
{
    const four_t *p = (const four_t *)x, *q = (const four_t *)y;
    int32_t sum = 0;
    for (const four_t *end = p + n / 4; p != end; p++, q++)
        sum += dot4(*p, *q);
    return sum;
}

// ── 3. 再展开 4 倍，一圈十六对 ──
__attribute__((noipa)) static int32_t dot_insn_x4(const int8_t *x, const int8_t *y, int n)
{
    const four_t *p = (const four_t *)x, *q = (const four_t *)y;
    int32_t sum = 0;
    for (const four_t *end = p + n / 4; p != end; p += 4, q += 4) {
        sum += dot4(p[0], q[0]);
        sum += dot4(p[1], q[1]);
        sum += dot4(p[2], q[2]);
        sum += dot4(p[3], q[3]);
    }
    return sum;
}

// ── 4. 加到处理器里的累加器上：连 add 也省了 ──
__attribute__((noipa)) static int32_t dot_acc_x4(const int8_t *x, const int8_t *y, int n)
{
    const four_t *p = (const four_t *)x, *q = (const four_t *)y;
    accx(0);                            // 累加器清零
    for (const four_t *end = p + n / 4; p != end; p += 4, q += 4) {
        dot4a(p[0], q[0]);
        dot4a(p[1], q[1]);
        dot4a(p[2], q[2]);
        dot4a(p[3], q[3]);
    }
    return accx(0);                     // 取出来
}

int main(void)
{
    static const struct { const char *name; int32_t (*dot)(const int8_t *, const int8_t *, int); } way[] = {
        {"1 C，展开        ", dot_c},
        {"2 dot4           ", dot_insn},
        {"3 dot4，展开     ", dot_insn_x4},
        {"4 dot4a，展开    ", dot_acc_x4}};

    uint32_t x = 1;                     // 和 matmul 一样的伪随机数
    for (int i = 0; i < M; i++)
        for (int k = 0; k < K; k++)
            x = x * 1103515245 + 12345, a[i][k] = (int8_t)(x >> 16);
    for (int j = 0; j < P; j++)
        for (int k = 0; k < K; k++)
            x = x * 1103515245 + 12345, bt[j][k] = (int8_t)(x >> 16);

    printf("写法                 每个乘加：周期   指令\n");
    uint32_t want = 0;
    for (int w = 0; w < 4; w++) {
        if (ONLY && w + 1 != ONLY)
            continue;
        const uint32_t i0 = instructions(), t0 = cycles();
        for (int i = 0; i < M; i++)
            for (int j = 0; j < P; j++)
                c[i][j] = way[w].dot(a[i], bt[j], K);
        const uint32_t t = cycles() - t0, n = instructions() - i0;
        const uint32_t cpm = t * 100ull / MACS, ipm = n * 100ull / MACS;     // 没有浮点数：放大 100 倍再除
        printf("%s %12u.%02u %3u.%02u\n", way[w].name, cpm / 100, cpm % 100, ipm / 100, ipm % 100);
        uint32_t sum = 0;
        for (int i = 0; i < M; i++)
            for (int j = 0; j < P; j++)
                sum = sum * 31 + (uint32_t)c[i][j];
        if (want && sum != want)
            return 1;                   // 四种写法的答案必须相同
        want = sum;
    }
    return 0;
}

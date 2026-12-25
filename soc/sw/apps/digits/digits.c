// 认 100 个手写数字。同一个网络用四种办法算，答案必须一模一样，比的是周期。
//   make run-digits                         四种都跑
//   make run-digits HW="-GACCEL_N=4"        加速器换成 4 × 4 的阵列
//   make run-digits DEFS=-DBATCH=1          加速器一次只做一张（默认 100 张一起做）
//   make run-digits DEFS=-DSHOW             把前几张图和答案画出来
// 网络：64 个像素 → 32 个隐藏单元 → 10 个分数。权重是 int8，每一行的和是 int32（见 accel/quantize.py）
#include "accel.h"
#include "dot4.h"
#include "../../../accel/data/net.h"

#define P  100                                  // 几张图
#define K1 64                                   // 第一层：每张图 64 个像素，32 个隐藏单元
#define M1 32
#define M2 10                                   // 第二层：32 个隐藏单元，10 个分数
#ifndef BATCH
#define BATCH P                                 // 加速器一次做几张
#endif

typedef struct { int32_t bias; int8_t w[K1]; } row1_t;
typedef struct { int32_t bias; int8_t w[M1]; } row2_t;
extern const row1_t  w1[M1];                    // 这四样在 data.S 里
extern const row2_t  w2[M2];
extern const int8_t  images[P][K1];
extern const uint8_t labels[P];

#define FOR_BURST __attribute__((aligned(32)))  // 加速器写回时一次写一整串，起点要对齐
static int32_t sums[P][M1]   FOR_BURST;         // 第一层的和，还没有舍入
static int8_t  hidden[P][M1] FOR_BURST;         // 舍入以后
static int32_t score[P][16]  FOR_BURST;         // 只用前 10 个；凑成 16 个，是为了每一行都对齐

typedef int32_t (*dot_t)(const int8_t *, const int8_t *, int, int32_t);

__attribute__((noipa)) static int32_t dot_c(const int8_t *x, const int8_t *y, int n, int32_t sum)
{
    for (const int8_t *end = x + n; x != end; x += 4, y += 4) {
        sum += x[0] * y[0];
        sum += x[1] * y[1];
        sum += x[2] * y[2];
        sum += x[3] * y[3];
    }
    return sum;
}

__attribute__((noipa)) static int32_t dot_insn(const int8_t *x, const int8_t *y, int n, int32_t sum)
{
    const four_t *p = (const four_t *)x, *q = (const four_t *)y;
    accx(sum);
    for (const four_t *end = p + n / 4; p != end; p += 4, q += 4) {
        dot4a(p[0], q[0]);
        dot4a(p[1], q[1]);
        dot4a(p[2], q[2]);
        dot4a(p[3], q[3]);
    }
    return accx(0);
}

// int32 → int8：乘 MULT，加半格，右移 SHIFT 位，加零点，饱和。和 rtl/accel_quant.sv 做的一样
static inline int8_t to_int8(int32_t sum)
{
    const int64_t scaled = ((int64_t)sum * HIDDEN_MULT + (1ll << (HIDDEN_SHIFT - 1))) >> HIDDEN_SHIFT;
    const int32_t v = (int32_t)scaled + HIDDEN_ZERO;
    return (int8_t)(v > 127 ? 127 : v < -128 ? -128 : v);
}

static int best(const int32_t *s)               // 第几个分数最高
{
    int top = 0;
    int32_t most = s[0];
    for (int i = 1; i < M2; i++)
        if (s[i] > most)
            most = s[i], top = i;
    return top;
}

static uint32_t spent[4], mark;                 // 四步各用了几个周期：第一层、舍入、第二层、挑最大的
static void lap(int step)                       // 从上次按表到现在的时间，算在这一步头上
{
    const uint32_t now = cycles();
    spent[step] += now - mark;
    mark = cycles();
}

static int on_cpu(dot_t dot)                    // 处理器自己算，一张一张来
{
    int right = 0;
    for (int j = 0; j < P; j++) {
        for (int i = 0; i < M1; i++)
            sums[0][i] = dot(w1[i].w, images[j], K1, w1[i].bias);
        lap(0);
        for (int i = 0; i < M1; i++)
            hidden[0][i] = to_int8(sums[0][i]);
        lap(1);
        for (int i = 0; i < M2; i++)
            score[j][i] = dot(w2[i].w, hidden[0], M1, w2[i].bias);
        lap(2);
        right += best(score[j]) == labels[j];
        lap(3);
    }
    return right;
}

static void run(const accel_job_t *job)
{
    accel_start(job);
    if (accel_wait())
        exit(2);
}

static int on_accel(bool hw_round)              // 加速器算，BATCH 张图一起，一层一层来
{
    int right = 0;
    for (int from = 0; from < P; from += BATCH) {
        accel_job_t first = {.x = images[from], .w = w1, .k = K1, .m = M1, .p = BATCH};
        if (hw_round) {                         // 第一层直接写出 int8
            first.out = hidden[from], first.stride = sizeof hidden[0];
            first.scale = accel_scale(HIDDEN_MULT, HIDDEN_SHIFT, HIDDEN_ZERO);
        } else {                                // 第一层写出 int32，处理器来舍入
            first.out = sums[from], first.stride = sizeof sums[0];
        }
        run(&first);
        lap(0);
        if (!hw_round)
            for (int j = from; j < from + BATCH; j++)
                for (int i = 0; i < M1; i++)
                    hidden[j][i] = to_int8(sums[j][i]);
        lap(1);
        run(&(accel_job_t){.x = hidden[from], .w = w2, .out = score[from], .k = M1, .m = M2, .p = BATCH, .stride = sizeof score[0]});
        lap(2);
        for (int j = from; j < from + BATCH; j++)
            right += best(score[j]) == labels[j];
        lap(3);
    }
    return right;
}

static uint32_t checksum(void)
{
    uint32_t s = 0;
    for (int j = 0; j < P; j++)
        for (int i = 0; i < M2; i++)
            s = s * 31 + (uint32_t)score[j][i];
    return s;
}

int main(void)
{
    static const char *const name[] = {"1 C               ", "2 dot4a           ", "3 阵列，C 舍入    ", "4 阵列，硬件舍入  "};
    uint32_t want = 0;
    printf("每张图的周期         第一层    舍入  第二层  挑最大    合计   认对\n");
    for (int way = 0; way < 4; way++) {
        for (int i = 0; i < 4; i++)
            spent[i] = 0;
        mark = cycles();
        const int right = way == 0 ? on_cpu(dot_c) : way == 1 ? on_cpu(dot_insn) : on_accel(way == 3);
        const uint32_t all = spent[0] + spent[1] + spent[2] + spent[3];
        printf("%s %7u %7u %7u %7u %7u    %d/%d\n", name[way], spent[0] / P, spent[1] / P, spent[2] / P, spent[3] / P, all / P, right, P);
        const uint32_t sum = checksum();
        if (way && sum != want)
            return 1;                           // 四种办法的分数必须完全相同
        want = sum;
    }
#ifdef SHOW
    for (int j = 0; j < 5; j++) {
        for (int y = 0; y < 8; y++) {
            for (int x = 0; x < 8; x++)
                printf("%c%c", " .:-=+*#%@"[images[j][8 * y + x] * 9 / 16], " .:-=+*#%@"[images[j][8 * y + x] * 9 / 16]);
            printf("\n");
        }
        printf("看上去是 %d，其实是 %d\n", best(score[j]), labels[j]);
    }
#endif
    return 0;
}

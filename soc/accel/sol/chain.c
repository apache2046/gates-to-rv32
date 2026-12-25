// 参考答案：用中断把两件活接起来
#include "accel.h"

#define K 32
#define P 16
typedef struct { int32_t bias; int8_t w[K]; } row_t;
static row_t   w1[K], w2[16]                __attribute__((aligned(4)));
static int8_t  x[P][K], hidden[P][K]        __attribute__((aligned(32)));
static int32_t score[P][16]                 __attribute__((aligned(32)));
#define MULT  40000                         // 第一层的和 × 40000 ÷ 2^23，再加零点 0
#define SHIFT 23

static const accel_job_t first  = {.x = x[0], .w = w1, .out = hidden, .k = K, .m = K, .p = P, .stride = K, .scale = MULT | SHIFT << 16};
static const accel_job_t second = {.x = hidden[0], .w = w2, .out = score, .k = K, .m = 16, .p = P, .stride = sizeof score[0]};

static volatile int times;                  // 中断来过几次
static volatile int finished;               // 两件活都做完了

static void on_accel(void)
{
    times++;
    ACCEL_STATUS = ACCEL_DONE;              // 先放下中断线，再开下一件
    if (times == 1)
        accel_start(&second);
    else
        finished = 1;
}

static int right(void)                      // 处理器自己再算一遍，核对结果
{
    for (int j = 0; j < P; j++) {
        int8_t h[K];
        for (int i = 0; i < K; i++) {
            int32_t s = w1[i].bias;
            for (int k = 0; k < K; k++)
                s += w1[i].w[k] * x[j][k];
            const int32_t v = (int32_t)(((int64_t)s * MULT + (1ll << (SHIFT - 1))) >> SHIFT);
            h[i] = (int8_t)(v > 127 ? 127 : v < -128 ? -128 : v);
        }
        for (int i = 0; i < 16; i++) {
            int32_t s = w2[i].bias;
            for (int k = 0; k < K; k++)
                s += w2[i].w[k] * h[k];
            if (score[j][i] != s)
                return 0;
        }
    }
    return 1;
}

int main(void)
{
    uint32_t r = 1;
    for (int i = 0; i < K; i++)
        for (int k = 0; k < K; k++) {
            r = r * 1103515245 + 12345, w1[i].w[k] = (int8_t)(r >> 16);
            if (i < 16)
                r = r * 1103515245 + 12345, w2[i].w[k] = (int8_t)(r >> 16), x[i][k] = (int8_t)(r >> 24);
        }

    irq_handler(IRQ_ACCEL, 1, on_accel);
    ACCEL_CTRL = 2;                         // IE。accel_start 会保留它
    irq_on();
    accel_start(&first);

    int others = 0;                         // 主程序这段时间在做别的事，不去问加速器
    while (!finished && others < 20000)
        others++;
    if (!finished)
        printf("等了很久，finished 还是 0，中断来了 %d 次\n", times);
    else
        printf("中断来了 %d 次，结果%s\n", times, right() ? "对" : "不对");
    return 0;
}

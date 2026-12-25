// 练习 drift：每 10 个节拍采样一次。现在的写法会漂：sample() 自己也要花时间，每一轮都比 10 长一点。
// 要求：第 k 次采样在第 start + 10k 个节拍开始，不多不少。偶尔有一次 sample() 花了 13 个节拍，误了下一次，
// 那就尽快补上，再往后还要回到原来的点子上。
#include "kernel.h"

void sample(void);                              // 检查程序给的，每次花的时间不一样

void sampler(void *arg)                         // 任务函数。start 就是它第一次运行时的 ticks
{
    (void)arg;
    for (;;) {
        sample();
        task_sleep(10);                         // TODO：改掉它
    }
}

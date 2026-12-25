// 练习 drift 的参考答案
#include "kernel.h"

void sample(void);

void sampler(void *arg)
{
    (void)arg;
    for (uint32_t when = ticks;;) {
        sample();
        when += 10;                             // 从上一次约好的时刻算起，和这一次花了多久没有关系
        task_sleep_until(when);
    }
}

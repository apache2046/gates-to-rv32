// CoreMark 的移植层：时间从 mcycle 来，种子用 volatile 变量给，编译器没法提前算好。
#include "coremark.h"
#include "rt.h"

#ifndef CLOCK_HZ
#define CLOCK_HZ 40000000u                       // 把周期数换算成秒用的时钟频率：core_sys 在 ECP5 上跑得到
#endif

#if VALIDATION_RUN
volatile ee_s32 seed1_volatile = 0x3415;
volatile ee_s32 seed2_volatile = 0x3415;
volatile ee_s32 seed3_volatile = 0x66;
#elif PERFORMANCE_RUN
volatile ee_s32 seed1_volatile = 0x0;
volatile ee_s32 seed2_volatile = 0x0;
volatile ee_s32 seed3_volatile = 0x66;
#else
volatile ee_s32 seed1_volatile = 0x8;
volatile ee_s32 seed2_volatile = 0x8;
volatile ee_s32 seed3_volatile = 0x8;
#endif
volatile ee_s32 seed4_volatile = ITERATIONS;
volatile ee_s32 seed5_volatile = 0;

static uint32_t begin, end;
void start_time(void) { rt_start(); begin = rt_cycles(); }
void stop_time(void) { end = rt_cycles(); rt_stop(); }
CORE_TICKS get_time(void) { return end - begin; }
secs_ret time_in_secs(CORE_TICKS ticks) { return ticks / CLOCK_HZ; }

ee_u32 default_num_contexts = 1;
void portable_init(core_portable *p, int *argc, char *argv[]) { (void)argc, (void)argv; p->portable_id = 1; }
void portable_fini(core_portable *p) { p->portable_id = 0; }

// CoreMark 的移植层（只有 port/ 里的两个文件是我们写的；上一层目录是原样的官方源文件，一个字都不能改，
// 否则结果不许叫 CoreMark）。照官方的 barebones_porting.md 填写。
#pragma once
#include <stddef.h>
#include <stdint.h>

#define HAS_FLOAT        0
#define HAS_TIME_H       0
#define USE_CLOCK        0
#define HAS_STDIO        0
#define HAS_PRINTF       0
#define MAIN_HAS_NOARGC  1
#define MAIN_HAS_NORETURN 0
#define SEED_METHOD      SEED_VOLATILE
#define MEM_METHOD       MEM_STATIC
#define MEM_LOCATION     "RAM"
#define MULTITHREAD      1
#define USE_PTHREAD      0
#define USE_FORK         0
#define USE_SOCKET       0
#define COMPILER_VERSION "GCC " __VERSION__
#ifndef COMPILER_FLAGS
#define COMPILER_FLAGS   "?"
#endif

typedef int16_t  ee_s16;
typedef uint16_t ee_u16;
typedef int32_t  ee_s32;
typedef uint8_t  ee_u8;
typedef uint32_t ee_u32;
typedef uintptr_t ee_ptr_int;
typedef size_t   ee_size_t;
typedef double   ee_f32;                         // 用不到浮点，但类型必须存在
#define align_mem(x) (void *)(4 + (((ee_ptr_int)(x) - 1) & ~3))

typedef uint32_t CORETIMETYPE;
typedef uint32_t CORE_TICKS;

typedef struct CORE_PORTABLE_S { ee_u8 portable_id; } core_portable;
extern ee_u32 default_num_contexts;
void portable_init(core_portable *p, int *argc, char *argv[]);
void portable_fini(core_portable *p);

int rt_printf(const char *fmt, ...);
#define ee_printf rt_printf

#if !defined(PROFILE_RUN) && !defined(PERFORMANCE_RUN) && !defined(VALIDATION_RUN)
#define PERFORMANCE_RUN 1
#endif

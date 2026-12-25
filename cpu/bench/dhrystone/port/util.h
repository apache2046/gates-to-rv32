// Dhrystone 的移植层：官方源文件（上一层目录，来自 riscv-tests）要的几样东西。
#pragma once
#include "rt.h"

#define read_csr(name) rt_csr(name)
// setStats(1) 在计时开始时调用，setStats(0) 在结束时调用：正好放我们的记号
#define setStats(on) do { if (on) rt_start(); else rt_stop(); } while (0)
#define debug_printf rt_printf
#define printf       rt_printf

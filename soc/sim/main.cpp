// SoC 的 Verilator 测试台。Verilator 把 soc.sv 翻译成一个 C++ 类 Vsoc，这里的代码负责三件事：
// 翻转时钟、像串口终端那样解码 uart_txd、在程序停机时报告跑了多久。
//
//   ./simsoc +hex=build/hello.hex [+max=N] [+repeat=K]
// +repeat=K：程序停机后复位再跑，一共跑 K 遍（只有第一遍打印串口输出），用来把速度量准
#include "Vsoc.h"
#include "verilated.h"

#include <chrono>
#include <cstdio>
#include <cstdlib>
#include <cstring>

#ifndef CLKS_PER_BIT
#define CLKS_PER_BIT 4          // 要和编译时 -GCLKS_PER_BIT= 给的值一致
#endif

int main(int argc, char** argv) {
    Verilated::commandArgs(argc, argv);         // 把 +hex=… 交给 RTL 里的 $value$plusargs
    unsigned long long max_cycles = 200000000ULL;
    int repeat = 1;
    for (int i = 1; i < argc; i++) {
        if (std::strncmp(argv[i], "+max=", 5) == 0) max_cycles = std::strtoull(argv[i] + 5, nullptr, 10);
        if (std::strncmp(argv[i], "+repeat=", 8) == 0) repeat = std::atoi(argv[i] + 8);
    }

    Vsoc* top = new Vsoc;

    unsigned long long cycles = 0, insns = 0, total = 0;
    bool halted = false;                        // halt 只有一拍：见到了就记住
    int after_halt = 0;

    auto t0 = std::chrono::steady_clock::now();
    for (int run = 0; run < repeat; run++) {
    // 复位两拍
    top->rst = 1;
    for (int i = 0; i < 4; i++) { top->clk = i & 1; top->eval(); }
    top->rst = 0;

    // 串口终端：phase 0 = 等起始位；之后数时钟，在每一位的正中间采样
    int phase = 0, bit = 0;
    unsigned ch = 0;
    cycles = insns = 0;
    halted = false;
    after_halt = 0;

    while (cycles < max_cycles) {
        top->clk = 1; top->eval();              // 上升沿：所有触发器在这里更新
        cycles++;
        insns += top->retired;

        if (phase == 0) {
            if (top->uart_txd == 0) { phase = 1; bit = 0; ch = 0; }
        } else if (++phase == CLKS_PER_BIT + CLKS_PER_BIT / 2 + bit * CLKS_PER_BIT + 1) {
            if (bit < 8) {
                ch |= (unsigned)top->uart_txd << bit;
                bit++;
            } else {                            // 停止位
                if (run == 0) std::putchar((int)ch);
                phase = 0;
            }
        }
        halted = halted || top->halt;
        if (halted && ++after_halt > 12 * CLKS_PER_BIT) break;      // 等串口把最后一个字符发完

        top->clk = 0; top->eval();              // 下降沿
    }
    total += cycles;
    if (!halted) break;
    }
    double secs = std::chrono::duration<double>(std::chrono::steady_clock::now() - t0).count();
    std::fflush(stdout);

    if (!halted) {
        std::printf("\n超时：%llu 个周期后仍未停机\n", cycles);
        return 1;
    }
    std::printf("停机：共 %llu 个周期，%llu 条指令\n", cycles - after_halt + 1, insns);
    if (repeat > 1) std::printf("一共跑了 %d 遍：%llu 个周期，%.2f 秒，每秒 %.1f 百万个周期\n", repeat, total, secs, total / secs / 1e6);
    top->final();
    delete top;
    return 0;
}

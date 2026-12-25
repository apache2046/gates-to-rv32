// 最小的 Verilator 测试台：给时钟、给复位、装程序，把串口线上的高低电平还原成字符。
#include <cstdio>
#include <memory>

#include "Vsoc_top.h"                // Verilator 从 soc_top.sv 翻译出来的 C++ 类
#include "Vsoc_top___024root.h"      // 它的内部信号，装程序要用

int main(int, char** argv) {
    auto top = std::make_unique<Vsoc_top>();
    auto tick = [&] {                                    // 一个时钟周期
        top->clk = 0, top->eval();
        top->clk = 1, top->eval();                       // 上升沿：所有的触发器在这一刻更新
    };

    // 1. 复位几个周期，把程序放进 RAM
    top->rst = 1, top->uart_rx = 1;
    for (int i = 0; i < 5; i++) tick();
    auto& ram = top->rootp->soc_top__DOT__u_ram__DOT__mem;
    FILE* f = std::fopen(argv[1], "rb");
    if (!f || std::fread(&ram[0], 1, sizeof ram, f) == 0) return std::puts("打不开程序"), 2;
    top->rst = 0;

    // 2. 一个周期一个周期地走，直到程序写了关机口；再多走一会儿，等串口把最后几个字发完
    int left = 0, wait = 0, frame = 0;                   // 这一帧还剩几位；离下一次采样几个周期；收到的位
    for (long cycle = 0, stop = 1000000; cycle < stop; cycle++) {
        tick();
        if (top->halt && stop == 1000000) stop = cycle + 3000;
        // 串口：线从 1 变 0，一帧开始。一位 16 个周期，每一位在正中间看一眼
        if (left == 0) {
            if (!top->uart_tx) left = 10, wait = 8;
        } else if (--wait == 0) {
            frame = frame >> 1 | top->uart_tx << 9;
            wait = 16;
            if (--left == 0) std::putchar(frame >> 1 & 255);
        }
    }
    return top->halt ? top->halt_code : 3;
}

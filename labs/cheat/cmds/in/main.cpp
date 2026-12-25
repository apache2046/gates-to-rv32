// 用 C++ 驱动 Verilator 翻译出来的电路：数 25 个周期，看 cnt 停在哪
#include "Vcounter.h"
#include <cstdio>

int main() {
    Vcounter top;                       // 模块变成了一个类，端口是它的成员
    top.clk = 0; top.rst = 1; top.en = 1;
    for (int i = 0; i < 26; i++) {
        top.clk = 1; top.eval();        // 改了输入，要调用 eval() 电路才会动
        top.clk = 0; top.eval();
        top.rst = 0;
    }
    std::printf("cnt = %d\n", top.cnt);
    return top.cnt == 25 % 10 ? 0 : 1;
}

// status_tb.cpp —— 单独查 status_line：把“一秒”缩短成 1000 个周期，走十个多小时，每一秒把 80 列都问一遍。
#include <cstdint>
#include <cstdio>
#include <memory>
#include <random>
#include <string>

#include "Vstatus_line.h"
#include "verilated.h"

int main() {
    VerilatedContext ctx;
    ctx.randReset(2);
    ctx.randSeed(3);
    const std::unique_ptr<Vstatus_line> top(new Vstatus_line(&ctx));
    std::mt19937 rng(7);
    const int HZ = 1000;
    uint64_t c = 0;                                                // 复位以后过了几个周期
    bool caps = false;
    const auto tick = [&] { top->clk = 0, top->eval(), top->clk = 1, top->eval(); };
    const auto look = [&]() -> bool {
        const int s = int(c / HZ % 36000);
        char want[81];
        std::snprintf(want, sizeof want, "  UP %d:%02d:%02d%61s%-7s", s / 3600, s / 60 % 60, s % 60, "", caps ? "CAPS" : "");
        std::string got;
        for (int k = 0; k < 80; k++) {
            top->col = uint8_t(k);
            top->eval();
            got += char(top->ch >= 32 && top->ch < 127 ? top->ch : '?');
        }
        if (got == want) return true;
        std::printf("FAIL  status_line：复位以后 %.3f 秒（一秒 = %d 个周期），Caps Lock %s\n      现在是“%s”\n      应当是“%s”\n", double(c) / HZ, HZ, caps ? "开着" : "关着", got.c_str(), want);
        return false;
    };
    top->rst = 1, top->caps = 0, top->col = 0;
    for (int i = 0; i < 5; i++) tick();
    top->rst = 0;
    for (; c < uint64_t(36010) * HZ; c++) {
        const int at = int(c % HZ);
        if (at == 500 && rng() % 4 == 0) caps = !caps, top->caps = caps;
        // 每一秒看两次：刚过整秒，和下一个整秒之前。差三个周期之内都算准
        if ((at == 3 || at == HZ - 3) && !look()) return 1;
        tick();
    }
    std::printf("PASS  status_line：走了 10 小时零 10 秒，每一秒 80 列都对，Caps Lock 也对\n");
    return 0;
}

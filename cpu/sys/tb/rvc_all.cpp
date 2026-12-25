// rvc_all.cpp —— 压缩指令展开器的穷举测试：16 位编码一共只有 65536 种，
// 一种不漏地和 ISS 的展开器比较。
// 两边是各写各的（rtl/rvc.sv 用电路的写法，iss/rvc.cpp 用软件的写法），同时错在同一处的机会很小。
#include <cstdio>

#include "Vrvc.h"
#include "rv32.h"
#include "verilated.h"

int main() {
    VerilatedContext ctx;
    Vrvc top(&ctx);
    int legal = 0, bad = 0, wrong = 0;
    for (uint32_t c = 0; c < 65536; c++) {
        // 最低两位是 11 的是 32 位指令，不归它管
        if ((c & 3) == 3) continue;
        top.c = c;
        top.eval();
        const uint32_t want = expand_rvc(c);
        const bool same = want ? !top.bad && top.insn == want : bool(top.bad);
        if (want) legal++; else bad++;
        if (same) continue;
        if (wrong++ < 10) {
            std::printf("%04x  ISS：%s", c, want ? disasm(want, 0).c_str() : "不合法");
            std::printf("（%08x）  电路：%s（%08x）\n", want, top.bad ? "不合法"
                        : disasm(top.insn, 0).c_str(), top.insn);
        }
    }
    top.final();
    std::printf("%s  %d 种编码：合法的 %d 种，不合法的 %d 种，对不上的 %d 种\n", wrong ? "FAIL"
                : "PASS", legal + bad, legal, bad, wrong);
    return wrong != 0;
}

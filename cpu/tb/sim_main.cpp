// Verilator 的测试主程序：machine.sv 里的处理器每退休一条指令，就和指令集模拟器（iss/）核对一次。
// 这种做法叫 lock-step：两边同步往前走，第一条不一致的指令当场停下。
//
//   build/v_…/sim [选项] 程序.hex [程序.hex …]
//     --isa 名字  被测的处理器实现了哪些指令（默认 rv32i）
//     --max N    每个程序最多跑多少个周期（默认一千万）
//     --tests    这些是官方指令测试：停机时 gp 必须是 1
//     --quiet    通过的程序不逐个打印，只打印最后的汇总
//     --speed    最后打印每秒跑多少条指令
//     --free     不核对，只跑（用来量仿真本身有多快）；和 --tests 一起用，就只看测试程序自己的结论
//     --final    不逐条核对，只在停机时比较寄存器
//     +lat=3     以 + 开头的参数原样交给 machine.sv
// 全部通过时最后一行是 PASS，退出码是 0。
#include <chrono>
#include <cstdio>
#include <cstdlib>
#include <cstring>
#include <memory>
#include <string>
#include <vector>

#include "Vmachine.h"
#include "lockstep.h"
#include "verilated.h"

struct Options {
    std::string isa = "rv32i";
    uint64_t max_cycles = 10'000'000;
    bool tests = false, quiet = false, speed = false, check = true, final_only = false;
    std::vector<std::string> plus;                       // 交给 machine.sv 的参数
};
struct Total {
    uint64_t insns = 0, cycles = 0, interrupts = 0;
};

static Config config(const std::string& isa) {
#ifdef PLATFORM
    Config cfg = Config::platform();
    cfg.ram_size = 1 << 20;                              // 和 machine.sv 里的 RAM 一样大
#else
    Config cfg = Config::small();
#endif
    if (!cfg.set_isa(isa)) {
        std::printf("FAIL  看不懂的指令集名字 %s\n", isa.c_str());
        std::exit(2);
    }
    return cfg;
}

// 跑一个程序。返回空字符串表示通过，否则是失败的原因
static std::string run(const std::string& hex, const Options& opt, Total& total, Total& mine) {
    std::vector<std::string> text = {"sim", "+hex=" + hex};
    text.insert(text.end(), opt.plus.begin(), opt.plus.end());
    std::vector<const char*> args;
    for (const auto& t : text) args.push_back(t.c_str());
    const auto ctx = std::make_unique<VerilatedContext>();
    ctx->commandArgs(int(args.size()), args.data());
    const auto top = std::make_unique<Vmachine>(ctx.get(), "sys");

    Lockstep iss(config(opt.isa));
    if (!iss.load(hex)) return "装不进模拟器";

    // 复位两个周期
    top->rst = 1;
    for (int i = 0; i < 4; i++) {
        top->clk = i & 1;
        top->eval();
    }
    top->rst = 0;

    uint32_t own[32] = {};                               // 照退休记录重建出来的寄存器，不逐条核对的时候用
    std::string why = "跑满了 " + std::to_string(opt.max_cycles) + " 个周期还没有停机";
    while (mine.cycles < opt.max_cycles) {
        top->clk = 0;                                    // 时钟低：组合逻辑稳定下来，这个周期的退休记录已经在端口上
        top->eval();
        mine.cycles++;
        Retire got;
        if (unpack(top->ret.data(), got)) {
            mine.insns++;
            if (got.rd) own[got.rd & 31] = got.rd_data;
            if (opt.check && !iss.check(got)) {          // 不一致：check() 已经把两边的记录打印到 stderr
                why = "第 " + std::to_string(mine.insns) + " 条指令和模拟器不一致";
                break;
            }
        }
        if (top->illegal) {
            why = "处理器报告非法指令";
            break;
        }
        if (top->halt || top->finished) {
            const uint32_t gp = opt.check ? iss.hart.x[3] : own[3];
            if (top->finished && top->exit_code) why = "程序交出的代码是 " + std::to_string(top->exit_code);
            else if (opt.tests && gp != 1) why = "第 " + std::to_string(gp >> 1) + " 小项不对";
            else why.clear();
            if (why.empty() && opt.final_only) {
                while (!iss.hart.halted && iss.hart.count < opt.max_cycles) iss.hart.step();
                iss.quiet = true;
                if (!iss.finish(own)) why = "停机时的寄存器和模拟器不一致";
            }
            break;
        }
        top->clk = 1;                                    // 上升沿：状态更新
        top->eval();
    }
    mine.interrupts = iss.interrupts;
    total.insns += mine.insns;
    total.cycles += mine.cycles;
    total.interrupts += mine.interrupts;
    top->final();
    return why;
}

int main(int argc, char** argv) {
    Options opt;
    std::vector<std::string> programs;
    for (int i = 1; i < argc; i++) {
        const std::string a = argv[i];
        if (a == "--isa" && i + 1 < argc) opt.isa = argv[++i];
        else if (a == "--max" && i + 1 < argc) opt.max_cycles = std::strtoull(argv[++i], nullptr, 0);
        else if (a == "--tests") opt.tests = true;
        else if (a == "--quiet") opt.quiet = true;
        else if (a == "--speed") opt.speed = true;
        else if (a == "--free") opt.check = false;
        else if (a == "--final") opt.check = false, opt.final_only = true;
        else if (a[0] == '+') opt.plus.push_back(a);
        else programs.push_back(a);
    }

    Total total;
    size_t failed = 0;
    const auto start = std::chrono::steady_clock::now();
    for (const auto& hex : programs) {
        const size_t slash = hex.rfind('/') + 1;         // 没有斜杠时 npos + 1 = 0
        const std::string name = hex.substr(slash, hex.rfind('.') - slash);
        Total mine;
        const std::string why = run(hex, opt, total, mine);
        std::fflush(stdout);
        if (!why.empty()) {
            std::fflush(stderr);
            std::printf("FAIL  %s：%s\n", name.c_str(), why.c_str());
            failed++;
        } else if (!opt.quiet) {
            std::printf("PASS  %s：%llu 条指令%s，%llu 个周期，CPI = %.2f\n", name.c_str(), (unsigned long long)mine.insns,
                        opt.check ? "逐条一致" : "", (unsigned long long)mine.cycles, double(mine.cycles) / double(mine.insns));
        }
    }
    const double secs = std::chrono::duration<double>(std::chrono::steady_clock::now() - start).count();

    if (opt.speed)
        std::printf("每秒 %.2f 百万条指令、%.2f 百万个周期\n", double(total.insns) / secs / 1e6, double(total.cycles) / secs / 1e6);
    if (failed) {
        std::printf("FAIL  %zu 个程序里有 %zu 个没有通过\n", programs.size(), failed);
        return 1;
    }
    if (programs.size() > 1) {
        std::printf("PASS  %zu 个程序全部通过：%llu 条指令，%llu 个周期，CPI = %.2f", programs.size(), (unsigned long long)total.insns,
                    (unsigned long long)total.cycles, double(total.cycles) / double(total.insns));
        if (total.interrupts) std::printf("，中断 %llu 次", (unsigned long long)total.interrupts);
        std::printf("\n");
    }
    return 0;
}

// Verilator 的测试主程序，给一个周期最多退休一条指令的几颗小核用（单周期、多周期、五级流水、带 trap 的五级流水）。
// 和 cpu/tb/sim_main.cpp 做同样的事：每退休一条指令，就和指令集模拟器核对一次。多出来的有三样：
//   · 认得 cpu/bench 的两个记号（slti x0, x0, 1 和 slti x0, x0, 2），只统计两个记号之间的部分；
//   · 直接读 ELF 文件；
//   · 每个没有退休指令的周期记一个原因，最后打印账本，或者打印一行 JSON。
//
//   sim [选项] 程序.elf …
//     --isa 名字   被测的处理器实现了哪些指令（默认 rv32i）
//     --multi      多周期的处理器：没有退休的周期都是“这条指令还没走完”
//     --max N      每个程序最多跑多少个周期（默认一亿）
//     --json       每个程序打印一行 JSON
//     +lat=3       以 + 开头的参数原样交给 machine.sv
#include <cstdio>
#include <cstdlib>
#include <cstring>
#include <memory>
#include <string>
#include <vector>

#include "Vmachine.h"
#include "lockstep.h"
#include "verilated.h"

static const uint32_t MARK_START = 0x00102013, MARK_STOP = 0x00202013;

struct Count {
    uint64_t insns = 0, cycles = 0;
    uint64_t redirect = 0, use = 0, steps = 0;           // 丢掉的周期：改了方向；等取数的结果；多周期的核一步一步地走
    uint64_t branches = 0, taken = 0;
};
struct Options {
    std::string isa = "rv32i", work = ".";
    uint64_t max_cycles = 100'000'000;
    bool json = false, multi = false;
    std::vector<std::string> plus;
};

static std::string stem(const std::string& path) {
    const size_t slash = path.rfind('/') + 1;            // 没有斜杠时 npos + 1 = 0
    return path.substr(slash, path.rfind('.') - slash);
}

// machine.sv 只会读每行一个字的十六进制文件：让模拟器先装好 ELF，再把它的内存写成那种文件
static std::string as_hex(const std::string& path, const Lockstep& iss, const Options& opt) {
    const std::string out = opt.work + "/" + stem(path) + ".hex";
    size_t words = iss.bus.ram.size() / 4;
    const auto word = [&](size_t i) { uint32_t w; std::memcpy(&w, &iss.bus.ram[4 * i], 4); return w; };
    while (words > 1 && word(words - 1) == 0) words--;
    FILE* f = std::fopen(out.c_str(), "w");
    if (!f) return "";
    for (size_t i = 0; i < words; i++) std::fprintf(f, "%08x\n", word(i));
    std::fclose(f);
    return out;
}

// 跑一个程序。返回空字符串表示通过，否则是失败的原因
static std::string run(const std::string& path, const Options& opt, Count& c) {
    Config cfg = Config::platform();
    cfg.ram_size = 1 << 20;                              // 和 machine.sv 里的内存一样大
    if (!cfg.set_isa(opt.isa)) return "看不懂的指令集名字 " + opt.isa;
    Lockstep iss(cfg);
    if (!iss.load(path)) return "装不进模拟器";

    std::vector<std::string> text = {"sim", "+hex=" + as_hex(path, iss, opt)};
    text.insert(text.end(), opt.plus.begin(), opt.plus.end());
    std::vector<const char*> args;
    for (const auto& t : text) args.push_back(t.c_str());
    const auto ctx = std::make_unique<VerilatedContext>();
    ctx->commandArgs(int(args.size()), args.data());
    const auto top = std::make_unique<Vmachine>(ctx.get(), "sys");

    top->rst = 1;                                        // 复位两个周期
    for (int i = 0; i < 4; i++) {
        top->clk = i & 1;
        top->eval();
    }
    top->rst = 0;

    std::string why = "跑满了 " + std::to_string(opt.max_cycles) + " 个周期还没有停机";
    uint64_t order = 0, idle = 0;                        // idle：上一条退休以后，空过了几个周期
    bool counting = true;
    Retire last;
    for (uint64_t now = 0; now < opt.max_cycles; now++) {
        top->clk = 0;                                    // 时钟低：组合逻辑稳定下来，这个周期的退休记录已经在端口上
        top->eval();
        c.cycles += counting;
        Retire got;
        if (unpack(top->ret.data(), got)) {
            order++;
            if (!iss.check(got)) {                       // 不一致：check() 已经把两边的记录打印到 stderr
                why = "第 " + std::to_string(order) + " 条指令和模拟器不一致";
                break;
            }
            if (counting) {                              // 空过的周期记在谁头上：前一条改了方向，还是等数
                c.insns++;
                const bool turned = last.next_pc != last.pc + 4;
                const uint64_t lost = turned && !opt.multi ? std::min<uint64_t>(idle, 2) : 0;
                c.redirect += lost;
                (opt.multi ? c.steps : c.use) += idle - lost;
                if ((got.insn & 0x7f) == 0x63) c.branches++, c.taken += got.next_pc != got.pc + 4;
            }
            idle = 0;
            last = got;
            if (got.insn == MARK_START) c = Count{}, counting = true;
            if (got.insn == MARK_STOP) counting = false;
        } else {
            idle++;
        }
        if (top->illegal) {
            why = "处理器报告非法指令";
            break;
        }
        if (top->halt || top->finished) {
            why = top->finished && top->exit_code ? "程序交出的代码是 " + std::to_string(top->exit_code) : "";
            break;
        }
        top->clk = 1;                                    // 上升沿：状态更新
        top->eval();
    }
    top->final();
    return why;
}

int main(int argc, char** argv) {
    Options opt;
    std::vector<std::string> programs;
    if (const char* slash = std::strrchr(argv[0], '/')) opt.work.assign(argv[0], size_t(slash - argv[0]));
    for (int i = 1; i < argc; i++) {
        const std::string a = argv[i];
        if (a == "--isa" && i + 1 < argc) opt.isa = argv[++i];
        else if (a == "--max" && i + 1 < argc) opt.max_cycles = std::strtoull(argv[++i], nullptr, 0);
        else if (a == "--json") opt.json = true;
        else if (a == "--multi") opt.multi = true;
        else if (a[0] == '+') opt.plus.push_back(a);
        else programs.push_back(a);
    }
    size_t failed = 0;
    for (const auto& path : programs) {
        Count c;
        const std::string why = run(path, opt, c);
        std::fflush(stdout);
        const unsigned long long n = c.insns, t = c.cycles;
        if (why.empty() && n + c.redirect + c.use + c.steps != t) {
            std::printf("FAIL  %s：账不平，%llu 条指令加上丢掉的周期，不等于 %llu 个周期\n", stem(path).c_str(), n, t);
            failed++;
        } else if (!why.empty()) {
            std::printf("FAIL  %s：%s\n", stem(path).c_str(), why.c_str());
            failed++;
        } else if (opt.json) {
            std::printf("{\"name\":\"%s\",\"insns\":%llu,\"cycles\":%llu,\"redirect\":%llu,\"use\":%llu,\"steps\":%llu,\"branches\":%llu,\"taken\":%llu}\n",
                        stem(path).c_str(), n, t, (unsigned long long)c.redirect, (unsigned long long)c.use, (unsigned long long)c.steps,
                        (unsigned long long)c.branches, (unsigned long long)c.taken);
        } else {
            std::printf("PASS  %s：%llu 条指令逐条一致，%llu 个周期，CPI = %.3f\n", stem(path).c_str(), n, t, double(t) / double(n));
        }
    }
    return failed ? 1 : 0;
}

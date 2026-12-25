// Verilator 的测试主程序，给一个周期能退休两条指令的处理器用。做的事和 cpu/tb/sim_main.cpp 一样：
// 处理器每退休一条指令，就和指令集模拟器（iss/）核对一次。一个周期退休两条，就按程序的次序核对两次。
//
//   build/v_…/sim [选项] 程序.hex 或 程序.elf [更多程序 …]
//     --isa 名字   被测的处理器实现了哪些指令（默认 rv32im_zicsr_zicntr）
//     --max N      每个程序最多跑多少个周期（默认一亿）
//     --tests      这些是官方指令测试：停机时 gp 必须是 1
//     --quiet      通过的程序不逐个打印，只打印最后的汇总
//     --why        打印每个程序的账本：每个空着的槽是因为什么
//     --json       每个程序打印一行 JSON（给画图的脚本用）
//     --speed      最后打印每秒跑多少条指令
//     --free       不核对，只跑
//     --hex 文件   程序是 ELF 时，把换成的十六进制文件留在这里（平时用完就删）
//     +miss=30     以 + 开头的参数原样交给 machine.sv
// 程序里有 cpu/bench 的两个记号（slti x0, x0, 1 和 slti x0, x0, 2）时，只统计两个记号之间的部分。
#include <unistd.h>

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

// 和 dual_types.sv 里 why_t 的次序一致；11 以后留给乱序的核
static const int WHYS = 16;
static const char* const WHY[WHYS][2] = {
    {"ok", "没有空"}, {"refill", "改了方向，新指令还在路上"}, {"fetch", "队列里的指令不够"}, {"late", "等取数、乘法的结果"},
    {"hold", "除法没算完，或存储器没应答"}, {"alone", "CSR 一类，必须单独走"}, {"raw", "第二条要用第一条的结果"}, {"mem", "两条都要访存"},
    {"ctrl", "两条都可能改方向"}, {"muldiv", "两条都要乘除"}, {"single", "关掉了双发射"}, {"rob", "ROB 满了"}, {"rs", "reservation station 满了"},
    {"lsq", "load / store 队列满了"}, {"drain", "等前面的全部提交"}, {"other", "其他"}};
static const uint32_t MARK_START = 0x00102013, MARK_STOP = 0x00202013;

struct Options {
    std::string isa = "rv32im_zicsr_zicntr", work = ".", hex;
    uint64_t max_cycles = 100'000'000;
    bool tests = false, quiet = false, speed = false, check = true, why = false, json = false;
    std::vector<std::string> plus;
};
struct Count {
    uint64_t insns = 0, cycles = 0, interrupts = 0;
    uint64_t counted = 0, why[WHYS] = {}, squashed = 0, branches = 0, wrong = 0;
    void add(const Count& c) {
        insns += c.insns, cycles += c.cycles, interrupts += c.interrupts, counted += c.counted;
        squashed += c.squashed, branches += c.branches, wrong += c.wrong;
        for (int i = 0; i < WHYS; i++) why[i] += c.why[i];
    }
};

static Config config(const std::string& isa) {
#ifdef PLATFORM
    Config cfg = Config::platform();
    cfg.ram_size = 1 << 20;                              // 和 machine.sv 里的内存一样大
#else
    Config cfg = Config::small();
#endif
    if (!cfg.set_isa(isa)) {
        std::printf("FAIL  看不懂的指令集名字 %s\n", isa.c_str());
        std::exit(2);
    }
    return cfg;
}

static std::string stem(const std::string& path) {
    const size_t slash = path.rfind('/') + 1;            // 没有斜杠时 npos + 1 = 0
    return path.substr(slash, path.rfind('.') - slash);
}

// machine.sv 只会读每行一个字的十六进制文件。给的是 ELF 时，让模拟器先装好，再把它的内存写成那种文件。
// 文件名里有进程号：几个仿真同时跑同名的程序，不会一个还在读，另一个已经把它清空重写。跑完就删
struct HexFile {
    std::string path;
    bool temporary = false;
    HexFile(const std::string& program, const Lockstep& iss, const Options& opt) : path(program) {
        if (program.size() < 4 || program.compare(program.size() - 4, 4, ".elf") != 0) return;
        temporary = opt.hex.empty();
        path = temporary ? opt.work + "/" + stem(program) + "." + std::to_string(getpid()) + ".hex" : opt.hex;
        size_t words = iss.bus.ram.size() / 4;
        const auto word = [&](size_t i) { uint32_t w; std::memcpy(&w, &iss.bus.ram[4 * i], 4); return w; };
        while (words > 1 && word(words - 1) == 0) words--;
        if (FILE* f = std::fopen(path.c_str(), "w")) {
            for (size_t i = 0; i < words; i++) std::fprintf(f, "%08x\n", word(i));
            std::fclose(f);
        }
    }
    ~HexFile() { if (temporary) std::remove(path.c_str()); }
    HexFile(const HexFile&) = delete;
    HexFile& operator=(const HexFile&) = delete;
};

// 跑一个程序。返回空字符串表示通过，否则是失败的原因
static std::string run(const std::string& path, const Options& opt, Count& c) {
    Lockstep iss(config(opt.isa));
    if (!iss.load(path)) return "装不进模拟器";

    const HexFile hex(path, iss, opt);                   // 仿真结束以前它都得在
    std::vector<std::string> text = {"sim", "+hex=" + hex.path};
    text.insert(text.end(), opt.plus.begin(), opt.plus.end());
    std::vector<const char*> args;
    for (const auto& t : text) args.push_back(t.c_str());
    const auto ctx = std::make_unique<VerilatedContext>();
    ctx->commandArgs(int(args.size()), args.data());
    ctx->fatalOnError(false);
    const auto top = std::make_unique<Vmachine>(ctx.get(), "sys");

    top->rst = 1;                                        // 复位两个周期
    for (int i = 0; i < 4; i++) {
        top->clk = i & 1;
        top->eval();
    }
    top->rst = 0;

    std::string why = "跑满了 " + std::to_string(opt.max_cycles) + " 个周期还没有停机";
    uint64_t now = 0, order = 0;                         // 真正的周期数和指令数，不管记号
    bool done = false, counting = true;
    while (!done && now < opt.max_cycles) {
        top->clk = 0;                                    // 时钟低：组合逻辑稳定下来，这个周期的退休记录已经在端口上
        top->eval();
        now++;

        // 这个周期的账：{count, why0, why1, squashed, cf, wrong}，从低位往高位拆
        if (counting) {
            const uint32_t p = top->perf;
            c.cycles++;
            if (p >> 13 & 1) {
                c.counted++;
                c.why[p >> 9 & 15]++;
                c.why[p >> 5 & 15]++;
                c.squashed += p >> 2 & 7;
                c.branches += p >> 1 & 1;
                c.wrong += p & 1;
            }
        }

        for (int k = 0; k < 2 && !done; k++) {           // 先老后新
            Retire got;
            if (!unpack(k ? top->ret1.data() : top->ret0.data(), got)) continue;
            c.insns += counting;
            order++;
            if (opt.check && !iss.check(got)) {          // 不一致：check() 已经把两边的记录打印到 stderr
                why = "第 " + std::to_string(order) + " 条指令和模拟器不一致（第 " + std::to_string(now) + " 个周期）";
                done = true;
            } else if (k ? top->finish1 : top->finish0 || top->halt) {
                const uint32_t gp = iss.hart.x[3];
                if (top->exit_code && !top->halt) why = "程序交出的代码是 " + std::to_string(top->exit_code);
                else if (opt.tests && opt.check && gp != 1) why = "第 " + std::to_string(gp >> 1) + " 小项不对";
                else why.clear();
                done = true;
            } else if (got.insn == MARK_START) {
                c = Count{};
                counting = true;
            } else if (got.insn == MARK_STOP) {
                counting = false;
            }
        }
        if (ctx->gotFinish() && !done) {                 // machine.sv 自己发现了错误
            why = "测试台报告了错误";
            done = true;
        }
        if (done) break;
        top->clk = 1;                                    // 上升沿：状态更新
        top->eval();
    }
    c.interrupts = iss.interrupts;
    top->final();
    return why;
}

static void print_why(const std::string& name, const Count& c) {
    std::printf("%s：%llu 条指令，%llu 个周期，IPC = %.2f。%llu 个周期 × 2 = %llu 个槽：\n", name.c_str(), (unsigned long long)c.insns,
                (unsigned long long)c.cycles, double(c.insns) / double(c.cycles), (unsigned long long)c.counted, (unsigned long long)(2 * c.counted));
    std::printf("  %6.1f %%  %8llu  装了指令", 50.0 * double(c.why[0]) / double(c.counted), (unsigned long long)c.why[0]);
    if (c.squashed) std::printf("，其中 %llu 条后来作废", (unsigned long long)c.squashed);
    std::printf("\n");
    for (int i = 1; i < WHYS; i++)
        if (c.why[i])
            std::printf("  %6.1f %%  %8llu  空：%s\n", 50.0 * double(c.why[i]) / double(c.counted), (unsigned long long)c.why[i], WHY[i][1]);
    if (c.branches)
        std::printf("  分支和跳转 %llu 条，猜错 %llu 条（%.1f %%）\n", (unsigned long long)c.branches, (unsigned long long)c.wrong,
                    100.0 * double(c.wrong) / double(c.branches));
}

static void print_json(const std::string& name, const Count& c) {
    std::printf("{\"name\":\"%s\",\"insns\":%llu,\"cycles\":%llu,\"counted\":%llu,\"squashed\":%llu,\"branches\":%llu,\"wrong\":%llu", name.c_str(),
                (unsigned long long)c.insns, (unsigned long long)c.cycles, (unsigned long long)c.counted, (unsigned long long)c.squashed,
                (unsigned long long)c.branches, (unsigned long long)c.wrong);
    for (int i = 0; i < WHYS; i++) std::printf(",\"%s\":%llu", WHY[i][0], (unsigned long long)c.why[i]);
    std::printf("}\n");
}

int main(int argc, char** argv) {
    Options opt;
    std::vector<std::string> programs;
    if (const char* slash = std::strrchr(argv[0], '/')) opt.work.assign(argv[0], size_t(slash - argv[0]));
    for (int i = 1; i < argc; i++) {
        const std::string a = argv[i];
        if (a == "--isa" && i + 1 < argc) opt.isa = argv[++i];
        else if (a == "--max" && i + 1 < argc) opt.max_cycles = std::strtoull(argv[++i], nullptr, 0);
        else if (a == "--hex" && i + 1 < argc) opt.hex = argv[++i];
        else if (a == "--tests") opt.tests = true;
        else if (a == "--quiet") opt.quiet = true;
        else if (a == "--speed") opt.speed = true;
        else if (a == "--free") opt.check = false;
        else if (a == "--why") opt.why = true;
        else if (a == "--json") opt.json = opt.quiet = true;
        else if (a[0] == '+') opt.plus.push_back(a);
        else programs.push_back(a);
    }

    Count total;
    size_t failed = 0;
    const auto start = std::chrono::steady_clock::now();
    for (const auto& path : programs) {
        const std::string name = stem(path);
        Count mine;
        const std::string why = run(path, opt, mine);
        total.add(mine);
        std::fflush(stdout);
        if (!why.empty()) {
            std::fflush(stderr);
            std::printf("FAIL  %s：%s\n", name.c_str(), why.c_str());
            failed++;
            continue;
        }
        // 账要平：每个槽不是装了指令，就是有一个空着的原因；装过的指令不是退休，就是作废（差的几条还在路上）
        uint64_t slots = 0;
        for (const uint64_t w : mine.why) slots += w;
        const int64_t flying = int64_t(mine.why[0]) - int64_t(mine.squashed) - int64_t(mine.insns);
        if (slots != 2 * mine.counted || flying < -64 || flying > 64) {
            std::printf("FAIL  %s：账不平，%llu 个周期却有 %llu 个槽，装过的指令有 %lld 条下落不明\n", name.c_str(),
                        (unsigned long long)mine.counted, (unsigned long long)slots, (long long)flying);
            failed++;
        } else if (opt.json) {
            print_json(name, mine);
        } else if (opt.why) {
            print_why(name, mine);
        } else if (!opt.quiet) {
            std::printf("PASS  %s：%llu 条指令%s，%llu 个周期，IPC = %.2f\n", name.c_str(), (unsigned long long)mine.insns,
                        opt.check ? "逐条一致" : "", (unsigned long long)mine.cycles, double(mine.insns) / double(mine.cycles));
        }
    }
    const double secs = std::chrono::duration<double>(std::chrono::steady_clock::now() - start).count();

    if (opt.speed)
        std::printf("每秒 %.2f 百万条指令、%.2f 百万个周期\n", double(total.insns) / secs / 1e6, double(total.cycles) / secs / 1e6);
    if (failed) {
        std::printf("FAIL  %zu 个程序里有 %zu 个没有通过\n", programs.size(), failed);
        return 1;
    }
    if (programs.size() > 1 && !opt.json) {
        std::printf("PASS  %zu 个程序全部通过：%llu 条指令，%llu 个周期，IPC = %.2f", programs.size(), (unsigned long long)total.insns,
                    (unsigned long long)total.cycles, double(total.insns) / double(total.cycles));
        if (total.interrupts) std::printf("，中断 %llu 次", (unsigned long long)total.interrupts);
        std::printf("\n");
    }
    return 0;
}

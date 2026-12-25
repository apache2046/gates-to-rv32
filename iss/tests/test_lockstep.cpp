// test_lockstep.cpp —— Lockstep 类的测试，也是它的用法示例。    用法：test_lockstep small|platform 程序.hex …
//
// 这里没有 RTL，“处理器”由另一个自由运行的 Hart 扮演：它有自己的设备和时钟，中断何时来、时间读出多少，都和
// 负责核对的模拟器无关，正像真的处理器那样。
//   1. 每个程序从头到尾对照一遍，必须全部一致
//   2. 退休记录的每个字段都改错几次，必须当场被抓住，报告里点名的就是这个字段
//   3. 处理器少交一条、多交一条、在中断关着时响应中断、停机时寄存器不对：都必须被抓住
// test_lockstep speed 程序.hex：量核对一条指令要多少时间
// test_lockstep follow 程序.hex 退休记录.txt：跟着一份文本格式的退休记录走一遍，比较每一行（tools/rv_crosscheck.py 用）
// test_lockstep long 文件 起始地址 N：从这个地址开始，逐条核对 N 条指令（tools/tests 里用它核对启动 Linux 的过程）
#include <algorithm>
#include <cstdio>
#include <cstdlib>
#include <ctime>
#include <fstream>
#include <functional>

#include "lockstep.h"

namespace {
int checks = 0, failures = 0;

bool expect(bool ok, const std::string& what) {
    checks++;
    if (!ok) failures++, std::printf("FAIL  %s\n", what.c_str());
    return ok;
}

// 扮演处理器的模拟器。它的时钟比较快：每条指令 3 个周期，mtime 每条指令加 2
struct FakeCpu {
    Bus bus;
    Hart hart;
    FakeCpu(const Config& cfg, const std::string& path) : bus(cfg), hart(cfg, bus) {
        std::string error;
        if (!bus.load_file(path, cfg.ram_base, hart.pc, error)) std::printf("FAIL  %s\n",
            error.c_str()), std::exit(1);
    }
    bool done() const { return bus.finished || hart.halted; }
    Retire clock() {
        const Retire r = hart.step();
        hart.mcycle += 2;
        bus.mtime++;
        if (hart.waiting && !(bus.mip & hart.mie)) bus.mtime = std::max(bus.mtime, bus.mtimecmp);
        bus.update_irq();
        return r;
    }
};

// 改动一条记录，order 是它前面有几条；返回 false 表示不交这一条
using Tamper = std::function<bool(uint64_t order, Retire& r)>;

// 对照着跑一个程序，返回第一处不一致之前有几条，没有不一致就是 -1；报告或汇总放进 message
int64_t run(const Config& cfg, const std::string& path, std::string& message,
            const Tamper& tamper = nullptr) {
    FakeCpu cpu(cfg, path);
    Lockstep ls(cfg);
    ls.quiet = true;
    int64_t at = ls.load(path) ? -1 : 0;
    for (int64_t order = 0; at < 0 && !cpu.done() && order < 2000000; order++) {
        Retire got = cpu.clock();
        if (tamper && !tamper(uint64_t(order), got)) continue;
        if (!ls.check(got)) at = order;
    }
    if (at < 0 && !ls.finish(cpu.hart.x)) at = int64_t(cpu.hart.count);
    message = ls.message;
    return at;
}

struct Field { const char* name; uint32_t Retire::*value; bool (*used)(const Retire&); };
const Field FIELDS[] = {
    {"pc", &Retire::pc, [](const Retire&) { return true; }},
    {"insn", &Retire::insn,
     [](const Retire& r) { return !(r.trap && r.cause == EXC_FETCH_FAULT); }},
    {"next_pc", &Retire::next_pc, [](const Retire&) { return true; }},
    {"rs1", &Retire::rs1, [](const Retire& r) { return r.rs1 && !r.trap; }},
    {"rs1_data", &Retire::rs1_data, [](const Retire& r) { return r.rs1 && !r.trap; }},
    {"rs2", &Retire::rs2, [](const Retire& r) { return r.rs2 && !r.trap; }},
    {"rs2_data", &Retire::rs2_data, [](const Retire& r) { return r.rs2 && !r.trap; }},
    {"rd", &Retire::rd, [](const Retire& r) { return r.rd != 0; }},
    // 从设备、计数器读出的值听处理器的，改了也不算错；所以这两个字段只挑算术指令和读 RAM 的指令
    {"rd_data", &Retire::rd_data,
     [](const Retire& r) { return r.rd && (r.insn & 0x7f) == OP_IMM; }},
    {"mem_rdata", &Retire::mem_rdata,
     [](const Retire& r) { return r.mem_rmask && r.mem_addr >= 0x80000000; }},
    {"mem_addr", &Retire::mem_addr,
     [](const Retire& r) { return (r.mem_rmask | r.mem_wmask) != 0; }},
    {"mem_rmask", &Retire::mem_rmask, [](const Retire& r) { return r.mem_rmask != 0; }},
    {"mem_wmask", &Retire::mem_wmask, [](const Retire& r) { return r.mem_wmask != 0; }},
    {"mem_wdata", &Retire::mem_wdata, [](const Retire& r) { return r.mem_wmask != 0; }},
    {"trap", &Retire::trap, [](const Retire& r) { return r.trap != 0; }},
    {"trap", &Retire::trap, [](const Retire& r) { return !r.trap; }},
    {"cause", &Retire::cause, [](const Retire& r) { return r.trap && !r.intr; }},
    // 中断编号错了：报告说“没有打开的中断”
    {"", &Retire::cause, [](const Retire& r) { return r.intr != 0; }},
    {"", &Retire::intr, [](const Retire& r) { return r.intr != 0; }},          // 忘了说这是中断：报告说 pc 不一致
    {"", &Retire::intr, [](const Retire& r) { return !r.intr && !r.trap; }},   // 凭空多出一个中断
};

void tampering(const Config& cfg, const std::string& path) {
    std::string message;
    for (const Field& f : FIELDS) {
        std::vector<uint64_t> places;                                // 哪些指令用到了这个字段
        run(cfg, path, message, [&](uint64_t order, Retire& r) {
            if (f.used(r)) places.push_back(order);
            return true;
        });
        if (!expect(!places.empty(), path + " 里没有指令用到字段 " + f.name)) continue;
        for (const uint64_t where
             : {places[0], places[places.size() / 3], places[places.size() / 2], places.back()}) {
            const bool flag = f.value == &Retire::trap || f.value == &Retire::intr;
            const int64_t at = run(cfg, path, message, [&](uint64_t order, Retire& r) {
                if (order == where) r.*f.value ^= flag ? 1 : 1u << order % 4;
                return true;
            });
            const std::string head = message.substr(0, message.find('\n')),
                nth = "第 " + std::to_string(where + 1) + " 条", place = " 在" + nth;
            expect(at == int64_t(where), std::string("字段 ") + f.name + place + "改错了，却到第 "
                   + std::to_string(at + 1) + " 条才发现");
            // 报告里的指令从 1 数起：标题、出错的这一条、它前面的一条
            const auto line = [&](const char* start, unsigned long long number) {
                char text[60];
                std::snprintf(text, sizeof text, "\n    %s%6llu  ", start, number);
                return message.find(text) != std::string::npos;
            };
            expect(head.find("：" + nth + "指令，") != std::string::npos && line("模拟器  ", where + 1)
                   && line("处理器  ", where + 1) && (where == 0 || line("", where)),
                   "报告里的编号不对，应当是" + nth + "：\n" + message);
            expect(!*f.name || head.find(std::string("，") + f.name + "（") != std::string::npos,
                   f.name + place + "改错了，报告却说：" + head);
        }
    }
}

void other_mistakes(const Config& cfg, const std::string& path) {
    std::string message;
    expect(run(cfg, path, message, [](uint64_t order, Retire&) { return order != 100; }) == 101,
           "少交一条记录，没有当场发现");
    Retire last;
    expect(run(cfg, path, message, [&](uint64_t order, Retire& r) {
        std::swap(last, r);                                          // 第 101 条交的是第 100 条的记录
        if (order != 101) r = last;
        return true;
    }) == 101, "同一条交了两次，没有当场发现");

    // 在中断关着的时候响应中断：记录本身完全自洽，只有模拟器知道不该进去
    FakeCpu cpu(cfg, path);
    Lockstep ls(cfg);
    ls.quiet = true;
    ls.load(path);
    while (cpu.hart.mtvec == 0 || cpu.hart.mie == 0
           || (cpu.hart.mstatus & MSTATUS_MIE)) expect(ls.check(cpu.clock()), "这里还没有出错");
    Retire fake;
    fake.pc = cpu.hart.mtvec & ~3u, fake.intr = 1, fake.cause = INTERRUPT | IRQ_SOFT;
    expect(!ls.check(fake) && ls.message.find("中断关着") != std::string::npos, "中断关着时响应中断，没有被发现");
}

void wrong_registers(const Config& cfg, const std::string& path) {
    for (const uint32_t flip : {0u, 1u}) {
        FakeCpu cpu(cfg, path);
        Lockstep ls(cfg);
        ls.quiet = true;
        ls.load(path);
        while (!cpu.done()) ls.check(cpu.clock());
        cpu.hart.x[3] ^= flip;
        expect(ls.finish(cpu.hart.x) == !flip, flip ? "停机时 gp 不对，没有被发现" : "停机时寄存器都对，却报错了");
    }
}

double seconds(const std::string& path, uint64_t n, bool check) {    // 跑 n 条指令占用处理器几秒，带不带核对；三次里最快的
    double best = 1e9;
    for (int i = 0; i < 3; i++) {
        const Config cfg = Config::platform();
        FakeCpu cpu(cfg, path);
        Lockstep ls(cfg);
        ls.load(path);
        const std::clock_t t0 = std::clock();
        while (cpu.hart.count < n && !cpu.done()) {
            const Retire got = cpu.clock();
            if (check) ls.check(got);
        }
        best = std::min(best, double(std::clock() - t0) / CLOCKS_PER_SEC);
    }
    return best;
}

int follow(const std::string& path, const std::string& lines) {      // 中断和设备的读数听文件的，其余自己算
    Config cfg = Config::platform();
    cfg.ram_size = 1 << 20;
    FakeCpu cpu(cfg, path);
    std::ifstream f(lines);
    uint64_t n = 0;
    for (std::string got; std::getline(f, got); n++) {
        Retire seen;
        const size_t at = got.find(" I");
        const uint32_t irq = at == std::string::npos ? 0
            : uint32_t(std::strtoul(&got[at + 2], nullptr, 16));
        std::sscanf(got.c_str(), "%*x %*x x%*u %x", &seen.rd_data);
        seen.mem_rdata = seen.rd_data;
        const std::string want = retire_line(cpu.hart.step(&seen, irq));
        if (got == want) continue;
        std::printf("FAIL  第 %llu 条不同\n  iss   %s\n  文件  %s\n", (unsigned long long)n + 1,
                    want.c_str(), got.c_str());
        return 1;
    }
    std::printf("PASS  %llu 条\n", (unsigned long long)n);
    return n == 0;
}

int long_run(const std::string& path, uint32_t start, uint64_t n) {
    Config cfg = Config::platform();
    cfg.reset_pc = start;
    FakeCpu cpu(cfg, path);
    Lockstep ls(cfg);
    if (!ls.load(path)) return 1;
    while (cpu.hart.count < n && !cpu.done())
        if (!ls.check(cpu.clock())) return 1;
    return !ls.finish(cpu.hart.x);
}
}  // namespace

int main(int argc, char** argv) {
    if (argc < 3) return std::fprintf(stderr, "用法：test_lockstep small|platform|speed 程序.hex …\n"),
        2;
    if (std::string(argv[1]) == "follow" && argc == 4) return follow(argv[2], argv[3]);
    if (std::string(argv[1]) == "long" && argc == 5)
        return long_run(argv[2], uint32_t(std::strtoul(argv[3], nullptr, 0)),
                        std::strtoull(argv[4], nullptr, 0));
    if (std::string(argv[1]) == "speed") {
        const uint64_t n = 20000000;
        const double alone = seconds(argv[2], n, false), both = seconds(argv[2], n, true);
        std::printf("逐条对照：核对一条指令 %.0f 纳秒（两千万条里量出来的）\n", (both - alone) / double(n) * 1e9);
        return 0;
    }
    const Config cfg = std::string(argv[1]) == "small" ? Config::small() : Config::platform();
    std::string message;
    for (int i = 2; i < argc; i++) {
        const std::string path = argv[i];
        expect(run(cfg, path, message) == -1, path + "\n" + message);
        if (path.find("irq_clint") == std::string::npos) continue;   // 这个程序里什么都有：读写、异常、中断
        tampering(cfg, path);
        other_mistakes(cfg, path);
        wrong_registers(cfg, path);
        std::printf("%s", message.c_str());
    }
    std::printf("%s  逐条对照类（%s）：%d 个程序，%d 项检查，%d 项不对\n", failures ? "FAIL" : "PASS", argv[1],
                argc - 2, checks, failures);
    return failures != 0;
}

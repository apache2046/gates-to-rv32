// sim.cpp —— 所有处理器共用的测试台。被测的模块总叫 dut（adapters/ 里的某一个），端口都一样。
//
// 它给处理器两个存储器口（取指、访存），并且每退休一条指令就和 ISS 核对一次（lock-step）。
// 处理器只要交出五样：这个周期有没有指令退休、pc、机器码、写了哪个寄存器、写进去什么。
// 下一条的地址从后一条记录里看；读写存储器的部分不听处理器说，直接看总线上真正发生过的访问。
//
//   build/<核>/sim [选项] 程序.hex|程序.elf …
//     --lat N      存储器的 latency：请求被收下之后第 N 个周期给应答，默认 1（同步 RAM 的样子）
//                  0 是理想存储器：给出地址，当个周期就读到（只有我们自己的几颗教学核要用它）
//     --jitter S   每次的 latency 在 1 – 8 之间随机，而且随机不肯收请求；S 是种子
//     --max N      每个程序最多跑多少个周期，默认两亿
//     --quiet      只打印最后的汇总
//     --json       每个程序打印一行 JSON
//     --trace      打印每条退休的指令，和它在第几个周期退休
//     --bus        打印总线上每一次被收下的请求
//     --vcd 文件   写波形；--from、--to 限定周期范围
//     --isa 名字   程序和 ISS 用的指令集，默认是编译时定下的那个
//     --free       不和 ISS 核对，只听程序自己的结论（gp 是不是 1）
//     --any-gp     跑随机程序用：结束时 gp 可以是任何数，对不对只看逐条核对
// 地址：RAM 从 0 开始，1 MiB；0x1000_0000 是串口；0x0200_BFF8 是时间（一个周期加 1）。
// 程序执行到 ebreak 就结束，gp = 1 表示通过（官方指令测试的约定，cpu/others/runtime 里的 C 程序也照做）。
#include <cstdio>
#include <cstdlib>
#include <cstring>
#include <deque>
#include <memory>
#include <string>
#include <vector>

#include "Vdut.h"
#include "lockstep.h"
#include "verilated.h"
#include "verilated_vcd_c.h"

#ifndef ISA
#define ISA "rv32i"
#endif
#ifndef LATE_WDATA
#define LATE_WDATA 0                             // 1：写数据比地址晚一个周期给（AHB 就是这样）
#endif

#ifndef FENCE_READS
#define FENCE_READS 0                            // 1：这颗核执行 fence 时，会在访存口上多读一次（SERV）
#endif

#ifndef RAM_BASE
#define RAM_BASE 0u                              // RAM 和第一条指令在哪里
#endif
#ifndef CACHED
#define CACHED 0                                 // 1：带 D-cache，访存口上看不到每一条访存指令
#endif

struct Options {
    std::string isa = ISA, vcd;
    int lat = 1;
    uint64_t max = 200'000'000, from = 0, to = ~0ull;
    uint32_t jitter = 0;
    bool quiet = false, json = false, trace = false, show_uart = false, free = false, show_bus = false, any_gp = false;
};

// ── 存储器的一个口。请求在被收下的那个时钟沿读写 RAM，应答在 lat 个周期之后，次序不变 ──
struct Port {
    struct Reply { uint64_t due; uint32_t data; };
    std::deque<Reply> replies;
    uint64_t last_due = 0;
    void push(uint64_t due, uint32_t data) {
        if (due <= last_due) due = last_due + 1;
        last_due = due;
        replies.push_back({due, data});
    }
    bool ready(uint64_t now) const { return !replies.empty() && replies.front().due <= now; }
};
struct Access { bool write; uint32_t addr, be, data; };       // 访存口上发生过的一次访问

struct Result {
    uint64_t insns = 0, cycles = 0;              // 整个程序
    uint64_t region_insns = 0, region_cycles = 0;               // 两个记号之间
    uint64_t fetches = 0, region_fetches = 0;    // 取指口上收下了几次请求
    uint64_t fence_reads = 0;                    // 有几条 fence 也读了一次存储器
    std::string why;                             // 空的表示通过
};

static Config config(const Options& opt) {
    Config cfg = Config::small();
    cfg.ram_size = 1 << 20;
    cfg.ram_base = cfg.reset_pc = RAM_BASE;
    cfg.devices = {{Device::UART, 0x10000000, 0x100}, {Device::CLINT, 0x02000000, 0x10000}};
    if (!cfg.set_isa(opt.isa)) {
        std::printf("FAIL  看不懂的指令集名字 %s\n", opt.isa.c_str());
        std::exit(2);
    }
    return cfg;
}

static uint32_t rng_state = 1;
static uint32_t rnd(uint32_t n) {                // 0 – n-1
    rng_state ^= rng_state << 13, rng_state ^= rng_state >> 17, rng_state ^= rng_state << 5;
    return uint32_t(uint64_t(rng_state) * n >> 32);
}

static uint32_t mask_of(uint32_t bytes) { return bytes == 4 ? ~0u : (1u << 8 * bytes) - 1; }

class Machine {
public:
    Machine(const Options& o, const std::string& file) : opt(o), ls(config(o)), bus(config(o)) {
        ctx = std::make_unique<VerilatedContext>();
        ctx->randReset(2);                       // 没有复位的触发器，开始时是随机数：靠运气的核会露馅
        ctx->randSeed(1);
        ctx->traceEverOn(!opt.vcd.empty());
        top = std::make_unique<Vdut>(ctx.get());
        std::string error;
        uint32_t entry = 0;
        if (!ls.load(file) || !bus.load_file(file, RAM_BASE, entry, error)) r.why = "装不进程序 " + error;
        ls.check_sources = false;                // 不问处理器读到了什么：读错了，结果就会错
        rng_state = opt.jitter * 2654435761u + 1;
    }

    Result run() {
        if (!r.why.empty()) return r;
        if (!opt.vcd.empty()) {
            vcd = std::make_unique<VerilatedVcdC>();
            top->trace(vcd.get(), 99);
            vcd->open(opt.vcd.c_str());
        }
        top->rst = 1;
        for (int i = 0; i < 8; i++) cycle();     // 有的核用异步复位，有的用同步复位：给足几个周期
        top->rst = 0;
        now = 0, i_port = d_port = Port(), late_write = false;
        uint64_t quiet_since = 0;
        while (!done && r.why.empty()) {
            const uint64_t before = r.insns;
            cycle();
            r.cycles++;
            if (r.insns != before) quiet_since = r.cycles;
            else if (r.cycles - quiet_since > 20'000) r.why = "两万个周期没有指令退休，停住了";
            else if (r.cycles >= opt.max) r.why = "跑满了 " + std::to_string(opt.max) + " 个周期";
        }
        if (vcd) vcd->close();
        top->final();
        return r;
    }

private:
    const Options& opt;
    Lockstep ls;                                 // 标准答案：自己有一份 RAM
    Bus bus;                                     // 处理器用的 RAM 和串口
    std::unique_ptr<VerilatedContext> ctx;
    std::unique_ptr<Vdut> top;
    std::unique_ptr<VerilatedVcdC> vcd;
    Result r;
    uint64_t now = 0, half = 0;
    Port i_port, d_port;
    bool late_write = false, done = false;
    std::deque<Access> log;                      // 还没有和指令对上的访存
    Retire held;                                 // 上一条退休的指令，等后一条来告诉它 next_pc
    bool have_held = false, started = false, counting = false;
    uint32_t own[32] = {};                       // 照退休记录重建的寄存器
    uint64_t region_from = 0;

    uint32_t fetch_word(uint32_t addr) {
        addr &= ~3u;
        // Ibex 复位后从 boot_addr + 0x80 开始取指，这个地址落在 RAM 外面：在那里放一条 jal，跳回 0
        if (addr == 0xffffff80) return 0x0800006f;
        uint32_t v = 0;
        if (bus.in_ram(addr, 4)) std::memcpy(&v, bus.at(addr), 4);
        return v;
    }
    uint32_t load_word(uint32_t addr) {
        if (bus.in_ram(addr & ~3u, 4)) return fetch_word(addr);
        bus.mtime = r.cycles;
        // 总线上只有整字的地址。串口只有一个寄存器会被读：LSR，在 +5
        const uint32_t at = (addr & ~3u) == 0x10000004 ? 0x10000005 : addr & ~3u;
        const Device* const d = bus.device(at);
        return d ? bus.read(*d, at) << 8 * (at & 3) : 0;
    }
    void store_word(uint32_t addr, uint32_t be, uint32_t data) {
        addr &= ~3u;
        for (int i = 0; i < 4; i++) {
            if (!(be >> i & 1)) continue;
            if (bus.in_ram(addr + i, 1)) *bus.at(addr + i) = uint8_t(data >> 8 * i);
            else if (addr + i == 0x10000000 && opt.show_uart) std::fputc(int(data & 255), stderr);
        }
    }

    // 一个时钟周期。前半（clk = 0）里组合逻辑稳定下来，后半开始时是时钟沿
    void cycle() {
        const bool shaky = opt.jitter != 0;
        top->clk = 0;
        top->i_gnt = !shaky || rnd(4) != 0;
        top->d_gnt = !shaky || rnd(4) != 0;
        top->i_rvalid = i_port.ready(now);
        top->i_rdata = top->i_rvalid ? i_port.replies.front().data : 0xdeadbeef;
        top->d_rvalid = d_port.ready(now);
        top->d_rdata = top->d_rvalid ? d_port.replies.front().data : 0xdeadbeef;
        top->eval();
        if (opt.lat == 0) {                      // 理想存储器：数据跟着地址走。取指 → 访存，最多绕三圈
            for (int i = 0; i < 3; i++) {
                top->i_rdata = fetch_word(top->i_addr);
                if (top->d_req && !top->d_we) top->d_rdata = load_word(top->d_addr);
                top->i_rvalid = top->i_req, top->d_rvalid = top->d_req;
                top->eval();
            }
        }
        if (vcd && r.cycles >= opt.from && r.cycles <= opt.to) vcd->dump(half);
        half += 5;

        if (!top->rst) {
            if (i_port.ready(now)) i_port.replies.pop_front();
            if (d_port.ready(now)) d_port.replies.pop_front();
            if (late_write) {                    // 上个周期收下的写，这个周期才给出数据
                log.back().data = top->d_wdata;
                store_word(log.back().addr, log.back().be, top->d_wdata);
                late_write = false;
            }
            if (top->i_req && top->i_gnt) {
                r.fetches++;
                if (opt.show_bus) std::printf("%8llu  取指 %08x\n", (unsigned long long)r.cycles, top->i_addr);
                if (counting) r.region_fetches++;
                if (opt.lat) i_port.push(now + delay(), fetch_word(top->i_addr));
            }
            if (top->d_req && top->d_gnt) {
                Access a{bool(top->d_we), top->d_addr, top->d_be, top->d_wdata};
                if (opt.show_bus) std::printf("%8llu  %s %08x\n", (unsigned long long)r.cycles, a.write ? "写  " : "读  ", a.addr);
                if (!a.write) a.data = opt.lat ? load_word(a.addr) : top->d_rdata;
                else if (LATE_WDATA) late_write = true;
                else store_word(a.addr, a.be, a.data);
                log.push_back(a);
                if (opt.lat) d_port.push(now + delay(), a.write ? 0 : a.data);
            }
            if (top->ret_valid) retire();
        }
        top->clk = 1;
        top->eval();
        if (vcd && r.cycles >= opt.from && r.cycles <= opt.to) vcd->dump(half);
        half += 5;
        now++;
    }
    uint64_t delay() { return opt.jitter ? 1 + rnd(8) : uint64_t(opt.lat); }

    // 处理器说：这个周期有一条指令退休
    void retire() {
        Retire got;
        got.pc = top->ret_pc;
        got.insn = (top->ret_insn & 3) == 3 ? uint32_t(top->ret_insn) : top->ret_insn & 0xffff;
        got.rd = top->ret_rd;
        got.rd_data = got.rd ? uint32_t(top->ret_rd_data) : 0;
        if (!started && got.pc != RAM_BASE) return;               // Ibex 的第一条 jal 在程序外面，不算
        started = true;
        if (have_held) {
            held.next_pc = got.pc;
            at = held_at;
            if (!settle(held)) return;
        }
        r.insns++;
        if (counting) r.region_insns++;
        own[got.rd & 31] = got.rd_data;
        if (got.insn == 0x00102013) counting = true, region_from = r.cycles;          // slti x0, x0, 1
        if (got.insn == 0x00202013 && counting) {                                    // slti x0, x0, 2
            counting = false;
            r.region_insns--;                    // 记号自己不算
            r.region_cycles += r.cycles - region_from;
        }
        held = got, have_held = true, at = held_at = r.cycles;
        if (got.insn == 0x00100073) {            // ebreak：程序结束
            got.rd = got.rd_data = 0;
            if (settle(got)) finish();
        }
    }

    void show(const Retire& got) {
        if (opt.trace) std::printf("%8llu  %s\n", (unsigned long long)at, trace_text(ls.hart.count + 1, got).c_str());
    }
    uint64_t at = 0, held_at = 0;                // 正在核对的那条指令是哪个周期退休的（要等下一条来了才核对）

    // 补上访存的部分，交给 ISS 核对
    bool settle(Retire& got) {
        if (opt.free) return show(got), true;
        const uint32_t insn = (got.insn & 3) == 3 ? got.insn : expand_rvc(got.insn);
        const uint32_t op = insn & 0x7f;
        if (FENCE_READS && op == OP_MISC_MEM) {
            if (log.empty() || log.front().write) return fail(got, "以为这颗核执行 fence 时会多读一次，可是没有");
            log.pop_front();
            r.fence_reads++;
        }
        if (op == OP_LOAD || op == OP_STORE) {
            const uint32_t bytes = 1u << (insn >> 12 & 3), base = ls.hart.x[insn >> 15 & 31];
            const uint32_t ea = base + (op == OP_LOAD ? imm_i(insn) : imm_s(insn)), low = ea & 3;
            if (CACHED) {                        // 读到的值从写回的寄存器里看；写进去的值，等以后读它的指令来检验
                got.mem_addr = ea;
                if (op == OP_LOAD) got.mem_rmask = (1u << bytes) - 1;
                else got.mem_wmask = (1u << bytes) - 1;
                got.mem_wdata = op == OP_STORE ? ls.hart.x[insn >> 20 & 31] & mask_of(bytes) : 0;
                got.mem_rdata = op == OP_LOAD ? got.rd_data & mask_of(bytes) : 0;
                if (op == OP_LOAD && got.rd == 0)                       // 读进 x0：没有留下痕迹，没有什么可以比
                    for (uint32_t i = 0; i < bytes; i++) got.mem_rdata |= uint32_t(ls.bus.ram[(ea - RAM_BASE + i) % ls.bus.ram.size()]) << 8 * i;
                log.clear();
                show(got);
                if (ls.check(got)) return true;
                r.why = "第 " + std::to_string(ls.hart.count) + " 条指令和模拟器不一致";
                return false;
            }
            if (log.empty()) return fail(got, "执行了一条访存指令，可是访存口上没有对应的请求");
            const Access a = log.front();
            log.pop_front();
            if (a.write != (op == OP_STORE)) return fail(got, "访存口上读写的方向不对");
            if ((a.addr ^ ea) & ~3u) return fail(got, "访存口上的地址不对");
            got.mem_addr = ea;
            if (a.write) {
                if (a.be != ((1u << bytes) - 1) << low) return fail(got, "写存储器时，字节使能不对");
                got.mem_wmask = (1u << bytes) - 1;
                got.mem_wdata = a.data >> 8 * low & mask_of(bytes);
            } else {
                got.mem_rmask = (1u << bytes) - 1;
                got.mem_rdata = a.data >> 8 * low & mask_of(bytes);
            }
        }
        show(got);
        if (ls.check(got)) return true;
        r.why = "第 " + std::to_string(ls.hart.count) + " 条指令和模拟器不一致";
        return false;
    }
    bool fail(const Retire& got, const char* why) {
        std::fprintf(stderr, "\n第 %llu 个周期，%s\n  %s\n", (unsigned long long)at, why,
                     trace_text(ls.hart.count + 1, got).c_str());
        r.why = why;
        return false;
    }

    void finish() {
        done = true;
        if (opt.free) {
            if (own[3] != 1) r.why = "程序自己说第 " + std::to_string(own[3] >> 1) + " 小项不对";
        } else if (ls.hart.x[3] != 1 && !opt.any_gp) r.why = "程序自己说第 " + std::to_string(ls.hart.x[3] >> 1) + " 小项不对";
        else if (CACHED) return;                 // 改过的行还留在 D-cache 里，RAM 不能比
        else if (!log.empty()) {                 // 随机程序的 ebreak 后面跟着数据，流水线的核会把它们也当成指令发出去几条
            if (!opt.any_gp) r.why = "访存口上多出来 " + std::to_string(log.size()) + " 次没有指令认领的访问";
        }
        else if (std::memcmp(bus.ram.data(), ls.bus.ram.data(), bus.cfg.ram_size)) r.why = "结束时 RAM 的内容和模拟器不一致";
    }
};

int main(int argc, char** argv) {
    Options opt;
    std::vector<std::string> files;
    for (int i = 1; i < argc; i++) {
        const std::string a = argv[i];
        const auto value = [&] { return i + 1 < argc ? std::string(argv[++i]) : std::string(); };
        if (a == "--lat") opt.lat = std::atoi(value().c_str());
        else if (a == "--jitter") opt.jitter = uint32_t(std::atoi(value().c_str()));
        else if (a == "--max") opt.max = std::strtoull(value().c_str(), nullptr, 0);
        else if (a == "--from") opt.from = std::strtoull(value().c_str(), nullptr, 0);
        else if (a == "--to") opt.to = std::strtoull(value().c_str(), nullptr, 0);
        else if (a == "--isa") opt.isa = value();
        else if (a == "--vcd") opt.vcd = value();
        else if (a == "--quiet") opt.quiet = true;
        else if (a == "--json") opt.json = true;
        else if (a == "--trace") opt.trace = true;
        else if (a == "--uart") opt.show_uart = true;
        else if (a == "--free") opt.free = true;
        else if (a == "--bus") opt.show_bus = true;
        else if (a == "--any-gp") opt.any_gp = true;
        else files.push_back(a);
    }
    uint64_t insns = 0, cycles = 0;
    size_t failed = 0;
    for (const auto& file : files) {
        const size_t slash = file.rfind('/') + 1;
        const std::string name = file.substr(slash, file.rfind('.') - slash);
        const Result r = Machine(opt, file).run();
        std::fflush(stderr);
        insns += r.insns, cycles += r.cycles;
        failed += !r.why.empty();
        if (opt.json) {
            std::printf("{\"name\": \"%s\", \"ok\": %s, \"insns\": %llu, \"cycles\": %llu, \"region_insns\": %llu, "
                        "\"region_cycles\": %llu, \"fetches\": %llu, \"region_fetches\": %llu}\n",
                        name.c_str(), r.why.empty() ? "true" : "false", (unsigned long long)r.insns, (unsigned long long)r.cycles,
                        (unsigned long long)r.region_insns, (unsigned long long)r.region_cycles, (unsigned long long)r.fetches,
                        (unsigned long long)r.region_fetches);
        }
        if (!r.why.empty()) {
            std::printf("FAIL  %s：%s\n", name.c_str(), r.why.c_str());
        } else if (!opt.quiet && !opt.json) {
            if (r.fence_reads) std::printf("      %s：%llu 条 fence 各多读了一次存储器\n", name.c_str(), (unsigned long long)r.fence_reads);
            const bool region = r.region_cycles != 0;
            const uint64_t n = region ? r.region_insns : r.insns, c = region ? r.region_cycles : r.cycles;
            std::printf("PASS  %s：%s %llu 条指令，%llu 个周期，CPI = %.2f\n", name.c_str(), region ? "两个记号之间" : "共",
                        (unsigned long long)n, (unsigned long long)c, double(c) / double(n));
        }
        std::fflush(stdout);
    }
    if (failed) {
        std::printf("FAIL  %zu 个程序里有 %zu 个没有通过\n", files.size(), failed);
        return 1;
    }
    if (files.size() > 1 && !opt.json)
        std::printf("PASS  %zu 个程序逐条一致：%llu 条指令，%llu 个周期\n", files.size(), (unsigned long long)insns, (unsigned long long)cycles);
    return 0;
}

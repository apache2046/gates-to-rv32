// sim_sys.cpp —— core_sys 的 Verilator 测试台。每退休一条指令，ISS 也执行一条，两边逐个字段比较
// （iss/lockstep.h）。ISS 听处理器的那几件事、总线、性能计数器，由测试台另外核对。
//
//   sim 程序.elf|.hex …          依次运行程序，直到它们写关机口
//   sim --random N --seed S      运行 N 个随机程序（tb/randprog.h），种子从 S 开始
//   sim --debug N --seed S       同上，途中随机停下、单步、读写寄存器和存储器、下断点
//       --every-kind             这两种都可以加：程序换成定向的一组，每种 32 位指令都跨在两个字上
//       --no-irq                 不要随机中断
// 存储器
//   --lat L | A-B                两个总线口的 latency：周期数，可以是范围
//   --ilat、--dlat               两个口分开设
//   --busy P  --gap P            反压、应答之间有空档的概率，0 – 1；随机程序默认每个随机挑一组
//   --ram 大小                   例如 1M、64M
//   --pc 地址                    复位地址，要和编译时的 RESET_PC 相同（默认就是它）
//   --time-div N                 每 N 个周期 mtime 加 1
// 观察
//   --perf                       结束时打印周期都花在哪
//   --json 文件                  同样的数字，写成 JSON
//   --trace                      每条指令打印一行
//   --vcd 文件 [--from N --to M] 写波形（编译时要带 TRACE）
//   --max N                      最多跑 N 个周期
//   --quiet                      只在出错时说话
//   --script 文件                照剧本操作串口，写法和 iss --script 相同：
//                                “< 文字” 等它出现，“> 文字” 敲进去
// 退出码：0 全部通过，1 有错，2 用法不对。
#include <algorithm>
#include <cstdio>
#include <cstdlib>
#include <ctime>
#include <fstream>
#include <memory>
#include <string>

#ifndef CUSTOM
#define CUSTOM 0                                 // 1：核有自定义指令（参数 CUSTOM）
#endif
#if CUSTOM
#include CUSTOM_MODEL                            // 它们在 ISS 里的样子：custom_model.h
#endif

#include "Vcore_sys.h"
#include "lockstep.h"
#include "randprog.h"
#include "verilated.h"
#ifdef TRACE
#include "verilated_vcd_c.h"
#endif
#ifdef COVER
#include "Vcore_sys___024root.h"
#endif

#ifndef ISA
#define ISA "rv32imacu_zicsr_zifencei_zicntr"
#endif
#ifndef RESET_PC
#define RESET_PC 0x80000000u                     // 和处理器的参数相同
#endif
#ifndef WRITEBACK
#define WRITEBACK 1                              // D-cache 是写回的
#endif
#ifndef POSTED_WRITES
// 1：store 不等应答（写穿 + 写缓冲），坏地址的写没法精确报错
#define POSTED_WRITES 0
#endif

namespace {
const char* const WHY[] = {"前端", "取指", "猜错", "序列化", "等操作数", "乘除", "D-cache",
                           "设备与总线"};
const char* const WHY_KEY[] = {"front", "fetch", "branch", "serial", "use", "muldiv", "data",
                               "bus"};

struct Perf {                                    // sys_pkg::perf_t，从最低位往上数
    uint64_t cycles = 0, retire = 0, why[8] = {}, branch = 0, branch_wrong = 0, jump = 0,
        jump_wrong = 0, ret = 0, ret_wrong = 0;
    uint64_t ic_access = 0, ic_miss = 0, dc_access = 0, dc_miss = 0, dc_writeback = 0;
    void add(uint32_t p) {
        cycles++;
        dc_writeback += p & 1, dc_miss += p >> 1 & 1, dc_access += p >> 2 & 1,
            ic_miss += p >> 3 & 1, ic_access += p >> 4 & 1;
        ret_wrong += p >> 5 & 1, ret += p >> 6 & 1, jump_wrong += p >> 7 & 1, jump += p >> 8 & 1;
        branch_wrong += p >> 9 & 1, branch += p >> 10 & 1;
        if (p >> 14 & 1) why[p >> 11 & 7]++;
        retire += p >> 15 & 1;
    }
};

// iss 的 unpack() 一位一位地取，跑 Linux 时太慢。这里按 32 位字移位，结果相同（第一次运行时核对，
// 见 Machine::retire）
bool unpack_fast(const uint32_t* w, Retire& r) {
    int at = 0;
    const auto take = [&](int width) {
        const int i = at >> 5, s = at & 31;
        at += width;
        const uint64_t two = s + width > 32 ? uint64_t(w[i + 1]) << 32 | w[i] : w[i];
        return uint32_t(two >> s & ((1ull << width) - 1));
    };
    r.cause = take(32), r.intr = take(1), r.trap = take(1), r.mem_wdata = take(32),
        r.mem_rdata = take(32), r.mem_wmask = take(4);
    r.mem_rmask = take(4), r.mem_addr = take(32), r.rd_data = take(32), r.rd = take(5),
        r.rs2_data = take(32), r.rs2 = take(5);
    r.rs1_data = take(32), r.rs1 = take(5), r.next_pc = take(32), r.insn = take(32),
        r.pc = take(32);
    return take(1);
}

struct Options {
    std::vector<std::string> programs;
    uint64_t random = 0, debug = 0, seed = 1, max = 0;
    BusTiming itiming, dtiming;
    bool timing_given = false, perf = false, quiet = false, trace = false, irq = true;
    bool every_kind = false;
    uint32_t ram = 4 << 20, pc = RESET_PC, time_div = 1;
    int length = 0;
    std::string vcd, json, script;
    uint64_t vcd_from = 0, vcd_to = ~0ull;
};

[[noreturn]] void die(const std::string& why) {
    std::fprintf(stderr, "sim：%s\n", why.c_str());
    std::exit(2);
}

class Machine {
public:
    Machine(VerilatedContext& ctx, const Config& cfg, uint64_t seed)
        : top(new Vcore_sys(&ctx)), cfg(cfg), rng(seed), bus(cfg), iport("取指口", bus, rng),
            dport("数据口", bus, rng), ls(cfg) {
        iport.ram_only = true;
        dport.device_log = &device_log;
        dport.other_read = [this](uint32_t) { return rng.next(); };
        dport.other_write = [this](uint32_t addr, uint32_t data, uint32_t) {
            if (addr == RandomProgram::DEV) irq_lines &= ~data;
            if (addr - RandomProgram::QUIET < 128) irq_lines &= ~(1u << (addr >> 2 & 31));
        };
    }
    ~Machine() { top->final(); }

    std::unique_ptr<Vcore_sys> top;
    const Config cfg;
    Rng rng;
    Bus bus;                                     // 处理器这一边的存储器和设备
    BusPort iport, dport;
    Lockstep ls;                                 // ISS 那一边
    std::deque<DeviceAccess> device_log;         // 数据口碰过的设备区地址
    Perf perf;
    uint64_t cycle = 0, last_retire = 0;
    uint32_t irq_lines = 0;                      // 随机中断：三根线，位置和 mip 相同
    double irq_rate = 0;
    // 上次请求中断之后：handler 以外退休了几条；是哪个周期
    uint64_t outside = 0, last_irq = 0;
    bool trace = false, checking = true, measuring = true, debugging = false;
    std::string failure;
    // 最近一条两边一致的指令，和它是第几条（从 1 数起）
    Retire last;
    uint64_t last_number = 0;
    // 代码被改写过没有：RAM 里每个字最后一次是第几条指令写的，那条指令在哪里；
    // 还有最近一次 fence.i 是第几条。
    // ISS 没有 cache，取到的总是最新的；有 cache 的处理器不必如此。两边取到的指令不同时，
    // 靠它分清是谁的错
    struct Write { uint32_t count = 0, pc = 0; };
    std::vector<Write> writes;
    uint32_t last_sync = 0;
    uint64_t unsynced = 0;                       // 执行了几条“改写之后没有 fence.i”的指令
    // 照机器码数的：提交了几条分支、几条跳转、几次访问 cache 区。最后和处理器的计数器对账
    bool counting = false;
    uint64_t branches = 0, jumps = 0, accesses = 0;
#ifdef TRACE
    std::unique_ptr<VerilatedVcdC> vcd;
    uint64_t vcd_from = 0, vcd_to = ~0ull;
#endif

    void reset() {
        top->rst = 1;
        top->dbg_haltreq = top->dbg_resumereq = top->dbg_cmd_valid = 0;
        iport.reset(), dport.reset();
        for (int i = 0; i < 3; i++) tick(false);
        top->rst = 0;
    }

    // 一个时钟周期
    void tick(bool live = true) {
        // 沿之前：把存储器的应答送进去，等组合逻辑稳定
        top->clk = 0;
        top->ibus_a_ready = iport.a_ready, top->ibus_r_valid = iport.r_valid,
            top->ibus_r_data = iport.r_data;
        top->ibus_r_err = iport.r_err, top->ibus_r_last = iport.r_last;
        top->dbus_a_ready = dport.a_ready, top->dbus_w_ready = dport.w_ready,
            top->dbus_r_valid = dport.r_valid;
        top->dbus_r_data = dport.r_data, top->dbus_r_err = dport.r_err,
            top->dbus_r_last = dport.r_last;
        const uint32_t mip = bus.mip | irq_lines;
        for (int i = 3; i > 0; i--) lines[i] = lines[i - 1];
        for (const uint32_t n : {IRQ_SOFT, IRQ_TIMER, IRQ_EXT})
            if ((mip ^ lines[0]) >> n & 1) since[n] = cycle;
        lines[0] = mip;
        top->irq_software = mip >> 3 & 1, top->irq_timer = mip >> 7 & 1,
            top->irq_external = mip >> 11 & 1;
        top->mtime = bus.mtime;
        top->eval();
        dump(0);
        // 记下要握手的信号
        iport.a_valid = top->ibus_a_valid, iport.a_addr = top->ibus_a_addr,
            iport.a_len = top->ibus_a_len;
        if (live && checking && iport.a_valid && !(iport.a_addr >> 31)) check_fetch(iport.a_addr);
        iport.r_ready = top->ibus_r_ready;
        dport.a_valid = top->dbus_a_valid, dport.a_addr = top->dbus_a_addr,
            dport.a_len = top->dbus_a_len;
        dport.a_write = top->dbus_a_write, dport.w_valid = top->dbus_w_valid,
            dport.w_data = top->dbus_w_data;
        dport.w_strb = top->dbus_w_strb, dport.w_last = top->dbus_w_last,
            dport.r_ready = top->dbus_r_ready;
        top->clk = 1;
        top->eval();
        dump(1);
        cycle++;
        if (!live) return;
        iport.clock(), dport.clock();
        bus.tick();
        // 随机中断。上一次之后，handler 以外的指令至少要走过几条，否则存储器一慢就成了中断风暴，
        // 主程序一步也迈不出去；停在 wfi 时没有指令退休，等够了时间也算
        if (irq_rate > 0 && rng.chance(irq_rate) && (outside >= 3 || cycle > last_irq + 5000)) {
            irq_lines |= 1u << (3 + 4 * rng.below(3));
            // 有时两个一起来：看谁优先
            if (rng.chance(0.3)) irq_lines |= 1u << (3 + 4 * rng.below(3));
            outside = 0, last_irq = cycle;
        }
        if (iport.violation) fail(std::string("取指口违反总线约定：") + iport.violation);
        if (dport.violation) fail(std::string("数据口违反总线约定：") + dport.violation);
        if (measuring) perf.add(top->perf);
        retire();
    }

    void fail(const std::string& why) { if (failure.empty()) failure = why; }

private:
    uint32_t lines[4] = {};                      // 三根中断线最近 4 个周期的样子，lines[0] 是现在
    uint64_t since[12] = {};                     // 每根线上次变化是哪个周期
    int overdue = 0;                             // 有打开的中断在请求，已经又退休了几条指令
    // mcycle 的参考：第 c 个周期看到退休记录的那条指令，读到的应该是 c - mcycle_zero。
    // 差的 4 个周期：复位 3 个，退休记录比提交晚 1 个
    uint64_t mcycle_zero = 4;

    // 最高位是 0 的地址不许试探着取指：设备的寄存器读一次可能就变了。请求摆上总线的时候，
    // 前面的指令必须全都退休了，要的只能是下一条指令所在的字；它跨两个字时，第二个字也算
    void check_fetch(uint32_t addr) {
        const uint32_t pc = ls.hart.pc;
        uint16_t half = 0;
        if (ls.bus.in_ram(pc, 2)) std::memcpy(&half, ls.bus.at(pc), 2);
        const bool straddle = (pc & 2) && (half & 3) == 3;
        if (addr == (pc & ~3u) || (straddle && addr == (pc & ~3u) + 4)) return;
        // 刚响应了中断，ISS 要等 handler 的第一条退休才知道
        if (addr - (ls.hart.mtvec & ~3u) < 64) return;
        char text[160];
        std::snprintf(text, sizeof text, "取指口试探着读了设备区的 %08x，而下一条该执行的在 %08x",
                      addr, pc);
        fail(text);
    }

    // 逐条对照有一个死角：有几件事 ISS 听处理器的（见 iss/lockstep.h）——
    // 中断什么时候来、来的是哪一个，mip、time、mcycle 读出什么。
    // 听它的，就查不出它说错。这几件测试台自己也知道，所以在这里另外核对。
    // previous：上一条指令退休的周期；mie：这条指令执行之前的 mie。中断是在这两条指令之间响应的，
    // 而 handler 的第一条指令可能马上就把请求撤掉、把 mie 改掉，不能拿现在的样子去判断当时
    void cross_examine(const Retire& got, uint64_t previous, uint32_t mie) {
        const Hart& h = ls.hart;
        const uint32_t open = lines[0] & h.mie;                          // 打开了而且正在请求的
        if (got.intr) {
            overdue = 0;
            const uint32_t n = got.cause & 31;
            // 现在没有请求，上次变化又在上一条指令退休之前：那就从头到尾都没有请求过
            if (!got.trap && !(lines[0] >> n & 1) && since[n] + 4 < previous)
                return fail("响应了中断 " + std::to_string(n) + "，可是那根线上没有请求");
            // 优先级从高到低
            if (!got.trap) for (const uint32_t above : {IRQ_EXT, IRQ_SOFT, IRQ_TIMER}) {
                if (above == n) break;
                if (((lines[0] & mie) >> above & 1) && since[above] + 4 < previous)
                    return fail("中断 " + std::to_string(above)
                                + " 早就在请求，优先级也更高，却先响应了 " + std::to_string(n));
            }
            // 有调试器时不查：它可能把这条 wfi 换成了 ebreak
            uint32_t at = 0;
            if (!debugging && ls.bus.in_ram(h.mepc, 4)) std::memcpy(&at, ls.bus.at(h.mepc), 4);
            if (at == 0x10500073) return fail("中断算在了 wfi 头上：handler 返回以后还要再等一次");
        } else if (open && (h.priv != PRIV_M || (h.mstatus & MSTATUS_MIE)) && !debugging) {
            if (++overdue > 4) return fail("有一个打开了的中断在请求，又退休了 4 条指令还没有响应");
        } else {
            overdue = 0;
        }
        // 下面只看 CSR 指令
        if ((got.insn & 0x7f) != OP_SYSTEM || !(got.insn >> 12 & 3) || got.trap) return;
        const uint32_t num = got.insn >> 20;
        if (got.rd && num == CSR_MIP) {
            const uint32_t moving = (lines[0] ^ lines[1]) | (lines[0] ^ lines[2])
                | (lines[0] ^ lines[3]);
            if ((got.rd_data ^ lines[0]) & MIP_ALL & ~moving)
                return fail("mip 读出来的和三根中断线不一致");
        }
        if (got.rd && num == CSR_TIME && uint32_t(bus.mtime) - got.rd_data > 4)
            return fail("time 读出来的不是 mtime");
        if (got.rd && num == CSR_TIMEH && got.rd_data != uint32_t(bus.mtime >> 32)
            && got.rd_data != uint32_t((bus.mtime - 4) >> 32))
            return fail("timeh 读出来的不是 mtime 的高半");
        if ((num & ~0x80u) != CSR_MCYCLE && (num & ~0x80u) != CSR_CYCLE) return;
        const int half = num & 0x80 ? 32 : 0;
        const uint64_t now = cycle - mcycle_zero;
        const uint32_t old = uint32_t(now >> half);
        if (got.rd && got.rd_data != old)
            return fail("mcycle 应该读出 " + std::to_string(old) + "，处理器读出 "
                        + std::to_string(got.rd_data) + (half ? "（高半）" : ""));
        const uint32_t op = got.insn >> 12 & 3, field = got.insn >> 15 & 31;
        if (op != 1 && !field) return;                                   // 只读不写
        const uint32_t src = got.insn >> 14 & 1 ? field : got.rs1_data;
        const uint32_t v = op == 1 ? src : op == 2 ? old | src : old & ~src;
        mcycle_zero = cycle + 1 - ((now & 0xffffffffull << (32 - half)) | uint64_t(v) << half);
    }

    void dump(int half) {
#ifdef TRACE
        if (vcd && cycle >= vcd_from && cycle < vcd_to) vcd->dump(cycle * 10 + 5 * half);
#else
        (void)half;
#endif
    }

    void retire() {
        Retire got;
        const uint32_t* const words = top->ret.data();
        // 最高位（第 345 位）是 valid：多数周期到此为止
        if (!(words[10] >> 25 & 1)) return;
        unpack_fast(words, got);
        if (ls.hart.count < 64) {
            Retire slow;
            unpack(words, slow);
            if (std::memcmp(&slow, &got, sizeof got))
                return fail("测试台的 unpack_fast 和 ISS 的 unpack 结果不同");
        }
        // 程序用两条空操作标出要测量的一段（cpu/bench/runtime/rt.h）
        if (got.insn == 0x00102013) perf = Perf(), measuring = true;
        if (got.insn == 0x00202013) measuring = false;
        const uint64_t previous = last_retire;
        last_retire = cycle;
        const uint32_t from_handler = got.pc - cfg.reset_pc - RandomProgram::HANDLER;
        outside += from_handler >= RandomProgram::SAVE - RandomProgram::HANDLER;
        if (trace)
            std::printf("%8llu  %s\n", (unsigned long long)cycle,
                        trace_text(ls.hart.count + 1, got).c_str());
        if (!checking) return;
        if (writes.empty()) writes.resize(cfg.ram_size / 4 + 1);
        const uint32_t number = uint32_t(ls.hart.count) + 1;
        const Write* const code = ls.bus.in_ram(got.pc & ~3u, 4)
            ? &writes[(got.pc - cfg.ram_base) >> 2] : nullptr;
        const bool stale = code && code->count > last_sync;
        unsynced += stale;
        const uint32_t mie = ls.hart.mie;
        if (!ls.check(got)) {
            if (!stale) return fail("逐条对照不一致（见上）");
            char text[300];
            std::snprintf(text, sizeof text,
                          "程序在第 %u 条指令（pc = %08x）改写了 %08x 处的代码，之后没有 fence.i "
                          "就来执行它。这时取到新的还是旧的都合法：是程序的错，不是处理器的错",
                          code->count, code->pc, got.pc);
            return fail(text);
        }
        if (counting && !got.trap) {
            const uint32_t op = ((got.insn & 3) == 3 ? got.insn : expand_rvc(got.insn)) & 0x7f;
            branches += op == OP_BRANCH, jumps += op == OP_JAL || op == OP_JALR;
            // 原子操作先读后写，算两次；sc 失败也要查一次，看地址存不存在
            const int parts = (got.mem_rmask != 0) + (got.mem_wmask != 0);
            if (got.mem_addr >> 31) accesses += op == OP_AMO ? std::max(parts, 1) : parts;
        } else if (counting && (got.cause == EXC_LOAD_FAULT || got.cause == EXC_STORE_FAULT)) {
            accesses += ls.hart.mtval >> 31;                             // 去过存储器，报了错回来
        }
        if (got.mem_wmask && ls.bus.in_ram(got.mem_addr & ~3u, 4))
            writes[(got.mem_addr - cfg.ram_base) >> 2] = {number, got.pc};
        if ((got.insn & 0x707f) == 0x100f) last_sync = number;
        last = got, last_number = ls.hart.count;
        cross_examine(got, previous, mie);
        if (!failure.empty()) return;
        // 设备区：每条指令对应总线上恰好一次访问，次序、地址、数据都一致
        const bool access = got.mem_rmask || got.mem_wmask;
        const bool fault = got.trap
            && (got.cause == EXC_LOAD_FAULT || got.cause == EXC_STORE_FAULT);
        const uint32_t where = access ? got.mem_addr : ls.hart.mtval;
        if ((!access && !fault) || where >> 31) return;
        // 对设备做原子操作：不上总线就直接报错
        if (fault && (got.insn & 0x7f) == OP_AMO) return;
        if (device_log.empty()) return fail("有一条访问设备的指令，总线上却没有对应的访问");
        const DeviceAccess d = device_log.front();
        device_log.pop_front();
        const uint32_t mask = got.mem_rmask == 1 ? 0xff : got.mem_rmask == 3 ? 0xffff : ~0u;
        const bool same = d.addr == where && d.err == fault
            && (fault || (d.write == (got.mem_wmask != 0)
                          && (d.write ? d.data == got.mem_wdata
                              : (d.data & mask) == got.mem_rdata)));
        if (same) return;
        char text[300];
        std::snprintf(text, sizeof text, "设备区的访问和退休的指令对不上："
                                         "总线上 %s %08x 数据 %08x%s；指令 %s，地址 %08x，"
                                         "读 %x 写 %x，数据 %08x / %08x",
                      d.write ? "写" : "读", d.addr, d.data, d.err ? "（报错）" : "",
                          disasm(got.insn, got.pc).c_str(), where,
                      got.mem_rmask, got.mem_wmask, got.mem_rdata, got.mem_wdata);
        fail(text);
    }
};

// ── 照剧本操作串口 ──
class Script {
public:
    explicit Script(const std::string& path) {
        std::ifstream f(path);
        if (!f) die("打不开 " + path);
        for (std::string line; std::getline(f, line);)
            if (line.size() > 1 && (line[0] == '<' || line[0] == '>'))
                steps.push_back({line[0], line.substr(2)});
    }
    // 把程序的输出送到屏幕；等的文字出现了，就敲进下一条命令
    void exchange(Machine& m) {
        std::string& out = m.bus.uart_tx;
        std::fwrite(out.data(), 1, out.size(), stdout);
        if (!out.empty()) std::fflush(stdout);
        seen += out;
        out.clear();
        for (; !steps.empty(); steps.pop_front()) {
            const auto& [kind, text] = steps.front();
            if (kind == '<') {
                const size_t at = seen.find(text);
                if (at == std::string::npos) return;
                seen.erase(0, at + text.size());
                reached.push_back({text, m.cycle, m.ls.hart.count});
            } else {
                for (const char c : text + "\n") m.bus.uart_rx.push_back(uint8_t(c));
                m.bus.update_irq();
            }
        }
    }
    void report() const {
        for (const auto& r : reached)
            std::printf("剧本：等到“%s”，第 %llu 个周期，%llu 条指令\n", r.text.c_str(),
                        (unsigned long long)r.cycle, (unsigned long long)r.count);
        if (!steps.empty())
            std::printf("剧本：还没有做完，停在 %c %s\n", steps.front().first,
                        steps.front().second.c_str());
    }

private:
    struct Reached { std::string text; uint64_t cycle, count; };
    std::deque<std::pair<char, std::string>> steps;
    std::string seen;
    std::vector<Reached> reached;
};

// ── 一个程序跑到底 ──
bool finish(Machine& m, uint64_t max, Script* script = nullptr) {
    // 操作系统空闲时停在 wfi 上，等下一次定时器中断，可以很久没有指令退休
    const uint64_t patience = script ? 200000000
        : 200000 + 400ull * uint64_t(m.iport.timing.lat_max + m.dport.timing.lat_max);
    while (!m.bus.finished && m.failure.empty()) {
        m.tick();
        if (script && m.cycle % 4096 == 0) script->exchange(m);
        if (max && m.cycle >= max) m.fail("到了 --max 规定的周期数还没有结束");
        if (m.cycle - m.last_retire > patience) m.fail("处理器停住了：很久没有提交指令");
    }
    // 让写关机口的那条指令退休
    for (int i = 0; i < 50 && m.failure.empty() && !m.device_log.empty(); i++) m.tick();
    if (m.failure.empty() && m.checking && !m.device_log.empty())
        m.fail("总线上多出了设备访问，没有指令认领");
    if (m.failure.empty() && m.bus.exit_code)
        m.fail("程序自己报告失败，代码 " + std::to_string(m.bus.exit_code));
    return m.failure.empty();
}

// 跑完以后整片 RAM 也要一致：随机程序最后执行了一条 fence.i，脏行都已经写回去。
// 逐条对照只看得见读出来的东西；一次写丢了、又没有人再去读，要靠它才发现。
// 那条 fence.i 之后还可能来中断，所以 handler 存寄存器的三个字不比
void compare_memory(Machine& m) {
    const std::vector<uint8_t>&mine = m.bus.ram, &iss = m.ls.bus.ram;
    const uint32_t saved = m.cfg.reset_pc + RandomProgram::SAVE;
    for (uint32_t i = 0; i < m.cfg.ram_size; i += 4) {
        uint32_t a, b;
        std::memcpy(&a, &mine[i], 4), std::memcpy(&b, &iss[i], 4);
        if (a == b || m.cfg.ram_base + i - saved < 12) continue;
        char text[160];
        std::snprintf(text, sizeof text, "程序结束时 RAM 的 %08x 处是 %08x，ISS 那边是 %08x",
                      m.cfg.ram_base + i, a, b);
        return m.fail(text);
    }
}

// 性能计数器要经得起对账：书里的 CPI、miss 率、猜错率全是从它们算出来的
void audit(Machine& m) {
    const Perf& p = m.perf;
    uint64_t lost = 0;
    for (const uint64_t n : p.why) lost += n;
    // open：程序停下时，最后一次 miss 的请求可能还没有发出去，允许差 1
    const struct { const char* what; uint64_t counted, real; bool open; } rows[] = {
        {"执行的周期加上各种等待 / 总周期数", p.retire + lost, p.cycles, false},
        {"提交的指令", p.retire, m.ls.hart.count - m.ls.traps, false},
        {"条件分支", p.branch, m.branches, false},
        {"跳转和返回", p.jump + p.ret, m.jumps, false},
        // 调试器也会访问存储器，那些没有退休记录
        {"访问 D-cache", p.dc_access, p.dc_access && !m.debugging ? m.accesses : p.dc_access,
         false},
        {"I-cache 的 miss / 取指口的 burst", p.ic_miss, m.iport.read_bursts, true},
        // 写穿的 cache 不为 store 取行，这时 miss 比 burst 多
        {"D-cache 的 miss / 数据口的读 burst", p.dc_miss,
         WRITEBACK ? m.dport.read_bursts : std::max(p.dc_miss, m.dport.read_bursts), false},
        {"写回的行 / 数据口的写 burst", p.dc_writeback, m.dport.write_bursts, false},
    };
    for (const auto& r : rows)
        if (r.counted != r.real && !(r.open && r.counted == r.real + 1))
            return m.fail(std::string("性能计数器对不上账。") + r.what + "："
                          + std::to_string(r.counted) + "，应为 " + std::to_string(r.real));
}

void report_failure(Machine& m, const std::string& name) {
    std::fprintf(stderr, "FAIL  %s：第 %llu 个周期，%s（最后一条：%s）\n", name.c_str(),
                 (unsigned long long)m.cycle, m.failure.c_str(),
                 trace_text(m.last_number, m.last).c_str());
}

void print_perf(const Perf& p) {
    const double n = double(std::max<uint64_t>(p.retire, 1));
    std::printf("  %llu 个周期，%llu 条指令，CPI = %.3f\n", (unsigned long long)p.cycles,
                (unsigned long long)p.retire, double(p.cycles) / n);
    std::printf("  CPI 的去向：执行 1.000");
    for (int i = 0; i < 8; i++)
        if (p.why[i]) std::printf("  %s %.3f", WHY[i], double(p.why[i]) / n);
    std::printf("\n");
    const auto rate = [&](const char* name, uint64_t bad, uint64_t all) {
        if (all)
            std::printf("  %s %llu / %llu（%.2f%%）", name, (unsigned long long)bad,
                        (unsigned long long)all, 100.0 * double(bad) / double(all));
    };
    rate("分支猜错", p.branch_wrong, p.branch), rate("跳转猜错", p.jump_wrong, p.jump),
        rate("返回猜错", p.ret_wrong, p.ret);
    std::printf("\n");
    rate("I-cache miss", p.ic_miss, p.ic_access), rate("D-cache miss", p.dc_miss, p.dc_access);
    if (p.dc_writeback) std::printf("  写回 %llu 行", (unsigned long long)p.dc_writeback);
    std::printf("\n");
}

void write_json(const std::string& path, const Perf& p) {
    std::ofstream f(path);
    if (!f) die("写不了 " + path);
    f << "{\"cycles\": " << p.cycles << ", \"instructions\": " << p.retire << ", \"why\": {";
    for (int i = 0; i < 8; i++) f << (i ? ", " : "") << '"' << WHY_KEY[i] << "\": " << p.why[i];
    f << "}, \"branch\": " << p.branch << ", \"branch_wrong\": " << p.branch_wrong
        << ", \"jump\": " << p.jump
      << ", \"jump_wrong\": " << p.jump_wrong << ", \"ret\": " << p.ret << ", \"ret_wrong\": "
          << p.ret_wrong
      << ", \"ic_access\": " << p.ic_access << ", \"ic_miss\": " << p.ic_miss
          << ", \"dc_access\": " << p.dc_access
      << ", \"dc_miss\": " << p.dc_miss << ", \"dc_writeback\": " << p.dc_writeback << "}\n";
}

BusTiming random_timing(Rng& rng) {
    BusTiming t;
    t.lat_min = 1;
    t.lat_max = rng.chance(0.3) ? 1 : rng.chance(0.6) ? rng.range(1, 6) : rng.range(6, 40);
    if (rng.chance(0.3)) t.lat_min = t.lat_max;
    t.busy = rng.chance(0.4) ? 0 : 0.1 * rng.range(1, 7);
    t.gap = rng.chance(0.4) ? 0 : 0.1 * rng.range(1, 6);
    return t;
}

// ── 调试口的测试：在随机程序中间停下来，核对、改动、单步、下断点 ──
#include "debugtest.h"

uint32_t number(const std::string& s) {
    char* end;
    const double v = std::strtod(s.c_str(), &end);
    return uint32_t(v * (*end == 'K' ? 1024 : *end == 'M' ? 1048576 : 1));
}
void latency(const std::string& s, BusTiming& t) {
    const size_t dash = s.find('-');
    t.lat_min = std::atoi(s.c_str());
    t.lat_max = dash == std::string::npos ? t.lat_min : std::atoi(s.c_str() + dash + 1);
    if (t.lat_min < 1 || t.lat_max < t.lat_min) die("latency 至少是 1：" + s);
}
}  // namespace

int main(int argc, char** argv) {
    Options o;
    std::string isa = ISA;
    for (int i = 1; i < argc; i++) {
        const std::string opt = argv[i];
        const auto arg = [&]() -> std::string {
            if (++i >= argc) die(opt + " 后面缺一个参数");
            return argv[i];
        };
        if (opt == "--random") o.random = std::strtoull(arg().c_str(), nullptr, 0);
        else if (opt == "--debug") o.debug = std::strtoull(arg().c_str(), nullptr, 0);
        else if (opt == "--seed") o.seed = std::strtoull(arg().c_str(), nullptr, 0);
        else if (opt == "--length") o.length = std::atoi(arg().c_str());
        else if (opt == "--no-irq") o.irq = false;
        else if (opt == "--lat")
            latency(arg(), o.itiming), o.dtiming.lat_min = o.itiming.lat_min,
                o.dtiming.lat_max = o.itiming.lat_max, o.timing_given = true;
        else if (opt == "--ilat") latency(arg(), o.itiming), o.timing_given = true;
        else if (opt == "--dlat") latency(arg(), o.dtiming), o.timing_given = true;
        else if (opt == "--busy")
            o.itiming.busy = o.dtiming.busy = std::atof(arg().c_str()), o.timing_given = true;
        else if (opt == "--gap")
            o.itiming.gap = o.dtiming.gap = std::atof(arg().c_str()), o.timing_given = true;
        else if (opt == "--ram") o.ram = number(arg());
        else if (opt == "--pc") o.pc = uint32_t(std::strtoul(arg().c_str(), nullptr, 0));
        else if (opt == "--time-div")
            o.time_div = uint32_t(std::strtoul(arg().c_str(), nullptr, 0));
        else if (opt == "--script") o.script = arg();
        else if (opt == "--isa") isa = arg();
        else if (opt == "--max") o.max = std::strtoull(arg().c_str(), nullptr, 0);
        else if (opt == "--perf") o.perf = true;
        else if (opt == "--json") o.json = arg();
        else if (opt == "--quiet") o.quiet = true;
        else if (opt == "--every-kind") o.every_kind = true;
        else if (opt == "--trace") o.trace = true;
        else if (opt == "--vcd") o.vcd = arg();
        else if (opt == "--from") o.vcd_from = std::strtoull(arg().c_str(), nullptr, 0);
        else if (opt == "--to") o.vcd_to = std::strtoull(arg().c_str(), nullptr, 0);
        else if (opt[0] == '-') die("不认识的选项 " + opt);
        else o.programs.push_back(opt);
    }

    Config cfg = Config::platform();
    if (!cfg.set_isa(isa)) die("看不懂的指令集名字 " + isa);
    cfg.devices.push_back({Device::OTHER, RandomProgram::DEV, 0x1000});
    cfg.devices.push_back({Device::OTHER, RandomProgram::QUIET, 128});
#if CUSTOM
    cfg.custom = CustomModel();
#endif
    const bool generated = o.random || o.debug;
    // 随机程序都很短，到这时还没完就是走不出来了
    if (generated && !o.max) o.max = 5000000;
    cfg.ram_size = generated ? RandomProgram::WINDOW + RandomProgram::SIZE : o.ram;
    cfg.ram_base = generated ? o.pc - RandomProgram::WINDOW : cfg.ram_base;
    cfg.reset_pc = o.pc, cfg.time_div = o.time_div;
    const uint64_t runs = generated ? std::max(o.random, o.debug) : o.programs.size();
    if (!runs) die("没有程序可跑；用法见 sim_sys.cpp 开头");

    uint64_t cycles = 0, instructions = 0, interrupts = 0, traps = 0, device = 0;
    DebugCounts debug_counts;
    std::vector<uint64_t> covered;
    // 占用处理器的时间：电脑忙不忙，它都差不多
    const std::clock_t t0 = std::clock();
    for (uint64_t k = 0; k < runs; k++) {
        const uint64_t seed = o.seed + k;
        const std::string name = generated ? "种子 " + std::to_string(seed) : o.programs[k];
        VerilatedContext ctx;
        // 没有复位的寄存器和 RAM：上电时是随机数
        ctx.randReset(2);
        ctx.randSeed(int(seed * 7919 % 0x7fffffff) + 1);
#ifdef TRACE
        ctx.traceEverOn(true);
#endif
        Machine m(ctx, cfg, seed ^ 0x5eed);
        m.trace = o.trace, m.debugging = o.debug != 0, m.counting = generated;
        m.iport.timing = o.itiming, m.dport.timing = o.dtiming;
        if (generated) {
            RandomProgram::Options po;
            po.base = cfg.reset_pc, po.every_kind = o.every_kind;
            // uncached 区里不许有原子操作：处理器报错，而 ISS 把它当普通的 RAM
            po.m = cfg.m, po.a = cfg.a && cfg.reset_pc >> 31, po.c = cfg.c, po.u = cfg.u;
            po.irq = o.irq, po.holes = !POSTED_WRITES;
#if CUSTOM
            po.custom = CustomModel::encodings();
#endif
            po.length = o.length ? o.length : m.rng.range(20, 400);
            const RandomProgram program(seed, po);
            m.bus.ram = program.image();
            m.bus.ram.resize(cfg.ram_size + 4);
            m.ls.bus.ram = m.bus.ram;
            if (!o.timing_given)
                m.iport.timing = random_timing(m.rng), m.dport.timing = random_timing(m.rng);
            if (o.irq) m.irq_rate = 1.0 / m.rng.range(150, 3000);
            // 运行途中，mtime 的低半会向高半进位
            m.bus.mtime = (uint64_t(m.rng.next()) << 32 | 0xffffffff) - m.rng.below(20000);
        } else {
            uint32_t entry = cfg.reset_pc;
            std::string error;
            if (!m.bus.load_file(name, cfg.ram_base, entry, error) || !m.ls.load(name)) die(error);
            if (entry != cfg.reset_pc) die(name + " 的入口不在复位地址");
        }
#ifdef TRACE
        if (!o.vcd.empty()) {
            m.vcd.reset(new VerilatedVcdC);
            m.top->trace(m.vcd.get(), 99);
            m.vcd->open(o.vcd.c_str());
            m.vcd_from = o.vcd_from, m.vcd_to = o.vcd_to;
        }
#else
        if (!o.vcd.empty()) die("要写波形，编译时得带上 TRACE=1");
#endif
        m.reset();
        std::unique_ptr<Script> script;
        if (!o.script.empty()) script.reset(new Script(o.script));
        bool ok = o.debug ? debug_run(m, debug_counts, o.max) : finish(m, o.max, script.get());
        if (ok && generated) compare_memory(m), audit(m), ok = m.failure.empty();
        if (script) {
            script->exchange(m), script->report();
            std::printf("剧本：改写之后没有 fence.i 就执行的指令有 %llu 条\n",
                        (unsigned long long)m.unsynced);
        }
        if (!m.bus.uart_tx.empty() && !o.quiet) std::printf("%s", m.bus.uart_tx.c_str());
#ifdef TRACE
        if (m.vcd) m.vcd->close();
#endif
        if (!ok) {
            report_failure(m, name);
            return 1;
        }
        cycles += m.perf.cycles, instructions += m.ls.hart.count, interrupts += m.ls.interrupts,
            traps += m.ls.traps;
        device += m.dport.reads + m.dport.writes;
#ifdef COVER
        const auto& seen = m.top->rootp->core_sys__DOT__u_cover__DOT__cnt.m_storage;
        covered.resize(std::size(seen));
        for (size_t i = 0; i < covered.size(); i++) covered[i] += seen[i];
#endif
        if (!generated && !o.quiet)
            std::printf("PASS  %s：%llu 条指令，%llu 个周期\n", name.c_str(),
                                                (unsigned long long)m.ls.hart.count,
                                                    (unsigned long long)m.perf.cycles);
        if (!generated && o.perf) print_perf(m.perf);
        if (!generated && !o.json.empty()) write_json(o.json, m.perf);
    }
    const double secs = double(std::clock() - t0 + 1) / CLOCKS_PER_SEC;
    std::printf("PASS  %llu 个程序，%llu 条指令全部一致，%llu 个周期（异常 %llu 次，中断 %llu 次）"
                "，处理器时间 %.1f 秒，每秒 %.2f 百万周期\n",
                (unsigned long long)runs, (unsigned long long)instructions,
                    (unsigned long long)cycles, (unsigned long long)traps,
                (unsigned long long)interrupts, secs, double(cycles) / secs / 1e6);
    if (o.debug) debug_counts.print();
#ifdef COVER
    std::printf("COVER");                                               // 给 flow.py 读的一行
    for (const uint64_t n : covered) std::printf(" %llu", (unsigned long long)n);
    std::printf("\n");
#endif
    return 0;
}

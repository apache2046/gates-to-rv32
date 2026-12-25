// soc_tb.cpp —— 整个系统的 Verilator 测试台：给时钟、给复位、装程序，每个周期让外面的模型（model.h）动一下。
// 选项见 USAGE；退出码：程序写进关机口的代码；1 对照不一致或者模型发现了错误；2 命令写错；3 没有停机。
#include <algorithm>
#include <cstdio>
#include <cstdlib>
#include <cstring>
#include <ctime>
#include <memory>

#include "Vsoc_top___024root.h"
#include "lockstep.h"
#include "model.h"
#include "verilated.h"
#ifdef CUSTOM
#include "custom_model.h"                // 自定义指令在模拟器里的样子，和 cpu/sys/rtl/custom_unit.sv 对应
#endif
#ifdef TRACE
#include "verilated_vcd_c.h"
#endif

#ifndef ISA
#define ISA "rv32imacu_zicsr_zifencei_zicntr"
#endif

bool stop_requested = false;

namespace {
const char* const USAGE = R"(用法：sim [选项] 程序.elf | 程序.hex | 程序.bin
运行
  --max N          最多仿真 N 个周期（默认 20 亿），到了就停，退出码 3
  --stuck N        处理器连着 N 个周期一条指令也没做完就停（默认 200 万；停在 wfi 也算）
  --load 文件@地址 再往 RAM 里装一个文件
  --any-entry      ELF 的入口不是 RAM 的第一个字，也照样运行（芯片自己并不知道入口在哪）
  --zero           程序以外的 RAM 填 0。默认填随机数：真的芯片上电时就是乱的，忘了清零 .bss 的程序在这里也会露馅
检查与观察
  --lockstep       指令集模拟器同时跑同一个程序，每条指令的结果逐个字段对照
  --trace 文件     每条指令写一行，格式和 iss --lines 相同；加上 --cycles，行首再写它是第几个周期做完的
  --stats          结束时打印：周期、指令、CPI、周期都花在哪、仿真有多快
  --vcd 文件       写波形（make wave-NAME 会带上它）。一个周期 10 ns，第 0 个周期从 0 ns 开始
  --trigger 事件   等到这件事发生才开始写波形，那个周期算 0 时刻。事件是一个地址（处理器访问它，例如 0x10010000），
                   或者 irq（定时器中断线举起来）；后面写 :3 表示第三次
  --from N --to M  波形只要第 N 到第 M 个周期（有 --trigger 时从它数起）
)";

const char* const WHY[] = {"前端供不上指令", "等指令从内存来", "分支猜错", "trap、mret、fence.i、wfi", "等前一条的结果", "等乘除法", "等 D-cache", "等设备和总线"};

// 退休记录是一个 346 位的 packed struct，Verilator 给出 11 个 32 位字，低位在前
bool unpack_fast(const uint32_t* w, Retire& r) {
    int at = 0;
    const auto take = [&](int width) {
        const int i = at >> 5, s = at & 31;
        at += width;
        const uint64_t two = s + width > 32 ? uint64_t(w[i + 1]) << 32 | w[i] : w[i];
        return uint32_t(two >> s & ((1ull << width) - 1));
    };
    r.cause = take(32), r.intr = take(1), r.trap = take(1), r.mem_wdata = take(32), r.mem_rdata = take(32), r.mem_wmask = take(4);
    r.mem_rmask = take(4), r.mem_addr = take(32), r.rd_data = take(32), r.rd = take(5), r.rs2_data = take(32), r.rs2 = take(5);
    r.rs1_data = take(32), r.rs1 = take(5), r.next_pc = take(32), r.insn = take(32), r.pc = take(32);
    return take(1);
}
}  // namespace

void die(const std::string& why) {
    std::fflush(stdout);
    std::fprintf(stderr, "sim：%s\n", why.c_str());
    std::exit(2);
}
uint64_t number(const std::string& text) {
    char* end = nullptr;
    const uint64_t v = std::strtoull(text.c_str(), &end, 0);
    const int shift = *end == 'K' ? 10 : *end == 'M' ? 20 : 0;
    if (end == text.c_str() || end[shift ? 1 : 0] != 0) die("看不懂的数：" + text);
    return v << shift;
}
std::string Args::next() {
    if (++i >= argc) die(std::string(argv[i - 1]) + " 后面缺一个参数");
    return argv[i];
}

int main(int argc, char** argv) {
    uint64_t max = 2'000'000'000, stuck = 2'000'000, from = 0, to = ~0ull, trigger_count = 0, trigger_addr = 0, origin = 0;
    bool lockstep = false, stats = false, zero = false, with_cycle = false, any_entry = false;
    std::string program, trace_path, vcd_path;
    std::vector<std::string> loads;
    std::vector<SimModel*>& models = SimModel::all();
    for (Args a{1, argc, argv}; a.i < argc; a.i++) {
        const std::string opt = argv[a.i];
        if (opt == "--max") max = number(a.next());
        else if (opt == "--stuck") stuck = number(a.next());
        else if (opt == "--load") loads.push_back(a.next());
        else if (opt == "--zero") zero = true;
        else if (opt == "--any-entry") any_entry = true;
        else if (opt == "--lockstep") lockstep = true;
        else if (opt == "--trace") trace_path = a.next();
        else if (opt == "--cycles") with_cycle = true;
        else if (opt == "--stats") stats = true;
        else if (opt == "--vcd") vcd_path = a.next();
        else if (opt == "--from") from = number(a.next());
        else if (opt == "--trigger") {
            std::string text = a.next();
            const size_t colon = text.find(':');
            trigger_count = colon == std::string::npos ? 1 : number(text.substr(colon + 1));
            text = text.substr(0, colon);
            trigger_addr = text == "irq" ? ~0ull : number(text);
        }
        else if (opt == "--to") to = number(a.next());
        else if (opt == "--help" || opt == "-h") {
            std::fputs(USAGE, stdout);
            for (const SimModel* m : models) std::fputs(m->help(), stdout);
            return 0;
        } else if (opt[0] != '-') program = opt;
        else if (std::none_of(models.begin(), models.end(), [&](SimModel* m) { return m->option(opt, a); }))
            die("不认识的选项 " + opt + "（--help 看用法）");
    }
    if (program.empty()) return std::fputs(USAGE, stderr), 2;

    // ── 造出芯片。没有复位的寄存器和 RAM 填随机数：真的芯片上电时也是这样 ──
    const auto ctx = std::make_unique<VerilatedContext>();
    ctx->randReset(2);
    ctx->randSeed(1);
#ifdef TRACE
    ctx->traceEverOn(true);
#endif
    const auto top = std::make_unique<Vsoc_top>(ctx.get());
    auto& mem = top->rootp->soc_top__DOT__u_ram__DOT__mem;
    const uint32_t ram_size = uint32_t(sizeof mem);

    // ── 模拟器那一边：RAM 一样大；有哪些设备，照芯片自己的地址表来 ──
    Config cfg = Config::platform();
    cfg.set_isa(ISA);
#ifdef CUSTOM
    cfg.custom = CustomModel();
#endif
    cfg.ram_size = ram_size;
    cfg.devices.clear();
    const auto& base = top->rootp->soc_top__DOT__P_BASE;
    const auto& mask = top->rootp->soc_top__DOT__P_MASK;
    for (unsigned p = 0; p < sizeof base / 4; p++) {
        const Device::Kind kind = p == 0 ? Device::FINISHER : p == 1 ? Device::CLINT : p == 2 ? Device::PLIC : p == 3 ? Device::UART : Device::OTHER;
        if (mask[p]) cfg.devices.push_back({kind, base[p], ~mask[p] + 1});
    }
    if (mask[5]) cfg.devices.push_back({Device::OTHER, 0x20000000, 0x10000000});         // flash 窗口和 SPI 一起来
    Lockstep ls(cfg);

    // ── 装程序：同一份内容，两边的 RAM 都要有 ──
    std::string error;
    uint32_t ignored, noise = 0x12345678;
    for (uint32_t at = 0; !zero && at < ram_size; at += 4) {
        noise ^= noise << 13, noise ^= noise >> 17, noise ^= noise << 5;
        std::memcpy(&ls.bus.ram[at], &noise, 4);
    }
    if (!ls.bus.load_file(program, cfg.ram_base, ls.hart.pc, error)) die(error);
    if (ls.hart.pc != 0x80000000 && !any_entry) {
        char text[200];
        std::snprintf(text, sizeof text, "程序的入口是 0x%08x，可是芯片不看这个：它复位后从 RAM 的第一个字 0x80000000 开始执行（--any-entry 照跑不误）", ls.hart.pc);
        die(text);
    }
    ls.hart.pc = 0x80000000;
    for (const std::string& item : loads) {
        const size_t at = item.rfind('@');
        if (at == std::string::npos) die("写法应当是 --load 文件@地址");
        if (!ls.bus.load_file(item.substr(0, at), uint32_t(number(item.substr(at + 1))), ignored, error)) die(error);
    }

    // ── 复位 ──
    top->rst = 1, top->clk = 0, top->uart_rx = 1, top->gpio_in = 0, top->spi_miso = 0;
    top->jtag_tck = top->jtag_tms = top->jtag_tdi = 0;
    for (int i = 0; i < 10; i++) top->clk = i & 1, top->eval();
    std::memcpy(&mem[0], ls.bus.ram.data(), ram_size);                   // 在时钟低的时候装，$readmemh 也是这个效果
    top->clk = 0, top->rst = 0;
    top->eval();
    for (SimModel* m : models) if (m->active) m->start(*top);
    models.erase(std::remove_if(models.begin(), models.end(), [](SimModel* m) { return !m->active; }), models.end());
#ifdef TRACE
    std::unique_ptr<VerilatedVcdC> vcd;
    bool was_now = false;
    if (!vcd_path.empty()) {
        vcd = std::make_unique<VerilatedVcdC>();
        top->trace(vcd.get(), 99);
        vcd->open(vcd_path.c_str());
    }
#else
    if (!vcd_path.empty()) die("这份仿真程序编译时没有带 TRACE=1，写不了波形");
#endif
    FILE* const lines = trace_path.empty() ? nullptr : std::fopen(trace_path.c_str(), "w");
    if (!trace_path.empty() && !lines) die("写不了 " + trace_path);

    // ── 主循环：一圈是一个时钟周期 ──
    uint64_t cycle = 0, retired = 0, last_retire = 0, fetches = 0, accesses = 0, why[8] = {};
    uint32_t last_pc = 0, nested = 0;
    const char* reason = nullptr;
    bool ok = true;
    const std::clock_t t0 = std::clock();
    for (; !top->halt && !stop_requested && !reason; cycle++) {
        if (cycle >= max) { reason = "到了 --max 的周期数"; break; }
        if (cycle - last_retire > stuck) { reason = "处理器停住了，太久没有做完一条指令：多半是总线上有人没回答，或者停在 wfi 等不到中断"; break; }
        for (SimModel* m : models) m->before(*top, cycle);
        top->eval();
#ifdef TRACE
        if (trigger_count) {                                             // 还在等：数一数那件事是第几次开始
            const bool now = trigger_addr == ~0ull ? top->rootp->soc_top__DOT__irq_timer
                                                   : top->rootp->soc_top__DOT__d_a_valid && top->rootp->soc_top__DOT__d_a_addr == trigger_addr;
            if (now && !was_now && --trigger_count == 0) origin = cycle;
            was_now = now;
        }
        const uint64_t at = trigger_count ? ~0ull : cycle - origin;        // 从 0 时刻算起的第几个周期
        const bool dumping = vcd && at >= from && at < to;
        if (dumping) vcd->dump(at * 10);
#endif
        // 上升沿之前看退休记录和性能事件：它们属于这个周期
        const uint32_t* const words = top->ret.data();
        if (words[10] >> 25 & 1) {
            retired++, last_retire = cycle;
            last_pc = words[9] >> 25 | words[10] << 7;                   // pc 是 valid 下面的 32 位
            const uint32_t insn = words[8] >> 25 | words[9] << 7;
            if (nested && insn == 0x30200073) nested = 0;                // mret：从 trap 里出来了
            if ((words[1] >> 1 & 1) && ++nested > 100) reason = "trap 的处理程序自己又引发异常，一层套一层，永远出不来（mtvec 没有设好，或者 sp 已经坏了？）";
            if (lockstep || lines) {
                Retire got;
                unpack_fast(words, got);
                if (lines && with_cycle) std::fprintf(lines, "%8llu ", (unsigned long long)cycle);
                if (lines) std::fprintf(lines, "%s\n", retire_line(got).c_str());
                // 程序还没有写过的寄存器，芯片里是上电时的随机数；C 函数开头会把它们原样存进栈。这样的值，模拟器听芯片的
                const auto adopt = [&](uint32_t reg, uint32_t value) { if (!(ls.hart.written >> reg & 1)) ls.hart.x[reg] = value; };
                adopt(got.rs1, got.rs1_data), adopt(got.rs2, got.rs2_data);
                if (lockstep && !ls.check(got)) { ok = false; break; }
            }
        }
        if (stats) {
            const auto* const r = top->rootp;                            // 请求被收下的周期：a_valid 和 a_ready（rsp_t 的最高位）都是 1
            fetches += r->soc_top__DOT__i_a_valid && r->soc_top__DOT__i_rsp >> 36 & 1;
            accesses += r->soc_top__DOT__d_a_valid && r->soc_top__DOT__d_rsp >> 36 & 1;
            if (top->perf >> 14 & 1) why[top->perf >> 11 & 7]++;
        }
        top->clk = 1;
        top->eval();
#ifdef TRACE
        if (dumping) vcd->dump(at * 10 + 5);
#endif
        for (SimModel* m : models) m->after(*top, cycle);
        top->clk = 0;
    }
    const double secs = double(std::clock() - t0) / CLOCKS_PER_SEC;

    // ── 关机之后再走一会儿，让串口把最后几个字送完；处理器这时多半在原地打转 ──
    for (int i = 0; ok && !reason && i < 200000; i++) {
        for (SimModel* m : models) m->before(*top, cycle + i);
        top->eval();
        top->clk = 1, top->eval();
        for (SimModel* m : models) m->after(*top, cycle + i);
        top->clk = 0;
        if (i % 1024 == 1023 && top->rootp->soc_top__DOT__u_uart__DOT__all_sent) break;
    }
    if (lines) std::fclose(lines);
#ifdef TRACE
    if (vcd) vcd->close();
#endif
    std::fflush(stdout);
    if (reason) std::printf("\n没有停机：%s。第 %llu 个周期，最后做完的指令在 0x%08x\n", reason, (unsigned long long)cycle, last_pc);
    const bool agreed = ok;
    for (SimModel* m : models) if (agreed) ok &= m->finish(*top);        // 对照已经不一致，输出当然也不对，不必再报一遍
    std::fflush(stdout);

    // ── 汇报 ──
    if (stats) {
        std::printf("── 统计 ──\n%llu 个周期，%llu 条指令，CPI %.2f；仿真用了 %.2f 秒，每秒 %.1f 百万个周期\n", (unsigned long long)cycle,
                    (unsigned long long)retired, double(cycle) / double(retired ? retired : 1), secs, double(cycle) / 1e6 / (secs > 0 ? secs : 1));
        std::printf("处理器往总线上发的请求：取指令 %llu 次，读写数据 %llu 次\n", (unsigned long long)fetches, (unsigned long long)accesses);
        for (int i = 0; i < 8; i++)
            if (why[i]) std::printf("%12llu  %5.1f%%  %s\n", (unsigned long long)why[i], 100.0 * double(why[i]) / double(cycle), WHY[i]);
    }
    const bool halted = top->halt;
    const int code = top->halt_code;
    if (lockstep && ok) ok = ls.finish();
    top->final();
    if (!ok) return 1;
    if (halted) {
        if (code) std::printf("程序报告出错，代码 %d\n", code);
        return std::min(code, 255);
    }
    return 3;
}

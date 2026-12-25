// lockstep.cpp —— 逐条对照的实现。用法和约定见 lockstep.h。
#include "lockstep.h"

#include <cstdarg>
#include <cstdio>

namespace {
struct Field { uint32_t Retire::*value; const char* name; const char* meaning; };
const Field FIELDS[] = {                         // 比较的次序：先报最能说明问题的
    {&Retire::pc, "pc", "指令的地址"},
    {&Retire::insn, "insn", "机器码"},
    {&Retire::intr, "intr", "中断 handler 的第一条"},
    {&Retire::trap, "trap", "引发异常"},
    {&Retire::cause, "cause", "异常或中断的原因"},
    {&Retire::rs1, "rs1", "第一个源寄存器的编号"},
    {&Retire::rs1_data, "rs1_data", "第一个操作数"},
    {&Retire::rs2, "rs2", "第二个源寄存器的编号"},
    {&Retire::rs2_data, "rs2_data", "第二个操作数"},
    {&Retire::mem_rmask, "mem_rmask", "读了几个字节"},
    {&Retire::mem_wmask, "mem_wmask", "写了几个字节"},
    {&Retire::mem_addr, "mem_addr", "访存地址"},
    {&Retire::mem_rdata, "mem_rdata", "读到的数据"},
    {&Retire::mem_wdata, "mem_wdata", "写出的数据"},
    {&Retire::rd, "rd", "目的寄存器的编号"},
    {&Retire::rd_data, "rd_data", "写回的数据"},
    {&Retire::next_pc, "next_pc", "下一条指令的地址"},
};

// 这个字段在这条指令里有没有意义
bool matters(uint32_t Retire::*f, const Retire& want, bool halted, bool check_sources) {
    if (f == &Retire::rs1 || f == &Retire::rs1_data || f == &Retire::rs2 || f == &Retire::rs2_data)
        return check_sources && !want.trap;
    if (f == &Retire::insn) return !(want.trap && want.cause == EXC_FETCH_FAULT);
    if (f == &Retire::mem_addr) return want.mem_rmask || want.mem_wmask;
    if (f == &Retire::mem_rdata) return want.mem_rmask;
    if (f == &Retire::mem_wdata) return want.mem_wmask;
    if (f == &Retire::rd_data) return want.rd;
    if (f == &Retire::next_pc) return !halted;
    return true;
}

void append(std::string& out, const char* format, ...) {         // 和 printf 一样，写到字符串的末尾
    char text[400];
    va_list args;
    va_start(args, format);
    std::vsnprintf(text, sizeof text, format, args);
    va_end(args);
    out += text;
}
}  // namespace

bool unpack(const uint32_t* words, Retire& r) {
    // retire_t 的成员从最后一个（在最低位）往前数，以及各自的宽度
    static const struct { uint32_t Retire::*value; int width; } LAYOUT[] = {
        {&Retire::cause, 32}, {&Retire::intr, 1}, {&Retire::trap, 1},
        {&Retire::mem_wdata, 32}, {&Retire::mem_rdata, 32}, {&Retire::mem_wmask, 4},
        {&Retire::mem_rmask, 4}, {&Retire::mem_addr, 32},
        {&Retire::rd_data, 32}, {&Retire::rd, 5}, {&Retire::rs2_data, 32}, {&Retire::rs2, 5},
        {&Retire::rs1_data, 32}, {&Retire::rs1, 5},
        {&Retire::next_pc, 32}, {&Retire::insn, 32}, {&Retire::pc, 32}};
    int at = 0;
    for (const auto& member : LAYOUT) {
        // 一个成员最多跨两个字
        const uint64_t two = uint64_t(words[at / 32 + 1]) << 32 | words[at / 32];
        r.*member.value = uint32_t(two >> at % 32 & ((1ull << member.width) - 1));
        at += member.width;
    }
    return words[at / 32] >> at % 32 & 1;        // 第一个成员 valid 在最高位
}

bool Lockstep::load(const std::string& path) {
    std::string error;
    if (bus.load_file(path, bus.cfg.ram_base, hart.pc, error)) return true;
    failed = true;
    message = "FAIL  逐条对照：" + error + "\n";
    if (!quiet) std::fputs(message.c_str(), stderr);
    return false;
}

bool Lockstep::check(const Retire& got) {
    // 1. 中断：先看处理器有没有资格在这里响应它，再让模拟器跟着进去
    const uint64_t number = hart.count + 1;      // 这是第几条，从 1 数起
    uint32_t irq = 0;
    if (got.intr) {
        if (!got.trap) irq = got.cause & 31;
        else if (hart.mtvec & 1) irq = (got.pc - (hart.mtvec & ~3u)) / 4 & 31;   // cause 是异常的：从入口倒推
        else irq = hart.mie & MIP_EXT ? IRQ_EXT : hart.mie & MIP_SOFT ? IRQ_SOFT : IRQ_TIMER;
        const bool enabled = hart.priv != PRIV_M || (hart.mstatus & MSTATUS_MIE);
        Retire want;                             // 要是不该响应，这时该执行的是被打断的那一条
        want.pc = hart.pc;
        if (!enabled) return report(number, "处理器在中断关着的时候（mstatus.MIE = 0）响应了中断", want, got);
        if (!(hart.mie >> irq & 1))
            return report(number, "处理器响应了一个没有打开的中断（mie 里对应的位是 0）", want, got);
        interrupts++;
    }

    // 2. 模拟器执行一条，逐个字段比较
    const Retire want = hart.step(&got, irq);
    for (const Field& f : FIELDS)
        if (want.*f.value != got.*f.value && matters(f.value, want, hart.halted, check_sources))
            return report(number, std::string(f.name) + "（" + f.meaning + "）不一致", want, got);
    traps += want.trap;
    recent.push_back(want);
    if (recent.size() > history) recent.pop_front();
    return true;
}

bool Lockstep::report(uint64_t number, const std::string& what, const Retire& want,
                      const Retire& got) {
    failed = true;
    message.clear();
    append(message, "FAIL  逐条对照：第 %llu 条指令，%s\n", (unsigned long long)number, what.c_str());
    append(message, "  之前的指令（两边一致）：\n");
    for (size_t i = 0; i < recent.size(); i++)
        append(message, "    %s\n", trace_text(number - recent.size() + i, recent[i]).c_str());
    append(message, "  出错的这一条：\n");
    append(message, "    模拟器  %s\n", trace_text(number, want).c_str());
    append(message, "    处理器  %s\n", trace_text(number, got).c_str());
    append(message, "    字段        模拟器     处理器\n");
    for (const Field& f : FIELDS) {
        const uint32_t w = want.*f.value, g = got.*f.value;
        if (w | g) append(message, "    %-10s  %08x %s %08x  %s\n", f.name, w, w == g ? " " : "≠",
                          g, f.meaning);
    }
    append(message,
           "  模拟器此刻在 %s 态：mstatus=%08x mie=%08x mtvec=%08x mepc=%08x mcause=%08x mtval=%08x\n",
           hart.priv == PRIV_M ? "M" : "U", hart.mstatus, hart.mie, hart.mtvec, hart.mepc,
           hart.mcause, hart.mtval);
    if (!hart.error.empty()) append(message, "  模拟器停下了：%s\n", hart.error.c_str());
    if (!quiet) std::fprintf(stderr, "\n%s", message.c_str());
    return false;
}

bool Lockstep::finish(const uint32_t* regs) {
    if (failed) return false;
    message.clear();
    for (int i = 1; regs && i < 32; i++) {
        if (!(hart.written >> i & 1) || regs[i] == hart.x[i]) continue;
        append(message, "FAIL  逐条对照：停机时 %s 应为 %08x，处理器里是 %08x\n", REG_NAME[i], hart.x[i], regs[i]);
        failed = true;
    }
    if (!failed) {
        append(message, "PASS  逐条对照：%llu 条指令全部一致，其中异常 %llu 次，中断 %llu 次",
               (unsigned long long)hart.count, (unsigned long long)traps,
               (unsigned long long)interrupts);
        if (hart.sc_failed_early) append(message, "，处理器的 sc 无故失败 %llu 次",
                                         (unsigned long long)hart.sc_failed_early);
        append(message, "\n");
    }
    if (!quiet) std::fputs(message.c_str(), failed ? stderr : stdout);
    return !failed;
}

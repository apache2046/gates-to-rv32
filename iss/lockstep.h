// lockstep.h —— 逐条对照（lock-step）：处理器每退休一条指令，模拟器也执行一条，两边的退休记录逐个字段比较。
//
// Verilator testbench 的用法（完整的例子：iss/tests/test_lockstep.cpp）：
//
//     Config cfg = Config::platform();          // 或 Config::small()；再按被测处理器改开关：
//     cfg.set_isa("rv32im_zicsr");              //   指令集、cfg.ram_size、cfg.reset_pc、cfg.devices …
//     Lockstep ls(cfg);
//     ls.load("prog.hex");                      // 和处理器装的是同一个文件
//     while (!done) {
//         时钟走一个周期;
//         Retire got;                           // 双发射、乱序的核：按程序次序，每退休一条就 check 一次
//         if (unpack(top->ret.data(), got) && !ls.check(got)) break;    // 不一致：报告已经打印到 stderr
//     }
//     ls.finish();                              // 打印汇总；有过不一致就返回 false
//
// 哪些听处理器的，哪些由模拟器独立算出：
//   * 中断在哪条指令之前进来，听处理器的（intr = 1）；模拟器检查当时中断是不是真的开着。
//   * 从设备地址读到的值，mcycle / cycle / time（和高半）读到的值，mip 里的三根中断线，以处理器的为准。
//   * 其余一切都由模拟器自己算：寄存器、RAM、跳转目标、异常、minstret、别的 CSR……
//   * 设备在处理器那边。模拟器不执行写设备的动作（串口输出不会打印两遍），只核对地址和数据。
// 记录的约定：
//   * 引发异常的指令也要交一份：trap = 1，cause = 异常编号，rd、mem_rmask、mem_wmask 都是 0，
//     next_pc = handler 的入口。
//   * 中断 handler 的第一条指令：intr = 1，cause = 写进 mcause 的值（0x80000007 这样）。
//     被打断的那条指令没有执行，不交记录。两者同时为 1（入口的指令自己又引发异常）时，cause 是异常的。
//   * 没有用到的字段不比：mem_addr 只在有掩码时比；取指访问错误时不比 insn；ebreak 停机时不比 next_pc。
// 报告里的“第 n 条指令”从 1 数起，和 iss --trace、rvsim.py --trace 每行开头的编号相同。
#pragma once
#include "rv32.h"

// 把 rv_pkg::retire_t（packed struct，Verilator 给出一串 32 位字，低位在前）拆成 Retire；返回 valid
bool unpack(const uint32_t* words, Retire& r);

class Lockstep {
public:
    explicit Lockstep(const Config& cfg) : bus(cfg), hart(cfg, bus) {}
    bool load(const std::string& path);          // ELF 会顺便把 pc 设到入口；失败时打印原因，返回 false
    bool check(const Retire& got);               // 核对一条；一致返回 true
    bool finish(const uint32_t* regs = nullptr); // regs 不为空：再核对停机时的 32 个寄存器（没写过的不比）

    Bus bus;                                     // 模拟器的状态随时可以看：ls.hart.x[10]、ls.hart.mstatus …
    Hart hart;                                   // ls.hart.halted：小地图里执行过 ebreak 了
    size_t history = 12;                         // 报告里带上最近多少条指令
    bool check_sources = true;                   // 也比较 rs1、rs2 和读到的值；核里没有记录它们就关掉
    bool quiet = false;                          // 什么都不打印，只用返回值和 message
    bool failed = false;
    std::string message;                         // 报告或汇总的全文
    uint64_t interrupts = 0, traps = 0;

private:
    std::deque<Retire> recent;                   // 最近几条指令
    bool report(uint64_t number, const std::string& what, const Retire& want, const Retire& got);
};

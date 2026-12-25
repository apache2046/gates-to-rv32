// trace.cpp —— 在指令集模拟器上运行一个程序，把它碰过的每一个存储器地址按先后写进文件。
//
//   trace [--all] [--max N] [--isa 名字] 程序.elf -o 文件
//
// 文件里每行一次访问：i 是取指，r 是读（load），w 是写（store），后面是十六进制地址，读写再加上字节数：
//   i 80000040
//   r 80000a10 4
//   w 80000a14 4
// 设备（地址第 31 位是 0：串口、关机口、定时器）不经过 cache，不写进来。
// 程序里有两条空操作标出要量的一段（cpu/bench/runtime/rt.h 的 rt_start / rt_stop）。默认只记这一段，
// --all 从第一条指令记到最后。
#include "rv32.h"

#include <cstdio>
#include <cstdlib>

namespace {
constexpr uint32_t START = 0x00102013, STOP = 0x00202013;      // slti x0, x0, 1 / 2：对处理器是空操作

[[noreturn]] void die(const std::string& why) {
    std::fprintf(stderr, "trace：%s\n", why.c_str());
    std::exit(2);
}
}  // namespace

int main(int argc, char** argv) {
    Config cfg = Config::platform();
    cfg.ram_size = 4 << 20;
    std::string program, out;
    bool all = false;
    uint64_t max = 100'000'000;
    for (int i = 1; i < argc; i++) {
        const std::string opt = argv[i];
        const auto arg = [&]() -> std::string { if (++i >= argc) die(opt + " 后面缺一个参数"); return argv[i]; };
        if (opt == "--all") all = true;
        else if (opt == "--max") max = std::strtoull(arg().c_str(), nullptr, 0);
        else if (opt == "--isa") { if (!cfg.set_isa(arg())) die(std::string("看不懂的指令集名字：") + argv[i]); }
        else if (opt == "-o") out = arg();
        else program = opt;
    }
    if (program.empty() || out.empty()) die("用法：trace [--all] [--max N] [--isa 名字] 程序.elf -o 文件");

    Bus bus(cfg);
    Hart hart(cfg, bus);
    std::string error;
    if (!bus.load_file(program, cfg.ram_base, hart.pc, error)) die(error);
    FILE* f = std::fopen(out.c_str(), "w");
    if (!f) die("写不了 " + out);

    bool recording = all;
    uint64_t instructions = 0, loads = 0, stores = 0;
    while (!bus.finished && !hart.halted && hart.count < max) {
        const Retire& r = hart.step();
        if (r.trap || r.intr) die("程序里出现了异常或中断，地址轨迹不可信");
        if (recording) {
            instructions++;
            std::fprintf(f, "i %08x\n", r.pc);
            const uint32_t mask = r.mem_rmask | r.mem_wmask;
            if (mask && r.mem_addr >> 31) {
                const int size = mask == 1 ? 1 : mask == 3 ? 2 : 4;
                std::fprintf(f, "%c %08x %d\n", r.mem_wmask ? 'w' : 'r', r.mem_addr, size);
                (r.mem_wmask ? stores : loads)++;
            }
        }
        if (r.insn == START && !all) recording = true;
        if (r.insn == STOP && !all) recording = false;
    }
    std::fclose(f);
    if (!hart.error.empty()) die(hart.error);
    if (!bus.finished) die("程序没有停下来");
    if (bus.exit_code) die("程序自己报告失败，代码 " + std::to_string(bus.exit_code));
    std::printf("%s：%llu 条指令，读 %llu 次，写 %llu 次\n", out.c_str(), (unsigned long long)instructions,
                (unsigned long long)loads, (unsigned long long)stores);
    return 0;
}

// teach.cpp —— 教指令集模拟器认识自定义指令，再让它跑一个程序。
//   teach 程序.elf          教过了再跑
//   teach --no 程序.elf     不教就跑：对它来说，dot4 是一条非法指令
#include <cstdio>
#include <string>

#include "custom_model.h"                       // dot4、dot4a、accx 各做什么，就写在这里面
#include "rv32.h"

int main(int argc, char** argv) {
    const std::string program = argv[argc - 1];
    Config cfg = Config::platform();
    cfg.ram_size = 128 << 10;
    if (argc < 3) cfg.custom = CustomModel();   // 教它的就是这一行：碰到 custom-0 的指令，来问这个函数

    Bus bus(cfg);
    Hart hart(cfg, bus);
    std::string error;
    if (argc < 2 || !bus.load_file(program, cfg.ram_base, hart.pc, error)) return std::fprintf(stderr, "%s\n", error.c_str()), 2;
    while (!bus.finished && hart.count < 100'000'000) hart.step();
    std::printf("%s共执行 %llu 条指令，退出码 %d\n", bus.uart_tx.c_str(), (unsigned long long)hart.count, bus.exit_code);
    return bus.finished ? bus.exit_code : 3;
}

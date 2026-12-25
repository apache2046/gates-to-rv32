// model.h —— 仿真里芯片外面的东西：终端、flash、显示器、调试器……每一样是一个 SimModel。
//
// 加一样新的：在 sim/ 里新建一个 .cpp，照下面写，不用改别的文件（Makefile 会把 sim/*.cpp 全部编译进来）：
//
//     #include "model.h"
//     namespace {
//     struct Blinker : SimModel {
//         const char* help() const override { return "  --leds           GPIO 的低 8 位一变就打印\n"; }
//         bool option(const std::string& name, Args&) override { return name == "--leds" && (active = true); }
//         void after(Vsoc_top& top, uint64_t cycle) override { … 看 top.gpio_out … }
//     } blinker;
//     }
//
// 只和某个外设有关的，在文件开头加一行  // build: HAS_VIDEO  ：没有装它的时候就不编译。
//
// 每个时钟周期先调用 before（上升沿之前，改输入引脚），再给上升沿，然后调用 after（看输出）。
// active 为 false 的不调用，所以没有用到的模型不拖慢仿真。
#pragma once
#include <cstdint>
#include <string>
#include <vector>

#include "Vsoc_top.h"

struct Args {                                    // 取命令行选项后面跟着的参数
    int i, argc;
    char** argv;
    std::string next();                          // 没有就报错退出
};

struct SimModel {
    bool active = false;
    SimModel() { all().push_back(this); }
    virtual ~SimModel() = default;
    virtual const char* help() const { return ""; }                      // --help 里自己的那几行
    virtual bool option(const std::string&, Args&) { return false; }     // 认识这个选项就处理它，返回 true
    virtual void start(Vsoc_top&) {}                                     // 复位之后、第一个周期之前
    virtual void before(Vsoc_top&, uint64_t) {}
    virtual void after(Vsoc_top&, uint64_t) {}
    virtual bool finish(Vsoc_top&) { return true; }                      // 结束时；返回 false 表示发现了错误
    static std::vector<SimModel*>& all() {
        static std::vector<SimModel*> list;
        return list;
    }
};

[[noreturn]] void die(const std::string& why);
uint64_t number(const std::string& text);        // 十进制、0x…，末尾可以带 K / M
extern bool stop_requested;                      // 模型想结束仿真，把它设为 true
void type_text(const std::string& keys);         // 替人在串口的键盘上敲这些字（terminal.cpp）；录好的剧本用它

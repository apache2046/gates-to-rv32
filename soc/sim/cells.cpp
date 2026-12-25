// build: HAS_VIDEO
// cells.cpp —— 验收程序的眼睛。画面怎么画随你，它只看每个 8 × 8 的格子正中间那一个像素是什么颜色。
// 顺便量处理器有多忙：程序干活的时候把 GPIO 第 0 位置 1，等的时候置 0，这里数它是 1 的周期。
#include <cstdio>

#include "model.h"

namespace {
struct Cells : SimModel {
    const char* help() const override {
        return "  --cells 文件     每一帧写一行：帧号、收完时的周期、GPIO 第 0 位是 1 的周期数、40 × 30 个格子中心的颜色\n";
    }
    bool option(const std::string& name, Args& a) override {
        if (name != "--cells") return false;
        path = a.next();
        return active = true;
    }
    void start(Vsoc_top&) override {
        if (!(out = std::fopen(path.c_str(), "w"))) die("写不了 " + path);
    }
    void after(Vsoc_top& top, uint64_t cycle) override {
        busy += top.gpio_out & 1;
        if (!top.vga_ce) return;
        if (vs && !top.vga_vsync) {                      // 帧号的数法和 display.cpp 一样：帧同步落下，前面这一帧就收全了
            if (lit) std::fprintf(out, "%u %llu %llu %s\n", ++frame, (unsigned long long)cycle, (unsigned long long)busy, line.c_str());
            std::fflush(out);                            // 验收程序一边跑一边看
            line.clear(), lit = 0, busy = 0;
        }
        vs = top.vga_vsync;
        if (!top.vga_de) return;
        const unsigned x = lit % 640, y = lit / 640;     // 屏幕上放大了一倍，一格是 16 × 16
        if (x % 16 == 8 && y % 16 == 8) {
            char t[8];
            std::snprintf(t, sizeof t, "%06x", unsigned(top.vga_rgb));
            line += t;
        }
        lit++;
    }
    bool finish(Vsoc_top&) override { return std::fclose(out) == 0; }

private:
    std::string path, line;
    FILE* out = nullptr;
    unsigned frame = 0, lit = 0;
    uint64_t busy = 0;
    bool vs = true;
} cells;
}  // namespace

// display.cpp —— 接在 VGA 引脚上的一台显示器。它只看 vga_* 几根线，照 640 × 480 的时序自己数行、数帧，
// 把收到的画面存成 PNG，给每一帧算一个哈希值；还能在指定的帧替人按键（录好的剧本），供自动验收用。
#include <algorithm>
#include <cstdio>
#include <fstream>
#include <map>
#include <set>
#include <sstream>

#include "model.h"
#include "png.h"

namespace {
struct Display : SimModel {
    const char* help() const override {
        return "显示器（硬件要带 HAS_VIDEO=1）\n"
               "  --shots 3,10-12  把这几帧存成 PNG：build/shot-0003.png …；帧从 1 数起，写 all 就是每一帧\n"
               "  --shot-name 名字 换掉文件名里的 build/shot\n"
               "  --small          存 320 × 240 的（软件画的那个大小），不存屏幕上的 640 × 480\n"
               "  --frames N       收完第 N 帧就结束仿真\n"
               "  --play 文件      录好的按键：每行一个帧号和要按的键，例如 120 d；到了那一帧就从串口敲进去\n"
               "  --frame-log 文件 每一帧写一行：帧号、收完时的周期、画面的哈希值\n"
               "  --frame-check 文件  每行是帧号和哈希值，对不上就算失败\n";
    }
    bool option(const std::string& name, Args& a) override {
        if (name == "--shots") want(a.next());
        else if (name == "--shot-name") prefix = a.next();
        else if (name == "--small") small = true;
        else if (name == "--frames") limit = unsigned(number(a.next()));
        else if (name == "--play") read_play(a.next());
        else if (name == "--frame-log") log_path = a.next();
        else if (name == "--frame-check") read_expected(a.next());
        else return false;
        return active = true;
    }
    void start(Vsoc_top&) override {
        if (!log_path.empty() && !(log = std::fopen(log_path.c_str(), "w"))) die("写不了 " + log_path);
        screen.assign(W * H, 0);
    }

    void after(Vsoc_top& top, uint64_t cycle) override {
        if (!top.vga_ce) return;
        h_len++;
        if (hs && !top.vga_hsync) {                                  // hsync 落下：又是一行
            if (locked && h_len != 800) wrong(cycle, "一行的像素数", h_len, 800);
            h_len = 0, v_len++;
        }
        if (vs && !top.vga_vsync) {                                  // vsync 落下：又是一帧。画面在这之前就已经收全了
            if (locked && v_len != 525) wrong(cycle, "一帧的行数", v_len, 525);
            if (locked && lit != W * H) wrong(cycle, "一帧里可见的像素数", lit, W * H);
            if (lit) frame_done(cycle);
            locked = true, v_len = 0, lit = 0;
        }
        if (top.vga_de) {
            if (lit < W * H) screen[lit] = top.vga_rgb;
            lit++;
        }
        hs = top.vga_hsync, vs = top.vga_vsync;
    }

    bool finish(Vsoc_top&) override {
        if (log) std::fclose(log);
        for (const auto& [f, h] : expected)
            if (f > frame) std::printf("FAIL  第 %u 帧还没有出现就结束了\n", f), errors++;
        if (errors == 0 && !expected.empty()) std::printf("显示器：%zu 帧的画面和预期一致\n", expected.size());
        return errors == 0;
    }

private:
    static constexpr unsigned W = 640, H = 480;
    std::vector<uint32_t> screen;
    std::string prefix = "build/shot", log_path;
    std::set<unsigned> shots;
    std::map<unsigned, uint64_t> expected;
    std::multimap<unsigned, std::string> play;
    FILE* log = nullptr;
    unsigned frame = 0, limit = 0, h_len = 0, v_len = 0, lit = 0, errors = 0;
    bool hs = true, vs = true, locked = false, small = false, every = false;

    void wrong(uint64_t cycle, const char* what, unsigned got, unsigned need) {
        if (errors++ < 5) std::printf("显示器：第 %llu 个周期，%s是 %u，应当是 %u\n", (unsigned long long)cycle, what, got, need);
    }
    void frame_done(uint64_t cycle) {
        frame++;
        uint64_t hash = 0xcbf29ce484222325ull;                       // FNV-1a，只看 320 × 240 个画面像素
        bool doubled = true;
        std::vector<uint32_t> half;
        half.reserve(W * H / 4);
        for (unsigned y = 0; y < H; y += 2)
            for (unsigned x = 0; x < W; x += 2) {
                const uint32_t* p = &screen[y * W + x];
                doubled &= p[0] == p[1] && p[0] == p[W] && p[0] == p[W + 1];
                half.push_back(p[0]);
                for (int s = 16; s >= 0; s -= 8) hash = (hash ^ (p[0] >> s & 255)) * 0x100000001b3ull;
            }
        if (!doubled) wrong(cycle, "放大一倍之后，四个像素不一样；帧号", frame, 0);
        if (log) std::fprintf(log, "%u %llu %016llx\n", frame, (unsigned long long)cycle, (unsigned long long)hash);
        if (every || shots.count(frame)) {
            char name[16];
            std::snprintf(name, sizeof name, "-%04u.png", frame);
            if (!png::write(prefix + name, small ? 320 : 640, small ? 240 : 480, small ? half : screen)) die("写不了 " + prefix + name);
        }
        const auto e = expected.find(frame);
        if (e != expected.end() && e->second != hash)
            std::printf("FAIL  第 %u 帧的哈希值是 %016llx，应当是 %016llx\n", frame, (unsigned long long)hash, (unsigned long long)e->second), errors++;
        for (auto [i, end] = play.equal_range(frame); i != end; ++i) type_text(i->second);
        if (limit && frame >= limit) stop_requested = true;
    }

    void want(const std::string& list) {                              // 3,10-12,all
        std::stringstream s(list);
        for (std::string item; std::getline(s, item, ',');) {
            const size_t dash = item.find('-');
            if (item == "all") { every = true; continue; }
            const unsigned a = unsigned(number(item.substr(0, dash))), b = dash == std::string::npos ? a : unsigned(number(item.substr(dash + 1)));
            for (unsigned f = a; f <= b; f++) shots.insert(f);
        }
    }
    static std::ifstream open(const std::string& path) {
        std::ifstream f(path);
        if (!f) die("打不开 " + path);
        return f;
    }
    void read_play(const std::string& path) {
        std::ifstream f = open(path);
        for (std::string line; std::getline(f, line);) {
            std::stringstream s(line);
            unsigned at;
            std::string keys;
            if (line[0] != '#' && s >> at >> keys) play.emplace(at, keys);
        }
    }
    void read_expected(const std::string& path) {
        std::ifstream f = open(path);
        for (std::string line; std::getline(f, line);) {
            std::stringstream s(line);
            unsigned at;
            std::string h;
            if (line[0] != '#' && s >> at >> h) expected[at] = std::stoull(h, nullptr, 16);
        }
    }
} display;
}  // namespace

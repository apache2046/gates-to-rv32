// player.h —— 替你坐在机器前面的那个人。机器还是 sim/main.cpp 里的那一台，这里给它配一双眼睛、一只耳朵、两只手：
// 看三色灯和屏幕，听声音是多少赫兹，按板子上的键，敲键盘。练习的裁判（judge.cpp）和录音（clock.cpp）都用它。
#pragma once
#define main g1_main
#include "../sim/main.cpp"
#undef main

namespace {
struct Wrong { std::string what; };                                // 裁判判了不通过

struct Player {
    Machine m;
    // 声音：记住最近两次变高的时刻。隔得太久就是没有声音
    uint64_t rose = 0, span = 0;
    bool was = false;
    size_t line = 0;                                               // 串口的内容看到哪里了

    static Options with(const std::string& flash, const std::string& sd) {
        Options o;
        o.flash.push_back({flash, 0});
        o.sd = sd;
        o.quiet = true;
        return o;
    }
    explicit Player(const Options& o) : m(o) {
        for (const auto& [file, at] : o.flash) {
            const auto d = read_file(file);
            std::copy(d.begin(), d.end(), m.flash.mem.begin() + at);
        }
        if (!o.sd.empty()) m.sd.mem = read_file(o.sd);
        auto* const t = m.top.get();
        t->btn_up_n_i = t->btn_down_n_i = t->btn_left_n_i = t->btn_right_n_i = t->btn_a_n_i = 1;
        t->uart_rx_i = t->ps2_clk_i = t->ps2_dat_i = t->sd_miso_i = 1;
        t->ext0_i = t->ext1_i = t->ext2_i = t->ext3_i = t->ext4_i = t->ext5_i = 0;
        t->rst_n_i = 0;
        for (int i = 0; i < 100; i++) m.clock();
        t->rst_n_i = 1;
    }

    double now() const { return ms(m.cycle); }
    int led() const { return m.top->led_r_n_oe | m.top->led_g_n_oe << 1 | m.top->led_b_n_oe << 2; }
    double tone() const { return span && m.cycle - rose < 2 * span + 25 ? 25e6 / double(span) : 0; }        // 赫兹，0 = 安静
    void tick() {
        m.clock();
        const bool a = m.top->audio_o;
        if (a && !was) span = m.cycle - rose < 2'500'000 ? m.cycle - rose : 0, rose = m.cycle;              // 低于 10 赫兹的不算声音
        was = a;
    }
    void wait(double t) { for (const uint64_t end = m.cycle + uint64_t(t * 25000); m.cycle < end;) tick(); }
    // 等到条件成立，最多等 limit 毫秒；每 step 个周期看一次
    template <class F> bool until(double limit, F ok, int step = 64) {
        for (const uint64_t end = m.cycle + uint64_t(limit * 25000); m.cycle < end;) {
            for (int i = 0; i < step; i++) tick();
            if (ok()) return true;
        }
        return false;
    }
    bool hear(const std::string& s, double limit) {                // 串口上出现这段文字，从上次看到的地方往后找
        return until(limit, [&] {
            const size_t k = m.serial.got.find(s, line);
            if (k == std::string::npos) return false;
            line = k + s.size();
            return true;
        }, 512);
    }
    bool see(const std::string& s, double limit) {                 // 屏幕上出现这段文字
        uint64_t f = 0;
        return until(limit, [&] {
            if (m.monitor.frames == f) return false;
            f = m.monitor.frames;
            return m.monitor.text().find(s) != std::string::npos;
        }, 512);
    }
    void type(const std::string& s) {                              // 在键盘上敲，敲完才回来
        m.keyboard.type(s);
        until(60'000, [&] { return m.keyboard.idle(); }, 512);
    }
    void press(const char* name, double t) {
        m.buttons(name, true);
        wait(t);
        m.buttons(name, false);
    }
    void boot() {
        if (!hear("Type ? for help.\n", 400) || !hear("> ", 50)) throw Wrong{"监控程序没有起来"};
    }
    std::string screen(int last = 6) const {                       // 屏幕上最后几行有字的
        std::vector<std::string> rows;
        for (int r = 0; r < 25; r++) rows.push_back(m.monitor.row_text(r));
        while (!rows.empty() && rows.back().empty()) rows.pop_back();
        std::string s;
        for (size_t i = rows.size() > size_t(last) ? rows.size() - size_t(last) : 0; i < rows.size(); i++) s += "      │ " + rows[i] + "\n";
        return s;
    }
};

inline std::string say(const char* fmt, ...) {
    char s[600];
    va_list a;
    va_start(a, fmt);
    std::vsnprintf(s, sizeof s, fmt, a);
    va_end(a);
    return s;
}
inline const char* color(int led) {
    static const char* const NAME[8] = {"灭", "红", "绿", "红和绿", "蓝", "红和蓝", "绿和蓝", "三只全亮"};
    return NAME[led & 7];
}
}  // namespace

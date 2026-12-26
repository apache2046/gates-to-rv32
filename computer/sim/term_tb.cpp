// term_tb.cpp —— 终端的测试台：从串口线送字节进去，从 VGA 那头看出来的画面，和参考模型画出来的逐点比较。
// 参考模型是一张 25 × 80 的表，照着“终端应该怎样”直接写的；硬件里是一个圈，靠走来走去。两边想错成一样，很难。
//
//   term_tb [--rounds N] [--seed N] [--font 文件] [--save 目录]        不一样就把两张图都存下来
#include <cstring>
#include <memory>
#include <random>

#include "Vterm.h"
#include "people.h"
#include "verilated.h"

namespace {
constexpr int DIV = 16;                                  // 串口快一点，省时间。一个字节 2560 个周期，比最慢的全屏擦除（2309）还长一点

// ───────────────────────── 参考模型 ─────────────────────────
struct Model {
    struct Cell { uint8_t ch = ' ', color = 7; };
    Cell screen[25][80];
    int row = 0, col = 0, fg = 7, bg = 0;
    bool reverse = false, wrap = false, cursor = true;
    enum { TEXT, ESC, CSI, SKIP } state = TEXT;
    std::string args;
    std::vector<std::string> replies;                    // 应该回答过哪些“光标在这里”

    uint8_t color() const { return uint8_t(reverse ? fg << 4 | bg : bg << 4 | fg); }
    void clear(int from, int to) { for (int i = from; i < to; i++) screen[i / 80][i % 80] = {' ', color()}; }
    void newline() {
        col = 0;
        if (row < 24) { row++; return; }
        std::memmove(screen[0], screen[1], sizeof screen[0] * 24);
        clear(24 * 80, 25 * 80);
    }
    void feed(uint8_t c) {
        switch (state) {
            case TEXT:
                if (c == 8) wrap = false, col -= col > 0;
                else if (c == 9) { if (col < 79) for (col++; col % 8 && col < 79; col++) {} }
                else if (c == 10) wrap = false, newline();
                else if (c == 13) wrap = false, col = 0;
                else if (c == 27) state = ESC;
                else if ((c >= 32 && c < 127) || c >= 0xc0) {
                    if (wrap) newline();
                    screen[row][col] = {uint8_t(c < 128 ? c : 127), color()};
                    wrap = col == 79;
                    col += !wrap;
                }
                break;
            case ESC:
                state = c == '[' ? CSI : c == '(' || c == ')' ? SKIP : TEXT;
                args.clear();
                if (c == 'c') {
                    const auto r = replies;
                    *this = Model();
                    replies = r;
                }
                break;
            case SKIP: state = TEXT; break;
            case CSI:
                if (c == 27) state = ESC;
                else if (c < 0x40 || c >= 127) args += c >= '0' && c <= '?' ? std::string(1, char(c)) : "";
                else state = TEXT, csi(char(c));
        }
    }
    void csi(char last) {
        const bool priv = !args.empty() && args[0] == '?';
        std::vector<int> v(1, 0);
        for (char c : args)
            if (c == ';') v.push_back(0);
            else if (c != '?') v.back() = std::min(v.back() * 10 + c - '0', 999);
        if (priv) { if (v.back() == 25) cursor = last == 'h'; return; }
        const int n = std::max(v[0], 1), here = row * 80 + col;
        switch (last) {
            case 'A': row = std::max(row - n, 0), wrap = false; break;
            case 'B': row = std::min(row + n, 24), wrap = false; break;
            case 'C': col = std::min(col + n, 79), wrap = false; break;
            case 'D': col = std::max(col - n, 0), wrap = false; break;
            case 'H': case 'f':
                row = std::min(n, 25) - 1, col = v.size() > 1 ? std::min(std::max(v[1], 1), 80) - 1 : 0, wrap = false;
                break;
            case 'J': clear(v[0] == 2 ? 0 : here, 2000); break;
            case 'K': clear(here, row * 80 + 80); break;
            case 'm':
                for (int p : v) {
                    if (p == 0) fg = 7, bg = 0, reverse = false;
                    else if (p == 1) fg |= 8;
                    else if (p == 22) fg &= 7;
                    else if (p == 7 || p == 27) reverse = p == 7;
                    else if (p == 39) fg = 7;
                    else if (p == 49) bg = 0;
                    else if (p >= 30 && p <= 37) fg = (fg & 8) | (p - 30);
                    else if (p >= 90 && p <= 97) fg = 8 | (p - 90);
                    else if (p >= 40 && p <= 47) bg = p - 40;
                    else if (p >= 100 && p <= 107) bg = 8 | (p - 100);
                }
                break;
            case 'n':
                if (v[0] == 6) {
                    char s[16];
                    std::snprintf(s, sizeof s, "%02d;%02d", row + 1, col + 1);
                    replies.push_back(s);
                }
        }
    }
};

struct Bench {
    VerilatedContext ctx;
    std::unique_ptr<Vterm> top;
    Monitor monitor;
    Model model;
    uint8_t font[2048];
    uint64_t cycle = 0;
    std::vector<std::string> replies;

    explicit Bench(const std::string& path) : monitor(path) {
        ctx.randReset(2);
        top.reset(new Vterm(&ctx));
        FILE* const f = std::fopen(path.c_str(), "r");
        for (uint8_t& b : font) {
            unsigned v = 0;
            if (std::fscanf(f, "%x", &v) != 1) fault("字库不完整");
            b = uint8_t(v);
        }
        std::fclose(f);
        top->line = 1;
        top->rst = top->prst = 1;
        for (int i = 0; i < 10; i++) clock();
        top->rst = top->prst = 0;
    }
    void clock() {                                       // APB 那一边的时钟慢一半，和变体 F 一样
        top->clk = 0, top->eval();
        top->clk = 1, top->pclk = cycle & 1, top->eval();
        cycle++;
        monitor.clock(top->hs, top->vs, uint8_t(top->r << 4 | top->g << 2 | top->b));
        if (top->ask) {
            char s[16];
            std::snprintf(s, sizeof s, "%02x;%02x", top->row, top->col);   // 行号列号是 BCD，按十六进制打印正好
            replies.push_back(s);
        }
    }
    void send(uint8_t c) {
        const uint32_t bits = uint32_t(c) << 1 | 1u << 9;
        for (int i = 0; i < 10 * 16 * DIV; i++) top->line = bits >> (i / (16 * DIV)) & 1, clock();
        model.feed(c);
    }
    uint32_t apb(bool write, uint32_t addr, uint32_t data) {
        const auto pclock = [&] { clock(); if (cycle & 1) clock(); };      // 走到 pclk 的下一个上升沿之后
        while (cycle & 1) clock();
        top->psel = 1, top->penable = 0, top->pwrite = write, top->paddr = addr, top->pwdata = data, top->pstrb = 15;
        pclock();
        top->penable = 1;
        uint32_t r = 0;
        for (int i = 0;; i++) {
            top->eval();
            const bool done = top->pready;
            r = top->prdata;
            pclock();
            if (done) break;
            if (i > 1500) fault("APB：等了 1500 个周期还没有 pready");      // 终端正在擦屏幕的话，要等它擦完
        }
        top->psel = top->penable = 0;
        pclock();
        return r;
    }

    // 参考画面。光标闪的时候有一半时间看不见，所以两种都算对，blink 说这次应该看哪一种
    std::vector<uint8_t> expected(bool cursor) const {
        static const uint8_t RGB[16] = {0b000000, 0b100000, 0b001000, 0b100100, 0b000010, 0b100010, 0b001010, 0b101010,
                                        0b010101, 0b110101, 0b011101, 0b111101, 0b010111, 0b110111, 0b011111, 0b111111};
        std::vector<uint8_t> px(Monitor::W * Monitor::H);
        for (int r = 0; r < 25; r++)
            for (int c = 0; c < 80; c++) {
                const Model::Cell k = model.screen[r][c];
                const bool here = cursor && model.cursor && r == model.row && c == model.col;
                for (int y = 0; y < 16; y++)
                    for (int x = 0; x < 8; x++) {
                        const bool on = (font[k.ch * 16 + y] >> (7 - x) & 1) != here;
                        px[size_t((40 + r * 16 + y) * 640 + c * 8 + x)] = RGB[on ? k.color & 15 : k.color >> 4];
                    }
            }
        return px;
    }
    void frame() {
        const uint64_t f = monitor.frames;
        while (monitor.frames < f + 2) clock();          // 第一幅可能有一半是以前的
    }
    int with = 0, without = 0;                           // 看见光标几次，没看见几次
    bool compare(const std::string& save) {
        frame();
        const bool a = monitor.shown == expected(true), b = monitor.shown == expected(false);
        with += a, without += b;
        if (a || b) return true;
        if (!save.empty()) {
            monitor.save(save + "/term_got.png");
            monitor.shown = expected(true);
            monitor.save(save + "/term_want.png");
        }
        return false;
    }
};
}  // namespace

int main(int argc, char** argv) {
    int rounds = 60;
    uint32_t seed = 1;
    std::string font = "rtl/font.hex", save;
    for (int i = 1; i + 1 < argc; i += 2) {
        const std::string a = argv[i], v = argv[i + 1];
        if (a == "--rounds") rounds = std::atoi(v.c_str());
        else if (a == "--seed") seed = uint32_t(std::atoi(v.c_str()));
        else if (a == "--font") font = v;
        else if (a == "--save") save = v;
    }
    std::mt19937 rng(seed);
    const auto below = [&](int n) { return int(rng() % uint32_t(n)); };
    uint64_t bytes = 0, cells = 0;
    std::string last;
    try {
        Bench b(font);
        const auto text = [&](const std::string& s) { for (char c : s) b.send(uint8_t(c)), bytes++; last += s; };
        for (int i = 0; i < 2500; i++) b.clock();        // 上电以后先擦一遍屏幕
        if (!b.compare(save)) fault("刚上电的画面不对");
        for (int k = 0; k < rounds; k++) {
            last.clear();
            for (int n = 5 + below(40); n > 0; n--) {
                const int what = below(100);
                char s[40] = "";
                static const int SGR[] = {0, 1, 7, 22, 27, 39, 49, 31, 32, 33, 34, 35, 36, 37, 30, 41, 42, 43, 44, 45, 46, 47, 40,
                                          90, 91, 95, 97, 100, 101, 104, 107, 4, 38};
                if (what < 40) {                         // 一段字，有时候很长，会折行
                    std::string t;
                    for (int m = below(4) ? below(12) : below(200); m >= 0; m--) t += char(32 + below(95));
                    text(t);
                } else if (what < 50) text(below(3) ? "\n" : "\r\n");
                else if (what < 54) text(std::string(size_t(1 + below(30)), '\n'));
                else if (what < 58) text("\t");
                else if (what < 62) text("\b");
                else if (what < 65) text("\r");
                else if (what < 67) text("你好");         // 两个字，六个字节，应该是两个方框
                else if (what < 72) std::snprintf(s, sizeof s, "\033[%d%c", below(100), "ABCD"[below(4)]);
                else if (what < 74) std::snprintf(s, sizeof s, "\033[%c", "ABCDHJKm"[below(8)]);
                else if (what < 80) std::snprintf(s, sizeof s, "\033[%d;%d%c", below(27), below(83), "Hf"[below(2)]);
                else if (what < 81) std::snprintf(s, sizeof s, "\033[%dH", below(27));
                else if (what < 82) std::snprintf(s, sizeof s, "\033[999;999H");
                else if (what < 85) std::snprintf(s, sizeof s, "\033[%cK", '0');
                else if (what < 87) std::snprintf(s, sizeof s, "\033[%cJ", "02"[below(2)]);
                else if (what < 94) std::snprintf(s, sizeof s, "\033[%d;%dm", SGR[below(33)], SGR[below(33)]);
                else if (what < 95) std::snprintf(s, sizeof s, "\033[6n");
                else if (what < 96) std::snprintf(s, sizeof s, "\033[?25%c", "hl"[below(2)]);
                else if (what < 97) std::snprintf(s, sizeof s, "\033[?1049h\033(B\033=");               // 不认识的，整个跳过
                else if (what < 98 && !below(5)) std::snprintf(s, sizeof s, "\033c");
                if (s[0]) text(s);
            }
            for (int i = 0; i < 2500; i++) b.clock();    // 最后一条命令可能还在擦
            if (!b.compare(save)) {
                std::string shown;
                for (char c : last) { char t[8]; std::snprintf(t, sizeof t, c >= 32 && c < 127 ? "%c" : "\\x%02x", uint8_t(c)); shown += t; }
                std::fprintf(stderr, "FAIL  第 %d 轮画面不一样（种子 %u）。最后送的是：\n%s\n", k, seed, shown.c_str());
                return 1;
            }
            if (b.replies != b.model.replies) {
                std::fprintf(stderr, "FAIL  第 %d 轮：问了光标的位置，回答了 %zu 次，应该 %zu 次，最后一次说 %s\n", k, b.replies.size(), b.model.replies.size(),
                             b.replies.empty() ? "（没有）" : b.replies.back().c_str());
                return 1;
            }
            // 处理器直接改字符内存：先让终端复原，画面就从第 0 格开始
            if (k % 8 == 7) {
                text("\033c");
                for (int i = 0; i < 2500; i++) b.clock();
                for (int i = 0; i < 300; i++) {
                    const int at = below(2000);
                    const uint32_t v = rng() & 0xff7f;
                    b.apb(true, uint32_t(at) * 4, v);
                    b.model.screen[at / 80][at % 80] = {uint8_t(v & 127), uint8_t(v >> 8)};
                    const int other = below(2000);
                    const Model::Cell c = b.model.screen[other / 80][other % 80];
                    const uint32_t got = b.apb(false, uint32_t(other) * 4, 0), want = uint32_t(c.color << 8 | c.ch);
                    if (got != want) fault("直接读字符内存，读到的不对：%x", got);
                    cells++;
                }
                if (!b.compare(save)) fault("直接写字符内存以后，画面不对");
                // 两边同时写：终端在擦第 2 行以后的全部，一千多个周期，每个周期都在写；处理器这时候往第 1 行写
                for (int again = 0; again < 4; again++) {
                    text("\033[2;1H\033[J");
                    for (int i = 0; i < 20; i++) {
                        const uint32_t v = rng() & 0xff7f, at = uint32_t(4 * i + below(4));
                        b.apb(true, at * 4, v);
                        b.model.screen[0][at] = {uint8_t(v & 127), uint8_t(v >> 8)};
                    }
                    if (!b.compare(save)) fault("终端正在擦屏幕的时候，处理器写的字丢了");
                }
            }
        }
        for (int i = 0; i < 40; i++) b.compare("");      // 光标要闪：四十幅画面里，看得见的、看不见的都有
        if (b.model.cursor && (b.with < 8 || b.without < 8)) fault("光标不闪");
        std::printf("PASS  term：%d 轮，%llu 个字节，%llu 次直接读写，每一幅画面都和参考模型一样\n", rounds, (unsigned long long)bytes, (unsigned long long)cells);
    } catch (const Fault& f) {
        std::fprintf(stderr, "FAIL  %s\n", f.what.c_str());
        return 1;
    }
    return 0;
}

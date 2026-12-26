// people.h —— 坐在电脑前面的人，和他面前的东西：显示器、键盘，还有 USB 线那头的另一台电脑。
#pragma once
#include <array>
#include <cstdint>
#include <cstdio>
#include <deque>
#include <map>
#include <string>
#include <vector>

#include "memory.h"
#include "png.h"

// ───────────────────────── 显示器 ─────────────────────────
// 它不知道芯片里面数到了哪里，只看两根同步线：行同步的下降沿之后 144 个像素开始有画面，场同步的下降沿之后第 35 行开始有画面。
// 时序不对的话，真的显示器会说“超出范围”，这里报错。
class Monitor {
public:
    static constexpr int W = 640, H = 480;
    std::vector<uint8_t> frame = std::vector<uint8_t>(W * H), shown = std::vector<uint8_t>(W * H);     // 每个像素 6 位：红红绿绿蓝蓝
    uint64_t frames = 0;                                 // 扫完了几幅完整的画面

    explicit Monitor(const std::string& font) {
        FILE* const f = std::fopen(font.c_str(), "r");
        if (!f) fault("打不开字库 font.hex");
        for (int c = 0; c < 128; c++) {
            Glyph g;
            for (uint8_t& row : g) {
                unsigned v;
                if (std::fscanf(f, "%x", &v) != 1) fault("字库不完整");
                row = uint8_t(v);
            }
            if (c >= 32 || !glyphs.count(g)) glyphs[g] = char(c);          // 图形和字母长得一样时，算字母
        }
        std::fclose(f);
    }

    void clock(bool hs, bool vs, uint8_t rgb) {
        h++;
        if (!hs && was_hs) {
            if (lines > 1 && h != 800) fault("显示器：一行有 %u 个像素，应该是 800", unsigned(h));
            h = 0;
            lines++;
            v++;
        }
        if (hs && !was_hs && lines > 1 && h != 96) fault("显示器：行同步宽 %u 个像素，应该是 96", unsigned(h));
        if (!vs && was_vs) {
            if (synced && v != 525) fault("显示器：一场有 %u 行，应该是 525", unsigned(v));
            if (synced) shown = frame, frames++;
            synced = true;
            v = 0;
        }
        if (vs && !was_vs && synced && v != 2) fault("显示器：场同步宽 %u 行，应该是 2", unsigned(v));
        was_hs = hs, was_vs = vs;
        const int x = h - 144, y = v - 35;
        if (x >= 0 && x < W && y >= 0 && y < H) frame[size_t(y * W + x)] = rgb;
        else if (rgb && synced) fault("显示器：消隐期间信号不是黑的");
    }

    // 从画面里认字：每一格 8 × 16 个点里最多两种颜色，和字库对。不是去偷看芯片里的字符内存
    std::string row_text(int row) const {
        std::string s;
        for (int c = 0; c < 80; c++) s += cell(row, c);
        while (!s.empty() && s.back() == ' ') s.pop_back();
        return s;
    }
    std::string text() const {
        std::string s;
        for (int r = 0; r < 25; r++) s += row_text(r) + "\n";
        return s;
    }
    bool save(const std::string& path) const {
        std::vector<uint32_t> px(W * H);
        for (size_t i = 0; i < px.size(); i++) {
            const uint32_t v = shown[i];
            px[i] = (v >> 4) * 0x550000 | (v >> 2 & 3) * 0x5500 | (v & 3) * 0x55;
        }
        return png::write(path, W, H, px);
    }

private:
    using Glyph = std::array<uint8_t, 16>;
    std::map<Glyph, char> glyphs;
    bool was_hs = true, was_vs = true, synced = false;
    int h = 0, v = 0, lines = 0;

    char cell(int row, int col) const {
        const uint8_t* const p = &shown[size_t((40 + row * 16) * W + col * 8)];
        const uint8_t a = p[0];
        uint8_t other = a;
        Glyph g, inv;
        for (int y = 0; y < 16; y++) {
            uint8_t bits = 0;
            for (int x = 0; x < 8; x++) {
                const uint8_t v = p[y * W + x];
                if (v != a) {
                    if (other != a && v != other) return '?';              // 三种颜色：不是字
                    other = v;
                    bits |= uint8_t(0x80 >> x);
                }
            }
            g[size_t(y)] = bits, inv[size_t(y)] = uint8_t(~bits);
        }
        const auto it = glyphs.find(g);
        if (it != glyphs.end()) return it->second;
        const auto jt = glyphs.find(inv);
        return jt != glyphs.end() ? jt->second : '?';
    }
};

// ───────────────────────── PS/2 键盘 ─────────────────────────
// 美式布局，扫描码第 2 套。这张表是照键盘写的，没有用 rtl/keys.txt：两边各写一遍，抄错了才看得出来。
class Keyboard {
public:
    bool clk = true, dat = true;
    static constexpr int HALF = 1000;                    // 半个时钟 40 微秒，合 12.5 kHz

    bool idle() const { return codes.empty() && at < 0; }
    // {up} {down} {left} {right} {esc} {bs} {tab} {enter} {ctrl-c}；其余的字符照原样敲
    void type(const std::string& s) {
        static const std::map<std::string, int> NAMED = {{"up", 0xe075}, {"down", 0xe072}, {"left", 0xe06b}, {"right", 0xe074}, {"esc", 0x76}, {"bs", 0x66},
                                                         {"tab", 0x0d}, {"enter", 0x5a}, {"caps", 0x58}, {"home", 0xe06c}, {"end", 0xe069}, {"del", 0xe071}};
        for (size_t i = 0; i < s.size(); i++) {
            const size_t end = s[i] == '{' ? s.find('}', i) : std::string::npos;
            if (end != std::string::npos) {
                const std::string name = s.substr(i + 1, end - i - 1);
                if (name.rfind("ctrl-", 0) == 0) codes.push_back(0x14), key(name[5]), codes.insert(codes.end(), {0xf0, 0x14});
                else if (NAMED.count(name)) tap(NAMED.at(name));
                else fault("剧本：不认识的键名");
                i = end;
            } else key(s[i]);
        }
    }
    void clock() {
        if (at < 0) {
            if (codes.empty() || ++wait < 5 * HALF) return;                // 两个字节之间歇一会儿
            wait = 0;
            const uint8_t c = codes.front();
            codes.pop_front();
            bits = uint32_t(c) << 1 | uint32_t(!__builtin_parity(c)) << 9 | 1u << 10;
            at = 0;
        }
        const int phase = at % (2 * HALF), n = at / (2 * HALF);
        if (phase == 0) dat = bits >> n & 1;                               // 时钟高的时候换数据
        if (phase == HALF / 2) clk = false;
        if (phase == HALF / 2 + HALF) clk = true;
        if (++at == 22 * HALF) at = -1, dat = true;
    }

private:
    std::deque<uint8_t> codes;
    int at = -1, wait = 0;
    uint32_t bits = 0;

    void tap(int c) {
        for (int up = 0; up < 2; up++) {
            if (c >> 8) codes.push_back(0xe0);
            if (up) codes.push_back(0xf0);
            codes.push_back(uint8_t(c));
        }
    }
    void key(char ch) {
        static const char* const ROWS[4] = {"`1234567890-=\\", "qwertyuiop[]", "asdfghjkl;'", "zxcvbnm,./"};
        static const char* const SHIFTED[4] = {"~!@#$%^&*()_+|", "QWERTYUIOP{}", "ASDFGHJKL:\"", "ZXCVBNM<>?"};
        static const std::vector<int> CODES[4] = {{0x0e, 0x16, 0x1e, 0x26, 0x25, 0x2e, 0x36, 0x3d, 0x3e, 0x46, 0x45, 0x4e, 0x55, 0x5d},
                                                  {0x15, 0x1d, 0x24, 0x2d, 0x2c, 0x35, 0x3c, 0x43, 0x44, 0x4d, 0x54, 0x5b},
                                                  {0x1c, 0x1b, 0x23, 0x2b, 0x34, 0x33, 0x3b, 0x42, 0x4b, 0x4c, 0x52},
                                                  {0x1a, 0x22, 0x21, 0x2a, 0x32, 0x31, 0x3a, 0x41, 0x49, 0x4a}};
        if (ch == ' ') return tap(0x29);
        if (ch == '\n') return tap(0x5a);
        for (int r = 0; r < 4; r++) {
            const std::string low = ROWS[r], high = SHIFTED[r];
            if (const size_t i = low.find(ch); i != std::string::npos) return tap(CODES[r][i]);
            if (const size_t i = high.find(ch); i != std::string::npos) {
                codes.push_back(0x12);
                tap(CODES[r][i]);
                codes.push_back(0xf0), codes.push_back(0x12);
                return;
            }
        }
        fault("键盘上没有这个字符：%02x", unsigned(uint8_t(ch)));
    }
};

// ───────────────────────── USB 线那头的电脑 ─────────────────────────
// 38 400 波特，一位 651 个周期。芯片用整数分频，实际是 39 062，两边差 1.7%：真的线路就是这样
class Serial {
public:
    static constexpr int BIT = 651;
    bool to_chip = true;
    std::string got;                                     // 芯片到现在为止说过的全部
    std::deque<uint8_t> queue;                           // 还没有送出去的
    uint64_t bad = 0;

    void clock(bool from_chip) {
        // 收：找到起始位，在每一位的正中间看一次
        if (rx < 0) {
            if (!from_chip) rx = 0, rx_bits = 0;
        } else {
            rx++;
            if (rx % BIT == BIT / 2) {
                const int k = rx / BIT;
                if (k == 0 && from_chip) rx = -1;
                else if (k >= 1 && k <= 8) rx_bits |= uint32_t(from_chip) << (k - 1);
                else if (k == 9) {
                    if (from_chip) got += char(rx_bits); else bad++;
                    rx = -1;
                }
            }
        }
        // 发
        if (tx < 0) {
            if (queue.empty()) return;
            tx_bits = uint32_t(queue.front()) << 1 | 1u << 9;
            queue.pop_front();
            tx = 0;
        }
        to_chip = tx_bits >> (tx / BIT) & 1;
        if (++tx == 10 * BIT) tx = -1, to_chip = true;
    }

private:
    int rx = -1, tx = -1;
    uint32_t rx_bits = 0, tx_bits = 0;
};

// eyes.h —— 从收下来的画面里认字：哪一格是什么字、字色和底色是什么。和 sim/people.h 的办法一样，只是高度随便，还能说出颜色。
#pragma once
#include <array>
#include <fstream>
#include <map>
#include <string>
#include <vector>

struct Eyes {
    struct Cell { int ch = -1; uint8_t ink = 0, ground = 0; };     // 颜色是 6 位：红红绿绿蓝蓝。ch = −1：不认得
    std::map<std::array<uint8_t, 16>, int> glyphs;

    explicit Eyes(const std::string& font) {
        std::ifstream f(font);
        for (int c = 0; c < 128; c++) {
            std::array<uint8_t, 16> g;
            for (uint8_t& row : g) { unsigned v = 0; f >> std::hex >> v; row = uint8_t(v); }
            if (c >= 32 || !glyphs.count(g)) glyphs[g] = c;        // 图形和字母长得一样时，算字母
        }
    }
    Cell cell(const std::vector<uint8_t>& px, int y0, int col) const {        // y0：从画面的第几条线起
        std::array<uint8_t, 16> g, inv;
        Cell c;
        c.ground = c.ink = px[size_t(y0 * 640 + col * 8)];
        for (int y = 0; y < 16; y++) {
            uint8_t bits = 0;
            for (int x = 0; x < 8; x++) {
                const uint8_t v = px[size_t((y0 + y) * 640 + col * 8 + x)];
                if (v != c.ground) bits |= uint8_t(0x80 >> x), c.ink = v;
            }
            g[size_t(y)] = bits, inv[size_t(y)] = uint8_t(~bits);
        }
        const auto a = glyphs.find(g), b = glyphs.find(inv);
        if (a != glyphs.end()) c.ch = a->second;
        else if (b != glyphs.end()) c.ch = b->second, std::swap(c.ink, c.ground);
        return c;
    }
    std::string row(const std::vector<uint8_t>& px, int y0) const {
        std::string s;
        for (int c = 0; c < 80; c++) {
            const int ch = cell(px, y0, c).ch;
            s += ch < 0 ? '?' : ch < 32 ? '*' : char(ch);
        }
        while (!s.empty() && s.back() == ' ') s.pop_back();
        return s;
    }
};

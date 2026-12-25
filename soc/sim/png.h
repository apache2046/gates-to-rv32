// png.h —— 把一幅画面写成 PNG 文件，不用任何外部的库。
// 颜色不超过 256 种就存成调色板图。压缩是 deflate 里最简单的一种：固定的 Huffman 码，加上“和前面某处相同就只写距离和长度”。
#pragma once
#include <array>
#include <cstdint>
#include <cstdio>
#include <map>
#include <string>
#include <vector>

namespace png {
using Bytes = std::vector<uint8_t>;

struct BitWriter {                               // deflate 从每个字节的低位往高位填
    Bytes& out;
    uint32_t acc = 0;
    int n = 0;
    void put(uint32_t v, int bits) {
        for (acc |= v << n, n += bits; n >= 8; acc >>= 8, n -= 8) out.push_back(uint8_t(acc));
    }
    void code(uint32_t v, int bits) {            // Huffman 码要倒过来，高位先走
        uint32_t r = 0;
        for (int i = 0; i < bits; i++) r |= (v >> i & 1) << (bits - 1 - i);
        put(r, bits);
    }
    void symbol(int s) {                         // 字面量和长度共用的那张固定码表（RFC 1951，3.2.6）
        if (s < 144) code(0x30 + s, 8);
        else if (s < 256) code(0x190 + s - 144, 9);
        else if (s < 280) code(s - 256, 7);
        else code(0xc0 + s - 280, 8);
    }
    void flush() { if (n) out.push_back(uint8_t(acc)), acc = 0, n = 0; }
};

inline Bytes deflate(const Bytes& in) {
    static const int LEN[] = {3, 4, 5, 6, 7, 8, 9, 10, 11, 13, 15, 17, 19, 23, 27, 31, 35, 43, 51, 59, 67, 83, 99, 115, 131, 163, 195, 227, 258};
    static const int DIST[] = {1, 2, 3, 4, 5, 7, 9, 13, 17, 25, 33, 49, 65, 97, 129, 193, 257, 385, 513, 769, 1025, 1537, 2049, 3073, 4097, 6145, 8193, 12289, 16385, 24577};
    Bytes out = {0x78, 0x01};                    // zlib 的头两个字节
    BitWriter w{out};
    w.put(1, 1), w.put(1, 2);                    // 最后一块；固定 Huffman 码
    std::vector<int> head(1 << 15, -1), prev(in.size(), -1);
    const auto hash = [&](size_t i) { return (in[i] * 2654435761u ^ in[i + 1] * 40503u * 257u ^ in[i + 2] * 65599u) >> 7 & 0x7fff; };
    const auto enter = [&](size_t i) { if (i + 2 < in.size()) { int& h = head[hash(i)]; prev[i] = h; h = int(i); } };
    for (size_t i = 0; i < in.size();) {
        int best = 0, dist = 0;
        if (i + 2 < in.size())
            for (int c = head[hash(i)], tries = 64; c >= 0 && int(i) - c <= 32768 && tries--; c = prev[size_t(c)]) {
                int n = 0;
                while (n < 258 && i + size_t(n) < in.size() && in[size_t(c + n)] == in[i + size_t(n)]) n++;
                if (n > best) best = n, dist = int(i) - c;
            }
        if (best < 3) { w.symbol(in[i]); enter(i++); continue; }
        int l = 28, d = 29;
        while (LEN[l] > best) l--;
        while (DIST[d] > dist) d--;
        w.symbol(257 + l);
        if (l >= 8 && l < 28) w.put(uint32_t(best - LEN[l]), l / 4 - 1);
        w.code(uint32_t(d), 5);
        if (d >= 4) w.put(uint32_t(dist - DIST[d]), d / 2 - 1);
        for (int k = 0; k < best; k++) enter(i++);
    }
    w.symbol(256);
    w.flush();
    uint32_t a = 1, b = 0;                       // Adler-32
    for (uint8_t v : in) a = (a + v) % 65521, b = (b + a) % 65521;
    for (uint32_t v : {b >> 8, b, a >> 8, a}) out.push_back(uint8_t(v));
    return out;
}

inline void chunk(FILE* f, const char* type, const Bytes& body) {
    uint32_t crc = ~0u;
    const auto eat = [&](uint8_t v) { crc ^= v; for (int k = 0; k < 8; k++) crc = crc >> 1 ^ (crc & 1 ? 0xedb88320u : 0); };
    const auto be32 = [&](uint32_t v) { for (int s = 24; s >= 0; s -= 8) std::fputc(int(v >> s & 255), f); };
    be32(uint32_t(body.size()));
    for (int i = 0; i < 4; i++) std::fputc(type[i], f), eat(uint8_t(type[i]));
    for (uint8_t v : body) std::fputc(v, f), eat(v);
    be32(~crc);
}

inline bool write(const std::string& path, int w, int h, const std::vector<uint32_t>& rgb) {      // rgb：每个像素 0xRRGGBB
    FILE* const f = std::fopen(path.c_str(), "wb");
    if (!f) return false;
    std::map<uint32_t, uint8_t> index;
    Bytes palette;
    for (uint32_t c : rgb) {
        if (index.count(c)) continue;
        if (index.size() == 256) { index.clear(); break; }
        const uint8_t at = uint8_t(index.size());
        index[c] = at;
        for (int s = 16; s >= 0; s -= 8) palette.push_back(uint8_t(c >> s));
    }
    const bool indexed = !index.empty();
    Bytes raw;
    for (int y = 0; y < h; y++) {
        raw.push_back(0);                        // 每行开头一个字节：这一行不做滤波
        for (int x = 0; x < w; x++) {
            const uint32_t c = rgb[size_t(y * w + x)];
            if (indexed) raw.push_back(index[c]);
            else for (int s = 16; s >= 0; s -= 8) raw.push_back(uint8_t(c >> s));
        }
    }
    const auto be = [](int v) { return std::array<uint8_t, 4>{uint8_t(v >> 24), uint8_t(v >> 16), uint8_t(v >> 8), uint8_t(v)}; };
    Bytes head;
    for (int v : {w, h}) for (uint8_t b : be(v)) head.push_back(b);
    for (int v : {8, indexed ? 3 : 2, 0, 0, 0}) head.push_back(uint8_t(v));
    std::fwrite("\x89PNG\r\n\x1a\n", 1, 8, f);
    chunk(f, "IHDR", head);
    if (indexed) chunk(f, "PLTE", palette);
    chunk(f, "IDAT", deflate(raw));
    chunk(f, "IEND", {});
    return std::fclose(f) == 0;
}
}  // namespace png

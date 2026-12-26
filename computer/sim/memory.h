// memory.h —— 板子上三样存东西的器件，C++ 模型：flash、PSRAM、存储卡。它们只看引脚，每半个时钟周期动一下。
// 时序查得最严的那一份是 parts/ 里的 Verilog 模型；这里要的是快，只查“说的话对不对”，加上 PSRAM 的 8 微秒。
#pragma once
#include <cstdint>
#include <cstdio>
#include <cstdlib>
#include <deque>
#include <string>
#include <vector>

struct Fault { std::string what; };                     // 模型发现了违规，抛出来，主程序报告时刻
[[noreturn]] inline void fault(const char* fmt, unsigned v = 0) {
    char s[200];
    std::snprintf(s, sizeof s, fmt, v);
    throw Fault{s};
}

// ───────────────────────── flash：W25Q128JV ─────────────────────────
class Flash {
public:
    std::vector<uint8_t> mem = std::vector<uint8_t>(16u << 20, 0xff);
    uint8_t out = 0, oe = 0;                            // 现在往四根线上送什么、送哪几根
    uint64_t commands = 0, busy_cycles = 2000;          // 擦、写要忙多少个半周期。真的要几十毫秒，仿真里等不起

    void step(uint64_t now, bool cs_n, bool sck, uint8_t io) {
        if (cs_n != was_cs) {
            was_cs = cs_n;
            if (cs_n) finish(now); else n = 0, count = 0;
            oe = 0;
        } else if (!cs_n && sck != was_sck) {
            if (sck) rise(now, io); else fall(now);
        }
        was_sck = sck;
    }

private:
    bool was_cs = true, was_sck = false, asleep = true, wel = false;      // 一开始就当它睡着：配置 FPGA 的电路会这么做
    int n = 0;
    uint8_t op = 0;
    uint32_t addr = 0, count = 0;
    uint64_t busy = 0;
    uint8_t page[256];

    int data_from() const {
        switch (op) {
            case 0x03: return 32;
            case 0x0b: return 40;
            case 0xeb: return 20;
            case 0x05: case 0x9f: return 8;
            default: return 1 << 30;
        }
    }
    void rise(uint64_t now, uint8_t io) {
        n++;
        if (n <= 8) {
            op = uint8_t(op << 1 | (io & 1));
            if (!(io & 8)) fault("flash：单线命令期间 IO3（HOLD）是低电平");
            if (n < 8) return;
            commands++;
            addr = 0;
            if (asleep && op != 0xab) fault("flash：还在省电状态里，就来了命令 %02x", op);
            if (now < busy && op != 0x05) fault("flash：还在擦或者写，就来了命令 %02x", op);
            switch (op) {
                case 0x03: case 0x0b: case 0xeb: case 0x9f: case 0x05: case 0x06: case 0x04:
                case 0x02: case 0x20: case 0xab: case 0xb9: case 0x66: case 0x99: return;
                default: fault("flash：不认识的命令 %02x", op);
            }
        }
        if (op == 0xeb) {
            if (n <= 14) addr = addr << 4 | io;
            else if (n == 15 && io != 0xf) fault("flash：EB 的模式位应当是 Fx");
        } else if (n <= 32) {
            addr = addr << 1 | (io & 1);
        } else if (op == 0x02) {
            uint8_t& b = page[count >> 3 & 255];
            b = uint8_t(b << 1 | (io & 1));
            count++;
        }
    }
    void fall(uint64_t now) {
        const int from = data_from();
        if (n < from) return;
        const uint32_t k = uint32_t(n - from);
        if (op == 0xeb) {
            const uint8_t b = mem[(addr + (k >> 1)) & 0xffffff];
            oe = 0xf;
            out = k & 1 ? b & 15 : b >> 4;
        } else {
            const uint8_t b = op == 0x05   ? uint8_t(wel << 1 | (now < busy))
                              : op == 0x9f ? uint8_t(0xef4018 >> 8 * (2 - (k >> 3) % 3))
                                           : mem[(addr + (k >> 3)) & 0xffffff];
            oe = 2;
            out = uint8_t((b >> (7 - (k & 7)) & 1) << 1);
        }
    }
    void finish(uint64_t now) {
        if (n < 8) return;
        if (op == 0xab) asleep = false;
        else if (op == 0xb9) asleep = true;
        else if (op == 0x06) wel = true;
        else if (op == 0x04) wel = false;
        else if (op == 0x20 || op == 0x02) {
            if (!wel) fault("flash：没有先发 06，就来了命令 %02x", op);
            if (n < 32) fault("flash：命令 %02x 的地址没有送完", op);
            if (op == 0x20) for (uint32_t i = 0; i < 4096; i++) mem[(addr & 0xfff000) + i] = 0xff;
            else for (uint32_t i = 0; i < count >> 3 && i < 256; i++) mem[(addr & 0xffff00) | ((addr + i) & 255)] &= page[i];
            wel = false;
            busy = now + busy_cycles;
        }
    }
};

// ───────────────────────── PSRAM：APS6404L ─────────────────────────
class Psram {
public:
    std::vector<uint8_t> mem = std::vector<uint8_t>(8u << 20);
    uint8_t out = 0, oe = 0;
    uint64_t commands = 0, longest = 0;                 // 片选最长低了多少个半周期

    Psram() { uint32_t x = 12345; for (uint8_t& b : mem) x ^= x << 13, x ^= x >> 17, x ^= x << 5, b = uint8_t(x); }      // 上电时是乱的
    void step(uint64_t now, bool cs_n, bool sck, uint8_t io) {
        if (cs_n != was_cs) {
            was_cs = cs_n;
            if (cs_n) {
                if (now - t_low > longest) longest = now - t_low;
                if (now - t_low > 400) fault("PSRAM：片选低了超过 8 微秒，里面的数据开始丢了");
                finish();
            } else {
                if (now < 7500) fault("PSRAM：上电还不到 150 微秒，就来选它");
                t_low = now, n = 0, op = 0;
            }
            oe = 0;
        } else if (!cs_n && sck != was_sck) {
            if (sck) rise(io); else if (reading && n >= 14) {
                const uint32_t k = uint32_t(n - 14);
                const uint8_t b = mem[(addr + (k >> 1)) & 0x7fffff];
                oe = 0xf;
                out = k & 1 ? b & 15 : b >> 4;
            }
        }
        was_sck = sck;
    }

private:
    bool was_cs = true, was_sck = false, qpi = false, reading = false, writing = false, rst_en = false, was_reset = false;
    int n = 0;
    uint8_t op = 0, hi = 0;
    uint32_t addr = 0;
    uint64_t t_low = 0;

    void rise(uint8_t io) {
        n++;
        if (!qpi) {
            if (n <= 8) op = uint8_t(op << 1 | (io & 1));
            return;
        }
        if (n <= 2) {
            op = uint8_t(op << 4 | io);
            if (n == 2) {
                commands++;
                reading = op == 0xeb, writing = op == 0x38, addr = 0;
                if (!reading && !writing && op != 0xf5 && op != 0x66 && op != 0x99) fault("PSRAM：不认识的命令 %02x", op);
            }
        } else if (n <= 8) addr = addr << 4 | io;
        else if (writing) {
            if (n & 1) hi = io;
            else mem[(addr + uint32_t(n - 10) / 2) & 0x7fffff] = uint8_t(hi << 4 | io);
        }
    }
    void finish() {
        reading = writing = false;
        if (n != (qpi ? 2 : 8)) return;                 // SPI 模式里只来了两个时钟：不成命令，不理会
        if (op == 0x66) rst_en = true;
        else if (op == 0x99 && rst_en) qpi = false, was_reset = true;
        else if (op == 0x35) { if (!was_reset) fault("PSRAM：还没有复位，就来了命令 35"); qpi = true; }
        else if (op == 0xf5) qpi = false;
        if (op != 0x66) rst_en = false;
    }
};

// ───────────────────────── 存储卡，SPI 模式 ─────────────────────────
class SdCard {
public:
    std::vector<uint8_t> mem;                           // 空 = 没有插卡
    bool miso = true;
    uint64_t reads = 0, writes = 0;

    void step(bool cs_n, bool sck, bool mosi) {
        if (mem.empty()) return;
        if (cs_n) {
            if (sck && !was_sck) warmup++;
            miso = true, bits = 0, have = 0, out.clear(), sending = 0xff;
        } else if (sck && !was_sck) {                   // 上升沿收一位
            in = uint8_t(in << 1 | mosi);
            if (++bits == 8) {
                bits = 0;
                take(in);
                sending = 0xff;
                if (!out.empty()) sending = out.front(), out.pop_front();
            }
        } else if (!sck && was_sck) miso = sending >> (7 - bits) & 1;      // 下降沿换下一位
        was_sck = sck;
    }

private:
    bool was_sck = false, app = false, ready = false;
    int bits = 0, have = 0, warmup = 0, asked = 0;
    uint8_t in = 0, sending = 0xff, cmd[6];
    std::deque<uint8_t> out;
    enum { COMMAND, TOKEN, BLOCK } mode = COMMAND;
    uint32_t at = 0;
    std::vector<uint8_t> block;

    static uint8_t crc7(const uint8_t* p, int n) {
        uint8_t c = 0;
        for (int i = 0; i < n; i++)
            for (int b = 7; b >= 0; b--) c = uint8_t((c << 1) ^ (((c >> 6 ^ p[i] >> b) & 1) ? 0x09 : 0)) & 0x7f;
        return uint8_t(c << 1 | 1);
    }
    static uint16_t crc16(const uint8_t* p, size_t n) {
        uint16_t c = 0;
        while (n--) { c ^= uint16_t(*p++ << 8); for (int b = 0; b < 8; b++) c = uint16_t(c << 1 ^ (c & 0x8000 ? 0x1021 : 0)); }
        return c;
    }
    void say(std::initializer_list<int> l) { for (int v : l) out.push_back(uint8_t(v)); }
    void take(uint8_t b) {
        if (mode == TOKEN) {
            if (b == 0xfe) mode = BLOCK, block.clear();
            return;
        }
        if (mode == BLOCK) {
            block.push_back(b);
            if (block.size() == 514) {
                for (size_t i = 0; i < 512; i++) mem[size_t(at) * 512 + i] = block[i];
                writes++;
                say({0x05, 0, 0, 0, 0, 0});             // 收下了，然后忙一会儿
                mode = COMMAND;
            }
            return;
        }
        if (have == 0 && (b & 0xc0) != 0x40) return;    // 命令的第一个字节以 01 开头
        cmd[have++] = b;
        if (have < 6) return;
        have = 0;
        const int c = cmd[0] & 63;
        const uint32_t arg = uint32_t(cmd[1]) << 24 | uint32_t(cmd[2]) << 16 | uint32_t(cmd[3]) << 8 | cmd[4];
        if ((c == 0 || c == 8) && cmd[5] != crc7(cmd, 5)) fault("存储卡：命令 %u 的 CRC 不对", unsigned(c));
        if (c == 0 && warmup < 74) fault("存储卡：上电以后只空走了 %u 个时钟，要 74 个", unsigned(warmup));
        const bool acmd = app;
        app = false;
        say({0xff});                                    // 想一会儿再回答
        const int idle = ready ? 0 : 1;
        if (c == 0) ready = false, asked = 0, say({1});
        else if (c == 8) say({idle, 0, 0, 1, int(cmd[4])});
        else if (c == 55) app = true, say({idle});
        else if (c == 41 && acmd) { ready = ++asked >= 3; say({ready ? 0 : 1}); }
        else if (!ready) say({5});
        else if (c == 58) say({0, 0xc0, 0xff, 0x80, 0});               // 初始化完了，用扇区号
        else if (c == 16) say({0});
        else if ((c == 17 || c == 24) && size_t(arg) * 512 + 512 > mem.size()) say({0x20});
        else if (c == 17) {
            say({0, 0xff, 0xff, 0xff, 0xfe});
            const uint8_t* p = &mem[size_t(arg) * 512];
            for (int i = 0; i < 512; i++) out.push_back(p[i]);
            const uint16_t crc = crc16(p, 512);
            say({crc >> 8, crc & 255});
            reads++;
        } else if (c == 24) say({0}), at = arg, mode = TOKEN;
        else say({4});
    }
};

inline std::vector<uint8_t> read_file(const std::string& path) {
    FILE* const f = std::fopen(path.c_str(), "rb");
    if (!f) {
        std::fprintf(stderr, "打不开 %s\n", path.c_str());
        std::exit(2);
    }
    std::vector<uint8_t> d;
    uint8_t buf[65536];
    for (size_t n; (n = std::fread(buf, 1, sizeof buf, f)) > 0;) d.insert(d.end(), buf, buf + n);
    std::fclose(f);
    return d;
}

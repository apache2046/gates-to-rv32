// busmodel.h —— core_sys 总线另一头的存储器和设备，给 Verilator 测试台用。
//
// 存储器的内容和设备直接借用 ISS 的 Bus 类（iss/rv32.h）：一份归处理器用，
// 另一份在逐条对照的 ISS 里。
// 这里只管时间和规矩：
//   · latency：从请求被接受，到第一个应答，隔几个周期（至少 1）；可以是一个范围，每次随机取
//   · 反压：a_ready、w_ready 随机为 0，应答之间随机空几个周期
//   · 检查处理器有没有违反总线约定；违反就记下原因，由测试台报告
// 故意挑“合法但最刁钻”的时刻：读存储器的内容取自请求被接受的那一刻，写要到给出应答时才生效。
// 处理器如果没有等应答就以为写好了，这里会让它读到旧值。
#pragma once
#include <cstdio>
#include <cstring>

#include "rv32.h"

struct Rng {                                     // xorshift：快，而且同一个种子永远同一串
    uint64_t s;
    explicit Rng(uint64_t seed)
        : s(seed * 0x9e3779b97f4a7c15ull ^ 0x2545f4914f6cdd1dull) { if (!s) s = 1; next(); next(); }
    uint32_t next() { s ^= s << 13, s ^= s >> 7, s ^= s << 17; return uint32_t(s >> 24); }
    uint32_t below(uint32_t n) { return uint32_t(uint64_t(next()) * n >> 32); }          // 0 – n-1
    // lo – hi，两头都算
    int range(int lo, int hi) { return lo + int(below(uint32_t(hi - lo + 1))); }
    bool chance(double p) { return next() < p * 4294967296.0; }
};

struct BusTiming {
    int lat_min = 1, lat_max = 1;                // 请求被接受 → 第一个应答
    double busy = 0;                             // 每个周期不肯接受请求 / 写数据的概率
    double gap = 0;                              // 两个应答之间空一个周期的概率
};

// 处理器对设备区做过的一次读写，用来核对“不多不少，次序不变”
struct DeviceAccess {
    bool write, err;
    uint32_t addr, data, strb;
};

class BusPort {
public:
    // 处理器 → 存储器（每个周期由测试台从 Verilator 模型上抄过来）
    bool a_valid = false, a_write = false, w_valid = false, w_last = false, r_ready = true;
    uint32_t a_addr = 0, a_len = 0, w_data = 0, w_strb = 0;
    // 存储器 → 处理器
    bool a_ready = true, w_ready = true, r_valid = false, r_err = false, r_last = false;
    uint32_t r_data = 0;

    BusTiming timing;
    const char* violation = nullptr;             // 第一次违反约定的说明
    std::deque<DeviceAccess>* device_log = nullptr;
    bool ram_only = false;                       // 取指口：设备区里没有指令，一律报错
    std::function<uint32_t(uint32_t)> other_read;                         // Device::OTHER 读出什么
    // 地址、数据、写哪几个字节
    std::function<void(uint32_t, uint32_t, uint32_t)> other_write;
    uint64_t reads = 0, writes = 0;              // 事务有几次
    uint64_t read_bursts = 0, write_bursts = 0;  // 其中不止一个字的

    BusPort(const char* name, Bus& bus, Rng& rng) : name(name), bus(bus), rng(rng) {}
    void reset() {
        state = IDLE;
        a_ready = w_ready = true;
        r_valid = had_a = had_w = got_a = false;
        beats.clear();
        w_done = false;
        violation = nullptr;
    }

    // 时钟沿：输入是沿之前稳定下来的信号
    void clock() {
        check_rules();
        // 应答被收走
        if (r_valid && r_ready) {
            r_valid = false;
            if (r_last) state = IDLE, got_a = false;
            // 2：下面马上会减 1
            else if (state == READING) wait = rng.chance(timing.gap) ? 2 : 0;
        }
        // 写数据可以比请求先到
        if (w_valid && w_ready) {
            beats.push_back({w_data, w_strb});
            if (w_last) w_done = true;
        }
        if (a_valid && a_ready) {
            got_a = true;
            addr = a_addr, len = a_len, write = a_write;
            wait = rng.range(timing.lat_min, timing.lat_max);
            if (write) writes++, write_bursts += len > 0;
            else reads++, read_bursts += len > 0;
            state = write ? WRITING : READING;
            beat = 0;
            if (!write) fetch_data();
        }
        if (state == WRITING && w_done && got_a) {
            if (beats.size() != len + 1) fail("写数据的个数和 a_len 不符");
            state = RESPONDING;
            wait = rng.range(timing.lat_min, timing.lat_max);
        }
        // 给出下一个应答
        if (!r_valid && (state == READING || state == RESPONDING)) {
            if (wait > 0) wait--;
            if (wait == 0) respond();
        }
        const bool idle = state == IDLE;
        a_ready = idle && !rng.chance(timing.busy);
        w_ready = (idle || state == WRITING) && !w_done && !rng.chance(timing.busy);
    }

private:
    enum State { IDLE, READING, WRITING, RESPONDING } state = IDLE;
    struct Beat { uint32_t data, strb; };
    const char* name;
    Bus& bus;
    Rng& rng;
    std::vector<Beat> beats;                     // 收到的写数据
    std::vector<uint32_t> data;                  // 要送出的读数据
    std::vector<bool> errs;
    bool got_a = false, w_done = false, write = false;
    uint32_t addr = 0, len = 0, beat = 0;
    int wait = 0;
    // 上个周期的样子，查“等待期间不许变”
    bool had_a = false, had_w = false, old_write = false, old_last = false;
    uint32_t old_addr = 0, old_len = 0, old_data = 0, old_strb = 0;

    void fail(const char* why) { if (!violation) violation = why; }

    void check_rules() {
        if (had_a && !a_valid) fail("a_valid 还没有被接受就撤回了");
        else if (had_a && (a_addr != old_addr || a_len != old_len || a_write != old_write))
            fail("等待 a_ready 期间，请求的内容变了");
        if (had_w && !w_valid) fail("w_valid 还没有被接受就撤回了");
        else if (had_w && (w_data != old_data || w_strb != old_strb || w_last != old_last))
            fail("等待 w_ready 期间，写数据变了");
        if (a_valid && state != IDLE) fail("上一次事务还没有结束，又发了请求");
        if (a_valid) {
            const uint32_t bytes = 4 * (a_len + 1);
            if (a_len && ((bytes & (bytes - 1)) || (a_addr & (bytes - 1))))
                fail("burst 没有对齐到自己的长度");
            if (a_len && !(a_addr >> 31)) fail("对设备区发了 burst");
        }
        had_a = a_valid && !a_ready, had_w = w_valid && !w_ready;
        old_addr = a_addr, old_len = a_len, old_write = a_write;
        old_data = w_data, old_strb = w_strb, old_last = w_last;
    }

    uint32_t read_word(uint32_t at, bool& err) {
        err = false;
        uint32_t v = 0;
        if (bus.in_ram(at & ~3u, 4)) {
            std::memcpy(&v, bus.at(at & ~3u), 4);
        } else if (const Device* d = ram_only ? nullptr : bus.device(at)) {
            // 设备看得到确切的字节地址；数据放在它自己的字节位置上
            v = (d->kind == Device::OTHER ? (other_read ? other_read(at) : 0) : bus.read(*d, at))
                << 8 * (at & 3);
        } else {
            err = true;
        }
        return v;
    }

    void fetch_data() {
        data.clear(), errs.clear();
        for (uint32_t i = 0; i <= len; i++) {
            bool err;
            data.push_back(read_word(addr + 4 * i, err));
            errs.push_back(err);
            if (device_log && !(addr >> 31))
                device_log->push_back({false, err, addr, data.back() >> 8 * (addr & 3), 0});
        }
    }

    void respond() {
        r_valid = true;
        if (state == READING) {
            r_data = data[beat], r_err = errs[beat], r_last = beat == len;
            beat++;
            return;
        }
        r_err = false, r_last = true, r_data = 0;
        for (uint32_t i = 0; i < beats.size(); i++)
            r_err |= !store(addr + 4 * i, beats[i].data, beats[i].strb);
        beats.clear();
        w_done = false;
    }

    bool store(uint32_t at, uint32_t value, uint32_t strb) {
        const uint32_t base = at & ~3u;
        const bool in_ram = bus.in_ram(base, 4);
        const Device* const d = in_ram ? nullptr : bus.device(at);
        // strb 是连续的 1、2 或 4 个字节，从最低的那个开始
        const uint32_t low = strb & 1 ? 0 : strb & 2 ? 1 : strb & 4 ? 2 : 3;
        const uint32_t size = strb == 15 ? 4 : (strb >> low) == 3 ? 2 : 1;
        const uint32_t part = value >> 8 * low & (size == 4 ? ~0u : (1u << 8 * size) - 1);
        if (device_log && !(at >> 31))
            device_log->push_back({true, !d && !in_ram, base + low, part, strb});
        if (in_ram)
            for (int i = 0; i < 4; i++)
                if (strb >> i & 1) *bus.at(base + i) = uint8_t(value >> 8 * i);
        if (!d) return in_ram;
        if (d->kind != Device::OTHER) bus.write(*d, base + low, size, part);
        else if (other_write) other_write(base + low, part, strb);
        return true;
    }
};
